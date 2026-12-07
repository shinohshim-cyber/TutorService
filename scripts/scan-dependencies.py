"""Generate real-image SBOMs and scan using pinned tools; no automatic ignores."""
import argparse,datetime,hashlib,importlib.util,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('env',ROOT/'scripts/verify-environment.py');env=importlib.util.module_from_spec(spec);spec.loader.exec_module(env)
OUT=ROOT/'outputs/security';OUT.mkdir(parents=True,exist_ok=True)
TOOLS=ROOT/'.tools/security'
EXPECTED_SERVICES={'postgres','redis','checkpoint-redis','neo4j','backend','ai-service','ai-worker','memory-worker','frontend'}


def tool_environment(source):
    # A local GRYPE_IGNORE/SYFT_EXCLUDE override must not make the gate pass silently.
    result={k:v for k,v in source.items() if not k.upper().startswith(('GRYPE_','SYFT_'))}
    result['SYFT_JAVASCRIPT_INCLUDE_DEV_DEPENDENCIES']='true'
    return result


def validate_report(data):
    config=data['descriptor']['configuration'];db=data['descriptor']['db']['status']
    if any(config.get(k) for k in ('ignore','exclude','only-fixed','only-notfixed','ignore-wontfix','vex-documents')):
        raise RuntimeError('Unexpected vulnerability filtering configuration')
    if config.get('match-upstream-kernel-headers') is not True or db.get('valid') is not True:
        raise RuntimeError('Invalid scanner coverage or database')
    settings=config['db']
    if not all(settings.get(k) is True for k in ('auto-update','validate-by-hash-on-start','validate-age','require-update-check')):
        raise RuntimeError('Database validation is disabled')
    if not 0 < settings['max-allowed-built-age'] <= 72*3600*10**9:
        raise RuntimeError('Database age limit exceeds policy')


def image_targets(rows,services):
    """Do not let unnamed Docker image rows overwrite another service's report."""
    by_name={r['Name']:r['Service'] for r in services}
    if len(services)!=len(EXPECTED_SERVICES) or len(by_name)!=len(EXPECTED_SERVICES) or set(by_name.values())!=EXPECTED_SERVICES or len(rows)!=len(EXPECTED_SERVICES):raise RuntimeError('Incomplete service/image inventory')
    targets={};labels={};seen=set();inventory=[]
    for row in rows:
        service=by_name.get(row['ContainerName']);source=row['ID']
        if service not in EXPECTED_SERVICES or service in seen or not re.fullmatch('sha256:[a-f0-9]{64}',source):raise RuntimeError('Invalid service/image inventory')
        seen.add(service);name=row['Repository'].replace('/','-') or 'tutorservice-'+service
        if not re.fullmatch('[a-z0-9][a-z0-9.-]*',name):raise RuntimeError('Unsafe report name')
        if name in labels and labels[name]!=source:raise RuntimeError('Conflicting report names')
        labels[name]=source;targets.setdefault(source,name);inventory.append({'service':service,'image':source,'report':targets[source]})
    return targets,inventory


def validate_local_images(targets):
    # Missing container image metadata must never trigger a registry substitution.
    for source in targets:
        result=subprocess.run([env.DOCKER,'image','inspect','--format','{{.Id}}',source],capture_output=True,text=True,timeout=30)
        if result.returncode or result.stdout.strip()!=source:
            raise RuntimeError('Running image is unavailable locally; restore/recreate the service before scanning: '+source)


def running_inventory():
    services=[json.loads(line) for line in env.command('ps','--format','json').splitlines() if line]
    if len(services)==1 and isinstance(services[0],list):services=services[0]
    if not all(row.get('State')=='running' and row.get('Health')=='healthy' for row in services):
        raise RuntimeError('Scan requires healthy running services')
    targets,inventory=image_targets(json.loads(env.command('images','--format','json')),services)
    validate_local_images(targets)
    return targets,inventory


def run(args,path=None):
    scratch=TOOLS/'tmp';scratch.mkdir(parents=True,exist_ok=True)
    environment=tool_environment(os.environ)
    environment.update({key:str(scratch) for key in ('TEMP','TMP','TMPDIR')})
    with (path.open('w',encoding='utf-8') if path else open(os.devnull,'w')) as output:
        result=subprocess.run([str(a) for a in args],stdout=output,stderr=subprocess.PIPE,text=True,encoding='utf-8',timeout=900,env=environment,cwd=ROOT)
    if result.returncode:
        error_path=OUT/'scanner-error.log'
        error_path.write_text('tool='+Path(args[0]).name+'\nexit_code='+str(result.returncode)+'\n'+result.stderr,encoding='utf-8')
        raise RuntimeError('Dependency scan command failed: '+Path(args[0]).name+' (exit '+str(result.returncode)+'; see '+str(error_path)+')')


def main():
    global OUT
    parser=argparse.ArgumentParser();parser.add_argument('--frontend-only',action='store_true');parser.add_argument('--label');parser.add_argument('--only',nargs='+');args=parser.parse_args()
    if args.label:
        if not re.fullmatch('[a-z0-9-]{1,40}',args.label):raise SystemExit('Invalid scan label')
        OUT=OUT/args.label;OUT.mkdir(parents=True,exist_ok=True)
    suffix='.exe' if os.name=='nt' else '';syft=TOOLS/('syft'+suffix);grype=TOOLS/('grype'+suffix)
    inventory=[]
    if args.frontend_only:targets={}
    else:targets,inventory=running_inventory()
    targets['dir:'+str(ROOT/'frontend')]='frontend-source'
    if len(set(targets.values()))!=len(targets):raise RuntimeError('Conflicting source/image report names')
    if args.frontend_only:targets={'dir:'+str(ROOT/'frontend'):'frontend-source'}
    if args.only:
        unknown=set(args.only)-set(targets.values())
        if unknown:raise SystemExit('Unknown scan target')
        targets={source:name for source,name in targets.items() if name in args.only}
    summary=[]
    manifest={'started_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'inventory':inventory,'selected_targets':list(targets.values()),'scope':'frontend-only' if args.frontend_only else 'partial' if args.only else 'all-running-images-and-frontend','coverage_complete':False,'security_pass':False,
              'input_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'verification/grype.yaml',ROOT/'verification/syft.yaml',ROOT/'frontend/package-lock.json',ROOT/'verification/tools.lock.json')},
              'tool_binary_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (syft,grype)}}
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    for source,name in targets.items():
        bom=OUT/(name+'.syft.json');report=OUT/(name+'.vulnerabilities.json')
        run([syft,'scan','-c',ROOT/'verification/syft.yaml',source if source.startswith('dir:') else 'docker:'+source,'-o','syft-json='+str(bom),'-o','cyclonedx-json='+str(OUT/(name+'.cdx.json'))])
        run([grype,'-c',ROOT/'verification/grype.yaml','sbom:'+str(bom),'-o','json'],report)
        data=json.loads(report.read_text('utf-8'));counts={};blockers=[]
        validate_report(data)
        for match in data['matches']:
            severity=match['vulnerability']['severity'];counts[severity]=counts.get(severity,0)+1
            if severity in ('Critical','High'):blockers.append({'id':match['vulnerability']['id'],'package':match['artifact']['name'],'version':match['artifact']['version'],'type':match['artifact']['type'],'purl':match['artifact']['purl'],'namespace':match['vulnerability']['namespace'],'locations':match['artifact']['locations'],'severity':severity,'fix':match['vulnerability'].get('fix')})
        packages=len(json.loads(bom.read_text('utf-8'))['artifacts'])
        if not packages:raise RuntimeError('Empty SBOM')
        summary.append({'target':name,'source':source if not source.startswith('dir:') else 'frontend/','packages':packages,'sbom_sha256':hashlib.sha256(bom.read_bytes()).hexdigest(),'report_sha256':hashlib.sha256(report.read_bytes()).hexdigest(),'database':data['descriptor'].get('db'),'counts':counts,'matcher_suppressions':len(data.get('ignoredMatches',[])),'blockers':blockers})
        (OUT/('frontend-summary.json' if args.frontend_only else 'summary.json')).write_text(json.dumps(summary,indent=2),encoding='utf-8')
        print(name+': '+json.dumps(counts)+'; packages='+str(summary[-1]['packages']),flush=True)
    for name,digest in manifest['input_sha256'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise RuntimeError('Scan input changed during execution')
    if not args.frontend_only:
        _,current=running_inventory()
        if sorted((i['service'],i['image']) for i in current)!=sorted((i['service'],i['image']) for i in inventory):raise RuntimeError('Running images changed during execution; rerun full scan')
    manifest['finished_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    manifest['coverage_complete']=len(summary)==len(targets);manifest['security_pass']=not any(item['blockers'] for item in summary)
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    if not manifest['security_pass']:raise SystemExit('Unresolved High/Critical findings; review '+str(OUT/'summary.json'))
    print('PASS dependency scans ['+manifest['scope']+']: no High/Critical findings')


if __name__=='__main__':main()
