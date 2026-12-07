"""Run synthetic integration in a fresh project, always restoring original IDs.

No volume removal, image adoption, registry pull or source credential copying.
Logs and fresh credentials stay under ignored outputs/ai-candidate/<nonce>.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
from verification_scope import compose_environment

ROOT = Path(__file__).resolve().parents[1]
DOCKER = shutil.which('docker')
SERVICES = {'postgres', 'redis', 'checkpoint-redis', 'neo4j', 'backend',
            'ai-service', 'ai-worker', 'memory-worker', 'frontend'}
TIERS = [('postgres', 'redis', 'checkpoint-redis', 'neo4j'), ('ai-service',),
         ('backend',), ('ai-worker', 'memory-worker'), ('frontend',)]
AI = {'ai-service', 'ai-worker', 'memory-worker'}
STEPS = ['verify-environment.py', 'migrate-graph.py', 'verify-ai.py',
         'verify-memory.py', 'verify-context.py', 'verify-long-memory.py',
         'verify-rag.py', 'verify-model-slot.py', 'verify-graph.py']
DIAGNOSTICS = None


def call(*args, timeout=240):
    result = subprocess.run([DOCKER, *args], capture_output=True, text=True,
                            encoding='utf-8', timeout=timeout, cwd=ROOT,
                            env=compose_environment(ROOT, os.environ))
    if result.returncode:
        # Docker config/HTTP errors may contain credentials: never echo them.
        if DIAGNOSTICS:
            (DIAGNOSTICS / 'docker-error.log').write_text(result.stdout + '\n' + result.stderr, encoding='utf-8')
        raise RuntimeError(f'Docker {args[0]} failed, exit {result.returncode}')
    return result.stdout.strip()


def inspect(identifier):
    template = '{"id":{{json .Id}},"image":{{json .Image}},"labels":{{json .Config.Labels}},"mounts":{{json .Mounts}},"state":{{json .State}}}'
    return json.loads(call('inspect', '--format', template, identifier))


def snapshot(identifier, project):
    row = inspect(identifier)
    if row['labels'].get('com.docker.compose.project') != project:
        raise ValueError('Container belongs to a different project')
    service = row['labels'].get('com.docker.compose.service')
    if service not in SERVICES:
        raise ValueError('Unexpected project service')
    # Do not persist healthcheck output (may contain runtime error details).
    return {'service': service, 'id': row['id'], 'image': row['image'],
            'volumes': sorted(m['Name'] for m in row['mounts'] if m['Type'] == 'volume')}


def healthy(identifier):
    row = inspect(identifier)
    return row['state']['Running'] and row['state'].get('Health', {}).get('Status') == 'healthy'


def write(path, value):
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def validate_manifest(path):
    path = path.resolve()
    manifest = json.loads(path.read_text(encoding='utf-8'))
    project = manifest.get('project', '')
    if not re.fullmatch(r'tutorservice-candidate-[a-f0-9]{12}', project):
        raise ValueError('Invalid recovery project')
    expected = ROOT / 'outputs' / 'ai-candidate' / project.rsplit('-', 1)[1]
    if path != (expected / 'manifest.json').resolve() or manifest.get('workspace') != str(ROOT):
        raise ValueError('Recovery manifest outside this workspace nonce')
    rows = manifest.get('original', [])
    if len(rows) != 9 or {r['service'] for r in rows} != SERVICES:
        raise ValueError('Incomplete recovery inventory')
    if len({r['id'] for r in rows}) != 9:
        raise ValueError('Duplicate recovery container')
    for row in rows:
        if snapshot(row['id'], 'tutorservice') != row:
            raise ValueError('Original container/image/volume identity changed')
    return manifest


def stop_candidate(project):
    ids = call('ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project).split()
    for identifier in ids:
        snapshot(identifier, project)
    # Stop only; never delete volumes. A bad mount must not block restoration.
    if ids:
        call('stop', '-t', '30', *ids)


def validate_candidate_mounts(rows, project):
    if any(not name.startswith(project + '_') for row in rows for name in row['volumes']):
        raise ValueError('Candidate is connected to a foreign/anonymous volume')


def recover(path):
    manifest = validate_manifest(path)
    stop_candidate(manifest['project'])
    rows = {r['service']: r for r in manifest['original']}
    for tier in TIERS:
        call('start', *(rows[s]['id'] for s in tier))
        deadline = time.monotonic() + 180
        while not all(healthy(rows[s]['id']) for s in tier):
            if time.monotonic() > deadline:
                raise RuntimeError('Original health recovery timed out: ' + ','.join(tier))
            time.sleep(2)
    validate_manifest(path)
    manifest['original_restored'] = True
    manifest['recovered_at_utc'] = datetime.now(timezone.utc).isoformat()
    write(path, manifest)
    print('PASS: original nine container/image/volume identities restored and healthy', flush=True)


def active_jobs(compose):
    query = "SELECT (SELECT count(*) FROM aichat.ai_jobs WHERE status IN ('QUEUED','RUNNING','RETRY_WAIT')) + (SELECT count(*) FROM aichat.ai_extraction_reservations WHERE status IN ('RESERVED','RUNNING','RETRY_WAIT'))"
    count = call(*compose, 'exec', '-T', 'postgres', 'sh', '-c',
                 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -v ON_ERROR_STOP=1 -c "$1"', 'sh', query)
    if count != '0':
        raise ValueError('Original AI or extraction jobs are active; retry after completion')


def validate_config(config, project, images):
    if set(config['services']) != SERVICES:
        raise ValueError('Unexpected candidate service set')
    allowed_binds = {(ROOT / 'infra/postgres/001-create-roles.sh').resolve(),
                     (ROOT / 'infra/redis/start.sh').resolve()}
    for service, spec in config['services'].items():
        if spec['image'] != images[service]:
            raise ValueError('Candidate image identity changed')
        for mount in spec.get('volumes', []):
            if mount['type'] == 'bind':
                if Path(mount['source']).resolve() not in allowed_binds or not mount.get('read_only'):
                    raise ValueError('Unexpected candidate bind mount')
            elif mount['type'] != 'volume' or mount['source'] not in config.get('volumes', {}):
                raise ValueError('Unexpected candidate mount')
    for kind in ('volumes', 'networks'):
        for spec in config[kind].values():
            if spec.get('external') or not spec.get('name', '').startswith(project + '_'):
                raise ValueError('Candidate resource is outside its project')


def run(image):
    global DIAGNOSTICS
    if any(k.startswith('TUTOR_VERIFY_') for k in os.environ):
        raise ValueError('Do not nest isolated verification')
    source = ['compose', '-p', 'tutorservice', '--env-file', str(ROOT / '.env'), '-f', str(ROOT / 'infra/compose.yml')]
    ids = call('ps', '-aq', '--filter', 'label=com.docker.compose.project=tutorservice').split()
    original = [snapshot(i, 'tutorservice') for i in ids]
    if len(original) != 9 or {r['service'] for r in original} != SERVICES or not all(healthy(i) for i in ids):
        raise ValueError('Original nine healthy services are required')
    active_jobs(source)
    candidate = call('image', 'inspect', '--format', '{{.Id}}', image)
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', candidate):
        raise ValueError('Candidate image is not available locally')
    images = {r['service']: candidate if r['service'] in AI else r['image'] for r in original}
    for identifier in set(images.values()):
        if call('image', 'inspect', '--format', '{{.Id}}', identifier) != identifier:
            raise ValueError('Image identity unavailable')
    nonce = secrets.token_hex(6)
    project = 'tutorservice-candidate-' + nonce
    output = ROOT / 'outputs' / 'ai-candidate' / nonce
    output.mkdir(parents=True, exist_ok=False)
    DIAGNOSTICS = output
    manifest_path = output / 'manifest.json'
    manifest = {'project': project, 'workspace': str(ROOT), 'original': original,
                'candidate_image': candidate, 'images': images, 'original_restored': False,
                'steps': [], 'functional_pass': False, 'model': 'protocol-fixture'}
    write(manifest_path, manifest)
    keys = ['MIGRATION_DB_PASSWORD', 'APP_DB_PASSWORD', 'AI_DB_PASSWORD', 'REDIS_PASSWORD',
            'CHECKPOINT_REDIS_PASSWORD', 'NEO4J_PASSWORD', 'AUTH_JWT_KEY', 'AUTH_REFRESH_HMAC_KEY',
            'AI_SERVICE_JWT_KEY', 'AI_WORKER_JWT_KEY', 'AI_MEMORY_WORKER_JWT_KEY']
    settings = {'MIGRATION_DB_USER': 'tutor_migrator', 'APP_DB_USER': 'tutor_app', 'AI_DB_USER': 'tutor_ai'}
    settings.update({key: secrets.token_hex(32) for key in keys})
    with (output / '.env').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(''.join(key + '=' + value + '\n' for key, value in settings.items()))
    overrides = {'services': {s: {'image': i} for s, i in images.items()}, 'volumes': {'neo4j-logs': {}}}
    # Override image-declared anonymous /logs with a project-scoped named volume.
    overrides['services']['neo4j']['volumes'] = ['neo4j-logs:/logs']
    write(output / 'compose.json', overrides)
    compose = ['compose', '-p', project, '--env-file', str(output / '.env'), '-f',
               str(ROOT / 'infra/compose.yml'), '-f', str(output / 'compose.json')]
    validate_config(json.loads(call(*compose, 'config', '--format', 'json')), project, images)
    scope = {**os.environ, 'TUTOR_VERIFY_PROJECT': project,
             'TUTOR_VERIFY_ENV_FILE': str(output / '.env'), 'TUTOR_VERIFY_OUTPUT_ROOT': str(output)}
    print('Recovery manifest: ' + str(manifest_path), flush=True)
    try:
        # Close external ingress first, drain workers, recheck no queued work.
        call(*source, 'stop', '-t', '30', 'frontend', 'backend', 'ai-worker', 'memory-worker', 'ai-service')
        active_jobs(source)
        call(*source, 'stop', '-t', '30', 'postgres', 'redis', 'checkpoint-redis', 'neo4j')
        call(*compose, 'up', '-d', '--no-build', '--pull', 'never', '--wait', '--wait-timeout', '240', timeout=360)
        candidate_ids = call('ps', '-aq', '--filter', 'label=com.docker.compose.project=' + project).split()
        if len(candidate_ids) != 9:
            raise ValueError('Incomplete candidate inventory')
        manifest['candidate_initial'] = [snapshot(i, project) for i in candidate_ids]
        validate_candidate_mounts(manifest['candidate_initial'], project)
        if any(r['image'] != images[r['service']] for r in manifest['candidate_initial']):
            raise ValueError('Candidate running image mismatch')
        write(manifest_path, manifest)
        for script in STEPS:
            start = time.monotonic()
            print('RUN: ' + script, flush=True)
            with (output / (script + '.log')).open('w', encoding='utf-8') as log:
                try:
                    result = subprocess.run([sys.executable, str(ROOT / 'scripts' / script)], env=scope,
                                            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900)
                except subprocess.TimeoutExpired:
                    manifest['steps'].append({'script': script, 'exit_code': None, 'timeout': True,
                                              'seconds': round(time.monotonic() - start, 3)})
                    raise
            manifest['steps'].append({'script': script, 'exit_code': result.returncode,
                                      'seconds': round(time.monotonic() - start, 3)})
            write(manifest_path, manifest)
            print(('PASS: ' if result.returncode == 0 else 'FAIL: ') + script, flush=True)
            if result.returncode:
                raise RuntimeError('Candidate check failed; inspect its private log: ' + script)
        manifest['functional_pass'] = True
    finally:
        write(manifest_path, manifest)
        recover(manifest_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--image')
    choice.add_argument('--recover', type=Path)
    args = parser.parse_args()
    if not DOCKER:
        raise SystemExit('Docker CLI required')
    if args.recover:
        recover(args.recover)
    else:
        run(args.image)
