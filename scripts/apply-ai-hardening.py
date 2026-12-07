"""Apply AI-only privilege limits with immutable images, owned fixtures and rollback."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'scripts') not in sys.path:
    sys.path.insert(0, str(ROOT / 'scripts'))


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


r = module('verify-ai-candidate')
h = module('verify-ai-hardening')
env = h.env
AI = set(h.AI)
NON_AI = r.SERVICES - AI
BASE = env.COMPOSE[1:]


def inventory():
    ids = r.call('ps', '-aq', '--filter', 'label=com.docker.compose.project=tutorservice').split()
    return [r.snapshot(identifier, 'tutorservice') for identifier in ids]


def validate_resources(before, after, missing_ai=False):
    if len(before) != 9 or {x['service'] for x in before} != r.SERVICES or len({x['id'] for x in before}) != 9:
        raise ValueError('Invalid original inventory')
    if len({x['service'] for x in after}) != len(after):
        raise ValueError('Duplicate live service identity')
    current = {x['service']: x for x in after}
    if set(current) - r.SERVICES or not NON_AI.issubset(current) or (not missing_ai and set(current) != r.SERVICES):
        raise ValueError('Unexpected or missing live service')
    for row in before:
        other = current.get(row['service'])
        if other is None:
            continue
        if (other['image'], other['volumes']) != (row['image'], row['volumes']):
            raise ValueError('Original image/volume identity changed')
        if row['service'] in NON_AI and row['id'] != other['id']:
            raise ValueError('A non-AI container was replaced')


def config(identifier):
    template = '{"cap_drop":{{json .HostConfig.CapDrop}},"cap_add":{{json .HostConfig.CapAdd}},"security_opt":{{json .HostConfig.SecurityOpt}},"user":{{json .Config.User}},"read_only":{{json .HostConfig.ReadonlyRootfs}},"privileged":{{json .HostConfig.Privileged}}}'
    return json.loads(r.call('inspect', '--format', template, identifier))


def wait_healthy(identifier):
    deadline = time.monotonic() + 180
    while not r.healthy(identifier):
        if time.monotonic() > deadline:
            raise RuntimeError('Application recovery health timeout')
        time.sleep(2)


def assert_source():
    if env.PROJECT != 'tutorservice' or env.OVERRIDE or env.ENV_FILE.resolve() != ROOT / '.env':
        raise ValueError('Apply/recovery supports only the original local project')


def validate_manifest(path):
    assert_source()
    path = path.resolve()
    value = json.loads(path.read_text('utf-8'))
    nonce = value.get('nonce', '')
    if not re.fullmatch('[a-f0-9]{12}', nonce):
        raise ValueError('Invalid recovery nonce')
    expected = (ROOT / 'outputs/ai-hardening' / nonce / 'manifest.json').resolve()
    if path != expected or not path.is_relative_to(ROOT) or value.get('workspace') != str(ROOT):
        raise ValueError('Recovery manifest outside its workspace nonce')
    if value.get('project') != 'tutorservice':
        raise ValueError('Wrong recovery project')
    rollback = path.parent / 'rollback.yml'
    if hashlib.sha256(rollback.read_bytes()).hexdigest() != value['rollback_sha256']:
        raise ValueError('Recovery override changed')
    validate_resources(value['before'], inventory(), missing_ai=True)
    return value


def stop_ingress(before):
    r.active_jobs(BASE)
    env.command('stop', 'frontend', 'backend')
    try:
        r.active_jobs(BASE)
    except BaseException:
        start_ingress(before)
        raise


def start_ingress(before):
    rows = {x['service']: x for x in before}
    for service in ('backend', 'frontend'):
        r.call('start', rows[service]['id'])
        wait_healthy(rows[service]['id'])


def recreate(compose, before):
    rows = {x['service']: x for x in before}
    env.command('stop', 'ai-worker', 'memory-worker')
    up = ('up', '-d', '--no-build', '--pull', 'never', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '180')
    r.call(*compose, *up, 'ai-service')
    r.call('start', rows['backend']['id'])
    wait_healthy(rows['backend']['id'])
    r.call(*compose, *up, 'ai-worker', 'memory-worker')
    r.call('start', rows['frontend']['id'])
    wait_healthy(rows['frontend']['id'])


def recover(path):
    value = validate_manifest(path)
    r.DIAGNOSTICS = path.resolve().parent
    stop_ingress(value['before'])
    recreate([*BASE, '-f', str(path.resolve().parent / 'rollback.yml')], value['before'])
    current = inventory()
    validate_resources(value['before'], current)
    if not all(r.healthy(row['id']) for row in current):
        raise RuntimeError('Rollback services are unhealthy')
    for row in current:
        if row['service'] in AI:
            actual, baseline = config(row['id']), value['baseline_config'][row['service']]
            for key in ('cap_drop', 'cap_add', 'security_opt'):
                if sorted(actual[key] or []) != sorted(baseline[key] or []):
                    raise ValueError('Rollback privilege configuration differs')
    value.update(rolled_back=True, after_rollback=current, rollback_at_utc=datetime.now(timezone.utc).isoformat())
    r.write(path, value)
    print('PASS: baseline AI privilege configuration restored with original images/volumes; nine healthy services')


def apply():
    assert_source()
    before = inventory()
    validate_resources(before, before)
    if not all(r.healthy(row['id']) for row in before):
        raise ValueError('Nine healthy services required')
    r.active_jobs(BASE)
    baseline = {}
    for row in before:
        if row['service'] not in AI:
            continue
        if r.call('image', 'inspect', '--format', '{{.Id}}', 'tutorservice-' + row['service']) != row['image']:
            raise ValueError('Default AI image tag differs from the running immutable image')
        baseline[row['service']] = config(row['id'])
        if baseline[row['service']]['cap_add'] or baseline[row['service']]['privileged'] or baseline[row['service']]['user'] != '10001:10001':
            raise ValueError('Unexpected baseline AI privilege/user configuration')
    nonce = secrets.token_hex(6)
    output = ROOT / 'outputs/ai-hardening' / nonce
    if not output.resolve().is_relative_to(ROOT):
        raise ValueError('Output outside workspace')
    output.mkdir(parents=True, exist_ok=False)
    r.DIAGNOSTICS = output
    rollback = ['services:']
    pinned = {'services': {}}
    for row in before:
        service = row['service']
        if service not in AI:
            continue
        pinned['services'][service] = {'image': row['image']}
        rollback += ['  ' + service + ':', '    image: ' + row['image']]
        for key in ('cap_drop', 'cap_add', 'security_opt'):
            rollback += ['    ' + key + ': !override ' + json.dumps(baseline[service][key] or [])]
    with (output / 'rollback.yml').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write('\n'.join(rollback) + '\n')
    r.write(output / 'pinned.json', pinned)
    # Validate both recipes before stopping anything. Never print resolved env values.
    r.call(*BASE, '-f', str(output / 'rollback.yml'), 'config', '--quiet')
    desired = json.loads(r.call(*BASE, '-f', str(output / 'pinned.json'), 'config', '--format', 'json'))
    for service in AI:
        spec = desired['services'][service]
        h.validate_config({'project': 'tutorservice', 'service': service, 'user': '10001:10001',
                           'privileged': bool(spec.get('privileged', False)), 'read_only': spec.get('read_only'),
                           'cap_drop': spec.get('cap_drop'), 'cap_add': spec.get('cap_add'), 'security_opt': spec.get('security_opt')}, 'tutorservice')
    manifest = {'project': 'tutorservice', 'workspace': str(ROOT), 'nonce': nonce, 'before': before,
                'baseline_config': baseline, 'rollback_sha256': hashlib.sha256((output / 'rollback.yml').read_bytes()).hexdigest(),
                'complete': False, 'rolled_back': False, 'recreation_started': False,
                'steps': [], 'started_at_utc': datetime.now(timezone.utc).isoformat()}
    manifest_path = output / 'manifest.json'
    r.write(manifest_path, manifest)
    print('Recovery manifest: ' + str(manifest_path), flush=True)
    try:
        stop_ingress(before)
        manifest['recreation_started'] = True
        r.write(manifest_path, manifest)
        recreate([*BASE, '-f', str(output / 'pinned.json')], before)
        validate_resources(before, inventory())
        manifest['initial_hardening'] = h.collect()
        r.write(manifest_path, manifest)
        print('PASS: AI3 actual PID1/exec/child privilege restrictions; beginning integration', flush=True)
        for script in r.STEPS:
            print('RUN: ' + script, flush=True)
            started = time.monotonic()
            with (output / (script + '.log')).open('x', encoding='utf-8') as log:
                try:
                    result = subprocess.run([sys.executable, str(ROOT / 'scripts' / script)], cwd=ROOT,
                                            stdout=log, stderr=subprocess.STDOUT, timeout=900)
                except subprocess.TimeoutExpired:
                    manifest['steps'].append({'script': script, 'exit_code': None, 'timeout': True, 'seconds': round(time.monotonic() - started, 3)})
                    raise
            manifest['steps'].append({'script': script, 'exit_code': result.returncode, 'seconds': round(time.monotonic() - started, 3)})
            r.write(manifest_path, manifest)
            if result.returncode:
                raise RuntimeError('Integration failed; private log: ' + script)
            print('PASS: ' + script, flush=True)
        manifest['final_hardening'] = h.collect()
        manifest['after'] = inventory()
        validate_resources(before, manifest['after'])
        if not all(r.healthy(row['id']) for row in manifest['after']):
            raise ValueError('Post-integration service health failed')
        manifest.update(complete=True, finished_at_utc=datetime.now(timezone.utc).isoformat())
        r.write(manifest_path, manifest)
        print('PASS: nine integrations, final kernel restrictions, image/volume preservation and nine healthy services', flush=True)
    except BaseException:
        r.write(manifest_path, manifest)
        if manifest['recreation_started']:
            recover(manifest_path)
        else:
            start_ingress(before)
            manifest['aborted_without_ai_recreation'] = True
            r.write(manifest_path, manifest)
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--apply', action='store_true')
    action.add_argument('--recover', type=Path)
    args = parser.parse_args()
    if args.recover:
        recover(args.recover)
    else:
        apply()
