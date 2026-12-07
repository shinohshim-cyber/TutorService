"""Review one immutable Debian candidate; preserve raw matches and fail closed."""
import argparse
import collections
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


assessment = module('assess-security')
scanner = module('scan-dependencies')
REFERENCE = ROOT / 'verification/ai-base-candidate/integration-20261207.json'
RAW = ROOT / 'outputs/security/ai-runtime-integration-20261207'


def candidate_row(reference):
    row = reference['runtime_comparison']['trixie-runtime']
    image = row['image']
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', image) or image != reference['candidate_runtime_image']:
        raise ValueError('Candidate image/reference mismatch')
    if reference.get('full_service_security_coverage') is not False or reference.get('product_adopted') is not False:
        raise ValueError('Unexpected candidate scope/adoption')
    return row


def verify_candidate_raw(row, directory, now):
    bom, report = directory / 'trixie-runtime.syft.json', directory / 'trixie-runtime.vulnerabilities.json'
    if assessment.sha(bom) != row['sbom_sha256'] or assessment.sha(report) != row['report_sha256']:
        raise ValueError('Raw SBOM/report changed')
    data = json.loads(report.read_text('utf-8'))
    sbom = json.loads(bom.read_text('utf-8'))
    metadata = sbom['source']['metadata']
    if metadata['userInput'] not in (row['image'], 'docker:' + row['image']):
        raise ValueError('SBOM source image differs')
    if data['source']['target']['userInput'] != metadata['userInput'] or data['source']['target']['imageID'] != metadata['imageID']:
        raise ValueError('Report/SBOM platform image differs')
    if dict(collections.Counter(m['vulnerability']['severity'] for m in data['matches'])) != row['counts']:
        raise ValueError('Raw count mismatch')
    if len(sbom['artifacts']) != row['packages'] or not row['packages']:
        raise ValueError('SBOM package count mismatch')
    scanner.validate_report(data)
    built = data['descriptor']['db']['status']['built']
    if built != row['database']['built']:
        raise ValueError('Database identity mismatch')
    assessment.fresh(dt.datetime.fromisoformat(built.replace('Z', '+00:00')), now)
    return data


def debian_finding(match, probe, tracker):
    artifact, vuln = match['artifact'], match['vulnerability']
    result = {'id': vuln['id'], 'artifact_id': artifact['id'], 'type': artifact['type'],
              'package': artifact['name'], 'version': artifact['version'], 'severity': vuln['severity'],
              'namespace': vuln['namespace'], 'status': 'unresolved'}
    try:
        if (probe.os.get('ID'), probe.os.get('VERSION_CODENAME'), probe.os.get('VERSION_ID')) != ('debian', 'trixie', '13'):
            raise ValueError('Expected Debian 13 Trixie')
        if artifact['type'] == 'binary':
            result['files'] = probe.binary(artifact)
            source, version = result['files'][0]['source'], result['files'][0]['source_version']
            result['related_packages'] = probe.source_integrity(source)
        elif artifact['type'] == 'deb':
            installed_names = probe.packages
            if artifact['name'] not in installed_names and artifact['name'] + ':amd64' not in installed_names:
                # ELF-derived Debian source artefacts are not installed binary packages.
                # Every file must prove one matching dpkg source and version.
                result['files'] = probe.binary(artifact)
                source, version = result['files'][0]['source'], result['files'][0]['source_version']
                if (source, version) != (artifact['name'], artifact['version']):
                    raise ValueError('Source artefact/file ownership mismatch')
                result['related_packages'] = probe.source_integrity(source)
                result['identity_method'] = 'verified files mapped to exact dpkg source/version'
            else:
                package = probe.package(artifact['name'])
                if package['version'] != artifact['version'] or not package['integrity']['valid']:
                    raise ValueError('Package identity/integrity mismatch')
                source, version = package['source'], package['source_version']
        else:
            raise ValueError('Unsupported artifact type')
        result.update(source_package=source, installed_source_version=version)
        vendor = tracker.get(source, {}).get(vuln['id'], {})
        record = vendor.get('releases', {}).get('trixie')
        result.update(vendor_record=record, description=vendor.get('description'),
                      vendor_url='https://security-tracker.debian.org/tracker/' + vuln['id'])
        result['status'], result['reason'] = assessment.debian_decision(record, version, probe.compare)
        if result['status'] in assessment.VERIFIED:
            minimum = record.get('fixed_version')
            result['related_packages'] = probe.source_integrity(source, None if minimum == '0' else minimum)
    except (ValueError, KeyError, IndexError) as error:
        result['status'], result['reason'] = 'unresolved', str(error)
    return result


def observations(probe, project, image):
    code = '''import json,os,sqlite3,sys
from pathlib import Path
import numpy,psycopg
c=sqlite3.connect(':memory:')
options=[x[0] for x in c.execute('pragma compile_options')]
c.execute('create virtual table benign_fts using fts5(content)')
status=dict(x.split(':',1) for x in Path('/proc/self/status').read_text().splitlines() if ':' in x)
print(json.dumps({'uid':os.getuid(),'python':sys.version.split()[0],'sqlite':sqlite3.sqlite_version,
 'fts5':True,'sqlite_session_extension':'ENABLE_SESSION' in options,
 'probe_cap_eff':status['CapEff'].strip(),'probe_no_new_privs':status['NoNewPrivs'].strip(),
 'loaded_native_files':sorted({x.split()[-1] for x in Path('/proc/self/maps').read_text().splitlines() if '/' in x and '.so' in x})}))
'''
    result = {'probe': json.loads(probe.exec('python', '-c', code).stdout), 'candidate_config': {},
              'policy_effect': 'informational only; no runtime observation waives vendor-open findings'}
    if not re.fullmatch(r'tutorservice-candidate-[a-f0-9]{12}', project):
        raise ValueError('Invalid observation project')
    template = '{"image":{{json .Image}},"user":{{json .Config.User}},"read_only":{{json .HostConfig.ReadonlyRootfs}},"cap_drop":{{json .HostConfig.CapDrop}},"security_opt":{{json .HostConfig.SecurityOpt}},"privileged":{{json .HostConfig.Privileged}},"project":{{json (index .Config.Labels "com.docker.compose.project")}}}'
    for service in ('ai-service', 'ai-worker', 'memory-worker'):
        ids = assessment.docker('ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project,
                               '--filter', 'label=com.docker.compose.service=' + service).stdout.split()
        if len(ids) != 1:
            raise ValueError('Candidate configuration unavailable/ambiguous')
        config = json.loads(assessment.docker('inspect', '--format', template, ids[0]).stdout)
        if config['image'] != image or config['project'] != project:
            raise ValueError('Candidate observation image/project changed')
        result['candidate_config'][service] = config
    return result


def write(path, data):
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label', required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-z0-9-]{1,48}', args.label):
        raise ValueError('Unsafe output label')
    out = ROOT / 'outputs/security' / args.label
    out.mkdir(exist_ok=False)
    reference = json.loads(REFERENCE.read_text('utf-8'))
    row = candidate_row(reference)
    now = dt.datetime.now(assessment.UTC)
    raw = verify_candidate_raw(row, RAW, now)
    scanner.validate_local_images({row['image']})
    paths = [REFERENCE, Path(__file__), ROOT / 'scripts/assess-security.py', ROOT / 'scripts/scan-dependencies.py',
             ROOT / 'infra/compose.yml', ROOT / 'verification/grype.yaml', ROOT / 'verification/syft.yaml']
    paths += sorted((ROOT / 'ai-service/app').rglob('*.py'))
    inputs = {str(p.relative_to(ROOT)).replace('\\', '/'): assessment.sha(p) for p in paths}
    report = {'scope': 'single verification-only Debian candidate High/Critical; not full-service assessment',
              'image': row['image'], 'started_at': now.isoformat(), 'input_sha256': inputs,
              'raw_security_pass': False, 'assessment_complete': False, 'assessed_security_pass': False,
              'findings': [], 'raw_report_sha256': row['report_sha256'], 'raw_sbom_sha256': row['sbom_sha256']}
    destination = out / 'assessment.json'
    write(destination, report)
    report['feed'] = assessment.download(assessment.DEBIAN, out / 'debian.json', now)
    tracker = json.loads((out / 'debian.json').read_text('utf-8'))
    blockers = [m for m in raw['matches'] if m['vulnerability']['severity'] in ('High', 'Critical')]
    with assessment.Probe(row['image']) as probe:
        for match in blockers:
            report['findings'].append(debian_finding(match, probe, tracker))
        report['runtime_observations'] = observations(probe, reference['project'], row['image'])
        report['package_proofs'] = {key: {k: v for k, v in value.items() if k != 'checksums'} for key, value in probe.checked.items()}
    verify_candidate_raw(row, RAW, dt.datetime.now(assessment.UTC))
    scanner.validate_local_images({row['image']})
    assessment.fresh(dt.datetime.fromisoformat(report['feed']['last_modified']), dt.datetime.now(assessment.UTC))
    if any(assessment.sha(ROOT / name) != value for name, value in inputs.items()):
        raise ValueError('Review inputs changed during collection')
    if len(report['findings']) != len(blockers):
        raise ValueError('Incomplete finding collection')
    report['assessment_complete'] = True
    report['counts'] = dict(collections.Counter(x['status'] for x in report['findings']))
    report['remaining'] = sum(x['status'] not in assessment.VERIFIED for x in report['findings'])
    report['assessed_security_pass'] = bool(blockers) and report['remaining'] == 0
    report['finished_at'] = dt.datetime.now(assessment.UTC).isoformat()
    write(destination, report)
    print('Collected single-candidate evidence; raw unchanged; ' + json.dumps(report['counts']), flush=True)
    if not report['assessed_security_pass']:
        raise SystemExit('Security gate remains blocked; review collection completed')


if __name__ == '__main__':
    main()
