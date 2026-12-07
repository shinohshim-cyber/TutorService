"""Verify actual AI PID1, exec and child permissions, not just Compose declarations."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('environment', ROOT / 'scripts/verify-environment.py')
env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(env)
AI = ('ai-service', 'ai-worker', 'memory-worker')
CAPS = ('CapInh', 'CapPrm', 'CapEff', 'CapBnd', 'CapAmb')


def validate_config(config, project):
    opts = set(config.get('security_opt') or [])
    if config.get('project') != project or config.get('service') not in AI:
        raise ValueError('Wrong hardening target project/service')
    if config.get('user') != '10001:10001' or config.get('privileged') is not False or config.get('read_only') is not True:
        raise ValueError('Unexpected runtime user/privileged/read-only state')
    if set(config.get('cap_drop') or []) != {'ALL'} or config.get('cap_add'):
        raise ValueError('Capabilities were not fully removed')
    if not opts.intersection({'no-new-privileges', 'no-new-privileges:true', 'no-new-privileges=true'}):
        raise ValueError('NoNewPrivileges configuration missing')
    if any('no-new-privileges' in opt and opt not in {'no-new-privileges', 'no-new-privileges:true', 'no-new-privileges=true'} for opt in opts):
        raise ValueError('Conflicting NoNewPrivileges configuration')


def validate_status(status):
    if status.get('NoNewPrivs') != '1':
        raise ValueError('Kernel NoNewPrivs is not enabled')
    for key in CAPS:
        value = status.get(key, '')
        if not value or len(value) > 32 or any(c not in '0123456789abcdefABCDEF' for c in value) or int(value, 16) != 0:
            raise ValueError('Kernel capability set is nonzero or missing: ' + key)
    for key in ('Uid', 'Gid'):
        if status.get(key, '').split() != ['10001'] * 4:
            raise ValueError('Unexpected real/effective/saved/filesystem identity')


PROBE = '''import errno,json,os,socket,subprocess,sys,tempfile
from pathlib import Path
keys=('Uid','Gid','NoNewPrivs','CapInh','CapPrm','CapEff','CapBnd','CapAmb')
def status(path):
 rows=dict(x.split(':',1) for x in Path(path).read_text().splitlines() if ':' in x)
 return {k:rows[k].strip() for k in keys}
child="import json; from pathlib import Path; keys="+repr(keys)+"; rows=dict(x.split(':',1) for x in Path('/proc/self/status').read_text().splitlines() if ':' in x); print(json.dumps({k:rows[k].strip() for k in keys}))"
result={'pid1':status('/proc/1/status'),'exec':status('/proc/self/status'),
        'child':json.loads(subprocess.check_output([sys.executable,'-c',child],text=True))}
try:
 os.setuid(0);result['setuid_root_denied']=False
except PermissionError:result['setuid_root_denied']=True
try:
 sock=socket.socket(socket.AF_INET,socket.SOCK_RAW,socket.IPPROTO_ICMP);sock.close();result['raw_socket_denied']=False
except PermissionError:result['raw_socket_denied']=True
with tempfile.TemporaryFile(dir='/tmp',prefix='tutor-hardening-') as f:
 f.write(b'tutor-check');f.seek(0);result['tmp_writable']=f.read()==b'tutor-check'
print(json.dumps(result))
'''


def collect():
    result = {}
    template = '{"image":{{json .Image}},"user":{{json .Config.User}},"read_only":{{json .HostConfig.ReadonlyRootfs}},"cap_drop":{{json .HostConfig.CapDrop}},"cap_add":{{json .HostConfig.CapAdd}},"security_opt":{{json .HostConfig.SecurityOpt}},"privileged":{{json .HostConfig.Privileged}},"project":{{json (index .Config.Labels "com.docker.compose.project")}},"service":{{json (index .Config.Labels "com.docker.compose.service")}}}'
    for service in AI:
        identifier = env.command('ps', '-q', service)
        if not identifier or len(identifier.split()) != 1:
            raise ValueError('Expected one running AI container')
        inspect = subprocess.run([env.DOCKER, 'inspect', '--format', template, identifier],
                                 capture_output=True, text=True, encoding='utf-8', check=True, timeout=30)
        config = json.loads(inspect.stdout)
        validate_config(config, env.PROJECT)
        if config['service'] != service:
            raise ValueError('Container service mismatch')
        observed = json.loads(env.command('exec', '-T', service, 'python', '-c', PROBE))
        for process in ('pid1', 'exec', 'child'):
            validate_status(observed[process])
        if any(observed.get(key) is not True for key in ('setuid_root_denied', 'raw_socket_denied', 'tmp_writable')):
            raise ValueError('Kernel denial or required scratch I/O failed')
        result[service] = {'config': config, 'observed': observed}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = collect()
    path = (args.output or env.OUTPUT_ROOT / 'ai-hardening' / ('state-' + uuid.uuid4().hex + '.json')).resolve()
    if not path.is_relative_to(env.OUTPUT_ROOT.resolve()) or not path.is_relative_to(ROOT):
        raise ValueError('Evidence output must stay in workspace outputs')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print('PASS: AI3 PID1/exec/child NoNewPrivs=1, all capability sets=0, root/raw socket denied, scratch I/O works; ' + str(path))


if __name__ == '__main__':
    main()
