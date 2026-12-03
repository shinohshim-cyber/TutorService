"""Generate real-image SBOMs and scan using pinned tools; no automatic ignores."""
import argparse,importlib.util,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('env',ROOT/'scripts/verify-environment.py');env=importlib.util.module_from_spec(spec);spec.loader.exec_module(env)
OUT=ROOT/'outputs/security';OUT.mkdir(parents=True,exist_ok=True)
TOOLS=ROOT/'.tools/security'


def run(args,path=None):
    with (path.open('w',encoding='utf-8') if path else open(os.devnull,'w')) as output:
        result=subprocess.run([str(a) for a in args],stdout=output,stderr=subprocess.PIPE,text=True,encoding='utf-8',timeout=900)
    if result.returncode:
        (OUT/'scanner-error.log').write_text(result.stderr,encoding='utf-8')
        raise RuntimeError('Dependency scan command failed: '+Path(args[0]).name+' (see outputs/security/scanner-error.log)')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--frontend-only',action='store_true');args=parser.parse_args()
    os.environ['SYFT_JAVASCRIPT_INCLUDE_DEV_DEPENDENCIES']='true'
    suffix='.exe' if os.name=='nt' else '';syft=TOOLS/('syft'+suffix);grype=TOOLS/('grype'+suffix)
    rows=json.loads(env.command('images','--format','json'));targets={}
    for row in rows:targets.setdefault(row['ID'],row['Repository'].replace('/','-'))
    targets['dir:'+str(ROOT/'frontend')]='frontend-source'
    if args.frontend_only:targets={'dir:'+str(ROOT/'frontend'):'frontend-source'}
    summary=[]
    for source,name in targets.items():
        bom=OUT/(name+'.syft.json');report=OUT/(name+'.vulnerabilities.json')
        run([syft,'scan',source if source.startswith('dir:') else 'docker:'+source,'-q','-o','syft-json='+str(bom),'-o','cyclonedx-json='+str(OUT/(name+'.cdx.json'))])
        run([grype,'sbom:'+str(bom),'-q','-o','json'],report)
        data=json.loads(report.read_text('utf-8'));counts={};blockers=[]
        for match in data['matches']:
            severity=match['vulnerability']['severity'];counts[severity]=counts.get(severity,0)+1
            if severity in ('Critical','High'):blockers.append({'id':match['vulnerability']['id'],'package':match['artifact']['name'],'version':match['artifact']['version'],'severity':severity,'fix':match['vulnerability'].get('fix')})
        summary.append({'target':name,'source':source if not source.startswith('dir:') else 'frontend/','packages':len(json.loads(bom.read_text('utf-8'))['artifacts']),'counts':counts,'blockers':blockers})
        (OUT/('frontend-summary.json' if args.frontend_only else 'summary.json')).write_text(json.dumps(summary,indent=2),encoding='utf-8')
        print(name+': '+json.dumps(counts)+'; packages='+str(summary[-1]['packages']),flush=True)
    if any(item['blockers'] for item in summary):raise SystemExit('Unresolved High/Critical findings; review outputs/security/summary.json')
    print('PASS dependency scans: no High/Critical findings')


if __name__=='__main__':main()
