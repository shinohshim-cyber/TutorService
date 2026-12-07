"""Verify published evidence separately from measured Windows input bytes."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_inputs(data, read_blob):
    measured = data['input_sha256']
    canonical = data['repository_input_sha256']
    blobs = data['repository_input_blob_ids']
    modes = data['input_serialization']
    if not (set(measured) == set(canonical) == set(blobs) == set(modes)):
        raise ValueError('Evidence input sets differ')
    for path in measured:
        if not re.fullmatch(r'[a-f0-9]{40}|[a-f0-9]{64}', blobs[path]):
            raise ValueError('Invalid input blob ID')
        body = read_blob(blobs[path])
        if sha(body) != canonical[path]:
            raise ValueError('Repository input hash mismatch: ' + path)
        if modes[path] == 'crlf':
            if b'\r\n' in body:
                raise ValueError('Repository input is not canonical LF')
            body = body.replace(b'\n', b'\r\n')
        elif modes[path] != 'git':
            raise ValueError('Unsupported input serialization')
        if sha(body) != measured[path]:
            raise ValueError('Measured input hash mismatch: ' + path)


def verify_reference(data, read_file):
    path = data['raw_reference']
    target = PurePosixPath(path)
    if target.is_absolute() or '..' in target.parts or '\\' in path or not path.startswith('verification/'):
        raise ValueError('Unsafe published reference path')
    if data.get('raw_reference_hash_scope') != 'repository_git_blob_lf':
        raise ValueError('Published reference hash scope missing')
    if sha(read_file(path)) != data['raw_reference_sha256']:
        raise ValueError('Published reference hash mismatch')


def main():
    checked = 0
    # Earlier snapshots retain their original, platform-specific hash contract.
    # These records explicitly declare the new serialization contract.
    required = ('security-scan-20261207-r1.json', 'security-scan-20261207-r2.json',
                'ai-base-candidate/result-20261207.json', 'security-review-20261207.json',
                'ai-base-candidate/integration-20261207.json', 'ai-base-candidate/high-review-20261207.json',
                'ai-hardening-20261207.json')
    for name in required:
        path = ROOT / 'verification' / name
        data = json.loads(path.read_text('utf-8'))
        if 'repository_input_blob_ids' in data:
            verify_inputs(data, lambda oid: subprocess.check_output(['git', 'cat-file', 'blob', oid], cwd=ROOT))
            checked += 1
        if 'raw_reference_sha256' in data:
            verify_reference(data, lambda name: subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT))
            checked += 1
    if checked < 10:
        raise ValueError('Required published security evidence missing')
    print(f'PASS published security evidence: {checked} input/reference checks, Git and measured input hashes verified')


if __name__ == '__main__':
    main()
