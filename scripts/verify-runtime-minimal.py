"""Verify runtime removal preserves pinned Java/PG files; never attach application volumes."""
import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('assessment', ROOT / 'scripts/assess-security.py')
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


def base_image(path, marker):
    lines = path.read_text('utf-8').splitlines()
    candidates = [line.split()[1] for line in lines if line.startswith('FROM ') and marker in line]
    if len(candidates) != 1 or not re.fullmatch(r'[a-z0-9./:-]+@sha256:[a-f0-9]{64}', candidates[0]):
        raise ValueError('Missing/ambiguous immutable base image')
    image = candidates[0]
    if a.docker('image', 'inspect', image, check=False).returncode:
        a.docker('pull', image, timeout=600)
    return image


def files(probe, directory):
    # Keep find/sha failures visible; a trailing sort pipeline could mask them.
    result = probe.exec('find', directory, '-type', 'f', '-exec', 'sha256sum', '{}', '+')
    if not result.stdout.strip():
        raise AssertionError('Empty runtime manifest')
    lines = sorted(result.stdout.splitlines())
    if any(not re.fullmatch(r'[a-f0-9]{64}  /.+', line) for line in lines):
        raise AssertionError('Invalid runtime manifest')
    return lines


def native(probe, directory):
    result = probe.exec('sh', '-c',
                        'find "$1" -type f \\( -name "*.so" -o -path "*/bin/postgres" \\) '
                        '-exec sh -c \'for p do echo "FILE:$p"; ldd "$p" || exit; done\' sh {} +',
                        'sh', directory, check=False)
    if result.returncode or 'libcurl' in result.stdout or 'libsqlite' in result.stdout:
        raise AssertionError('Unexpected runtime dependency')
    missing = sorted({line.split('=>')[0].strip() for line in result.stdout.splitlines() if '=> not found' in line})
    return {'native_files': result.stdout.count('FILE:'), 'missing_libraries': missing}


def main():
    compose = ['compose', '--env-file', ROOT / '.env', '-f', ROOT / 'infra/compose.yml']
    report = []
    targets = [('backend', 'backend/Dockerfile', '21-jre-jammy', '/opt/java/openjdk', ('curl', 'libcurl4')),
               ('postgres', 'infra/postgres/Dockerfile', 'pgvector/pgvector:', '/usr/lib/postgresql/17',
                ('gnupg', 'gpg', 'gpg-wks-client', 'gpg-wks-server', 'libsqlite3-0'))]
    for service, recipe, marker, directory, removed in targets:
        container = a.docker(*compose, 'ps', '-q', service).stdout.strip()
        image = a.docker('inspect', '--format', '{{.Image}}', container).stdout.strip()
        base = base_image(ROOT / recipe, marker)
        with a.Probe(base) as old, a.Probe(image) as new:
            for package in removed:
                if package in new.packages or package + ':amd64' in new.packages:
                    raise AssertionError('Removed package still installed: ' + package)
            old_files, new_files = files(old, directory), files(new, directory)
            if old_files != new_files:
                raise AssertionError('Pinned server/JRE files changed')
            before, after = native(old, directory), native(new, directory)
            if before != after or not after['native_files'] or (service == 'postgres' and after['missing_libraries']):
                raise AssertionError('Native dependencies changed or missing')
            if service == 'backend':
                if new.exec('sh', '-c', 'command -v curl', check=False).returncode == 0:
                    raise AssertionError('curl executable still present')
                if new.exec('find', '/usr/lib', '-name', 'libcurl.so*').stdout.strip():
                    raise AssertionError('libcurl files still present')
                new.exec('java', '-version')
            else:
                if new.exec('find', '/usr/lib', '-name', 'libsqlite3.so*').stdout.strip():
                    raise AssertionError('SQLite library still present')
                new.exec('/usr/lib/postgresql/17/bin/postgres', '--version')
            report.append({'service': service, 'image': image, 'base': base, 'removed': removed,
                           'unchanged_files': len(new_files), 'manifest_sha256': hashlib.sha256('\n'.join(new_files).encode()).hexdigest(),
                           'native': after})
    container = a.docker(*compose, 'ps', '-q', 'ai-service').stdout.strip()
    image = a.docker('inspect', '--format', '{{.Image}}', container).stdout.strip()
    with a.Probe(image) as probe:
        probe.exec('python', '-c', 'import _sqlite3, sqlite3; assert sqlite3.connect(":memory:").execute("select 1").fetchone()==(1,)')
    print(json.dumps({'passed': True, 'runtimes': report, 'ai_sqlite_preserved': True,
                      'limits': 'ELF dependency and file equality checks do not prove every possible dynamic-load call path. JRE missing GUI/audio libraries are unchanged baseline limitations.'}, indent=2))


if __name__ == '__main__':
    main()
