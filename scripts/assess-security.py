"""Add bounded vendor evidence to immutable raw scans; never generate ignores/VEX."""
import argparse
import bz2
import collections
import datetime as dt
import email.utils
import hashlib
import importlib.util
import json
import re
import subprocess
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import xml.parsers.expat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
MAX_AGE = dt.timedelta(hours=72)
DEBIAN = 'https://security-tracker.debian.org/tracker/data/json'
UBUNTU = 'https://security-metadata.canonical.com/oval/com.ubuntu.jammy.cve.oval.xml.bz2'
SAFE_PACKAGE = re.compile(r'[a-z0-9][a-z0-9+.-]*(?::[a-z0-9-]+)?')
SAFE_PATH = re.compile(r'/(?:usr|bin|sbin|lib)/[A-Za-z0-9_./+-]+')
VERIFIED = {'vendor_fixed_verified', 'vendor_not_affected_verified', 'ubuntu_condition_false_verified', 'vendor_notice_fixed_verified'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_snapshot(reference, current):
    identity = lambda rows: sorted((r['service'], r['image']) for r in rows)
    if reference.get('coverage_complete') is not True or len(current) != 9 or len({r['service'] for r in current}) != 9:
        raise ValueError('Incomplete raw/current inventory')
    if identity(current) != identity(reference['inventory']):
        raise ValueError('Raw snapshot/current images differ; rerun raw scan first')


def verify_raw(row, directory, now):
    report_path = directory / (row['target'] + '.vulnerabilities.json')
    sbom_path = directory / (row['target'] + '.syft.json')
    if sha(report_path) != row['report_sha256'] or sha(sbom_path) != row['sbom_sha256']:
        raise ValueError('Raw report/SBOM hash mismatch')
    fresh(dt.datetime.fromisoformat(row['database']['built'].replace('Z', '+00:00')), now)
    data = json.loads(report_path.read_text('utf-8'))
    counts = dict(collections.Counter(m['vulnerability']['severity'] for m in data['matches']))
    if counts != row['counts']:
        raise ValueError('Raw finding counts differ from trusted reference')
    return data


def fresh(timestamp, now):
    if timestamp.tzinfo is None:
        raise ValueError('Timezone missing in evidence')
    age = now - timestamp
    if timestamp.tzinfo is None or age < -dt.timedelta(minutes=10) or age > MAX_AGE:
        raise ValueError('Missing, future or expired vendor evidence')


def download(url, path, now):
    request = urllib.request.Request(url, headers={'User-Agent': 'TutorService-security-assessment'})
    with urllib.request.urlopen(request, timeout=120) as response:
        if response.geturl() != url:
            raise ValueError('Unexpected vendor redirect')
        modified = email.utils.parsedate_to_datetime(response.headers['Last-Modified'])
        fresh(modified, now)
        with path.open('wb') as out:
            size = 0
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > 256 * 1024 * 1024:
                    raise ValueError('Vendor feed size exceeds policy')
                out.write(chunk)
    return {'url': url, 'sha256': sha(path), 'fetched_at': now.isoformat(),
            'last_modified': modified.isoformat(), 'expires_at': (modified + MAX_AGE).isoformat()}


def parse_packages(text):
    result = {}
    for line in text.splitlines():
        parts = line.split('\t')
        if len(parts) != 5:
            raise ValueError('Invalid dpkg metadata')
        name, version, source, source_version, status = parts
        if status != 'install ok installed':
            if status.endswith(' installed'):
                raise ValueError('Unexpected held or broken package status')
            continue
        valid_version = lambda v: re.fullmatch(r'[0-9][A-Za-z0-9.+:~_-]*', v)
        if not SAFE_PACKAGE.fullmatch(name) or not SAFE_PACKAGE.fullmatch(source) or not valid_version(version) or not valid_version(source_version):
            raise ValueError('Invalid package identity')
        result[name] = {'version': version, 'source': source, 'source_version': source_version}
    return result


def verify_lines(text, code):
    missing_docs = 0
    missing_lintian = 0
    missing_info = 0
    issues = []
    for line in text.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0] == 'missing' and '..' not in Path(parts[1]).parts and parts[1].startswith(('/usr/share/doc/', '/usr/share/man/')):
            missing_docs += 1
        elif len(parts) == 2 and parts[0] == 'missing' and parts[1] == '/usr/share/info/gzip.info.gz':
            missing_info += 1
        elif len(parts) == 2 and parts[0] == 'missing' and re.fullmatch('/usr/share/lintian/overrides/[a-z0-9][a-z0-9+.-]*', parts[1]):
            missing_lintian += 1
        else:
            issues.append(line)
    return {'valid': code == 0 and not issues, 'missing_documentation_files': missing_docs,
            'missing_gzip_info_files': missing_info,
            'missing_lintian_metadata': missing_lintian,
            'non_documentation_issues': issues, 'output_sha256': hashlib.sha256(text.encode()).hexdigest()}


def debian_decision(record, installed, compare):
    """No-dsa/open/unknown is never a version-fixed exception."""
    if not record:
        return 'unresolved', 'Vendor CVE/release record missing'
    if record.get('status') == 'open':
        return 'vendor_affected_or_unfixed', 'Vendor source package open; runtime exploitability unproven'
    if record.get('status') != 'resolved':
        return 'unresolved', 'Vendor status is not resolved'
    fixed = record.get('fixed_version')
    if fixed == '0':
        return 'vendor_not_affected_verified', 'Vendor explicitly marks source version unaffected'
    if not fixed or not re.fullmatch(r'[0-9][A-Za-z0-9.+:~_-]*', fixed):
        return 'unresolved', 'Vendor fixed version missing/unsupported'
    comparison = compare(installed, fixed)
    if comparison == 0:
        return 'vendor_fixed_verified', 'Installed source version meets vendor fix'
    if comparison == 1:
        return 'vendor_affected_or_unfixed', 'Installed source version precedes vendor fix'
    return 'unresolved', 'dpkg version comparison failed'


def oval_index(path, wanted):
    index = {}
    selected, dependencies = {}, {}
    with bz2.open(path) as stream:
        for _, element in ET.iterparse(stream, events=['end']):
            tag = element.tag.rsplit('}', 1)[-1]
            if tag == 'definition':
                matched = False
                for reference in element.iter():
                    cve = reference.get('ref_id')
                    if cve in wanted:
                        index.setdefault(cve, []).append(element.attrib['id'])
                        matched = True
                if matched:
                    selected[element.attrib['id']] = (
                        {e.get('test_ref') for e in element.iter() if e.get('test_ref')},
                        {e.get('definition_ref') for e in element.iter() if e.get('definition_ref')})
                element.clear()
            elif tag.endswith(('_test', '_object', '_state', '_variable')):
                refs = {value for e in element.iter() for key, value in e.attrib.items()
                        if key in ('object_ref', 'state_ref', 'var_ref')}
                unsafe = any(e.get('operation') not in (None, 'equals') for e in element.iter()
                             if e.tag.rsplit('}', 1)[-1] == 'name')
                unsafe = unsafe or any(e.tag.rsplit('}', 1)[-1] in ('set', 'object_reference', 'filter') for e in element.iter())
                dependencies[element.get('id')] = (tag, refs, unsafe)
                element.clear()
    def supported(key, seen=None):
        seen = set() if seen is None else seen
        if key in seen or key not in dependencies:
            return False
        tag, refs, unsafe = dependencies[key]
        if unsafe or tag not in ('dpkginfo_test', 'dpkginfo_object', 'dpkginfo_state', 'constant_variable'):
            return False
        return all(supported(ref, seen | {key}) for ref in refs)
    eligible = {key for key, (tests, extended) in selected.items()
                if tests and extended <= {'oval:com.ubuntu.jammy:def:100'} and all(supported(t) for t in tests)}
    return index, eligible


def oval_results(path):
    # Only the result-system definitions are accepted, never embedded source definitions.
    ns = {'r': 'http://oval.mitre.org/XMLSchema/oval-results-5'}
    found = {}
    systems = 0
    for _, element in ET.iterparse(path, events=['end']):
        if element.tag == '{' + ns['r'] + '}definition':
            key = element.get('definition_id')
            if not key or key in found:
                raise ValueError('Invalid or duplicate OVAL result')
            found[key] = element.get('result')
            element.clear()
        elif element.tag == '{' + ns['r'] + '}system':
            systems += 1
            element.clear()
        elif element.tag in ('{http://oval.mitre.org/XMLSchema/oval-definitions-5}definition',
                            '{http://oval.mitre.org/XMLSchema/oval-system-characteristics-5}system_data'):
            element.clear()
    if systems != 1 or found.get('oval:com.ubuntu.jammy:def:100') != 'true':
        raise ValueError('Ubuntu inventory gate missing, false or ambiguous')
    return found


def ubuntu_decision(ids, results, eligible):
    if not ids:
        return 'unresolved', 'CVE missing from vendor OVAL'
    if not set(ids) <= eligible:
        return 'unresolved', 'Vendor definition depends on unsupported/non-package host conditions'
    values = [results.get(key) for key in ids]
    if any(value not in ('true', 'false') for value in values):
        return 'unresolved', 'OVAL condition missing, unknown, error or not evaluated'
    if 'true' in values:
        return 'ubuntu_condition_true', 'Vendor vulnerability definition evaluates true'
    return 'ubuntu_condition_false_verified', 'All exact vendor CVE definitions evaluate false'


def validate_notice(data, policy, now):
    fresh(dt.datetime.fromisoformat(policy['reviewed_at']), now)
    if now >= dt.datetime.fromisoformat(policy['review_before']):
        raise ValueError('Notice review expired')
    if hashlib.sha256(data).hexdigest() != policy['body_sha256']:
        raise ValueError('Reviewed notice body changed')
    notice = json.loads(data)
    if notice.get('id') != policy['notice'] or notice.get('is_hidden') is not False:
        raise ValueError('Unexpected or withdrawn notice')
    if not set(policy['cves']) <= set(notice['cves_ids']):
        raise ValueError('Notice CVE scope mismatch')
    sources = [p for p in notice['release_packages'].get(policy['release'], [])
               if p.get('is_source') and p['name'] == policy['source_package']]
    if len(sources) != 1 or sources[0]['version'] != policy['fixed_version']:
        raise ValueError('Notice source/release/fixed version mismatch')
    return notice


def notice_decision(cve, source, version, policy, oval_sha, compare):
    if cve not in policy['cves'] or source != policy['source_package'] or oval_sha != policy['supersedes_oval_sha256']:
        return None
    if compare(version, policy['fixed_version']) != 0:
        return None
    return 'vendor_notice_fixed_verified', 'Newer reviewed USN fix verified; older OVAL condition preserved'


def subset_oval(source, destination, wanted):
    """Copy original XML byte slices plus complete reference closure; never rewrite conditions."""
    parser = xml.parsers.expat.ParserCreate()
    components, sections, seeds = {}, {}, {'oval:com.ubuntu.jammy:def:100'}
    depth, current, generator, root_end, root_name = 0, None, None, None, None
    with source.open('rb') as stream, source.open('rb') as lookup:
        def tag_end(offset):
            lookup.seek(offset)
            quote = None
            for count in range(65536):
                char = lookup.read(1)
                if not char:
                    break
                if quote:
                    if char == quote:
                        quote = None
                elif char in (b'"', b"'"):
                    quote = char
                elif char == b'>':
                    return offset + count + 1
            raise ValueError('Unsupported XML tag length')
        def start(name, attrs):
            nonlocal depth, current, root_end, root_name
            depth += 1
            local = name.rsplit(':', 1)[-1]
            position = parser.CurrentByteIndex
            if depth == 1:
                root_end, root_name = tag_end(position), name
            elif depth == 2 and local in ('definitions', 'tests', 'objects', 'states', 'variables'):
                sections[local] = (position, tag_end(position), name)
            if current:
                current['refs'].update(value for key, value in attrs.items()
                                       if key in ('definition_ref', 'test_ref', 'object_ref', 'state_ref', 'var_ref'))
                if attrs.get('ref_id') in wanted:
                    seeds.add(current['id'])
                if local in ('object_reference', 'filter'):
                    current['text_refs'][depth] = []
            elif depth == 2 and local == 'generator' or depth == 3 and 'id' in attrs:
                current = {'id': attrs.get('id'), 'depth': depth, 'start': position,
                           'section': local if local == 'generator' else None,
                           'refs': {value for key, value in attrs.items() if key in ('definition_ref', 'test_ref', 'object_ref', 'state_ref', 'var_ref')},
                           'text_refs': {}}
                if current['id']:
                    if local == 'definition':
                        current['section'] = 'definitions'
                    elif local.endswith('_test'):
                        current['section'] = 'tests'
                    elif local.endswith('_object'):
                        current['section'] = 'objects'
                    elif local.endswith('_state'):
                        current['section'] = 'states'
                    elif local.endswith('_variable'):
                        current['section'] = 'variables'
                    else:
                        raise ValueError('Unsupported OVAL component')
        def end(name):
            nonlocal depth, current, generator
            if current and depth in current['text_refs']:
                reference = ''.join(current['text_refs'].pop(depth)).strip()
                if reference:
                    current['refs'].add(reference)
            if current and depth == current['depth']:
                position = parser.CurrentByteIndex
                lookup.seek(position)
                closing = b'</' + name.encode()
                lookahead = lookup.read(len(closing) + 1)
                own_closing = lookahead.startswith(closing) and lookahead[-1:] in (b'>', b' ', b'\t', b'\n', b'\r')
                current['end'] = tag_end(position) if own_closing else position
                if current['id'] is None:
                    generator = current
                else:
                    if current['id'] in components:
                        raise ValueError('Duplicate OVAL component')
                    components[current['id']] = current
                current = None
            depth -= 1
        parser.StartElementHandler, parser.EndElementHandler = start, end
        def characters(data):
            if current and depth in current['text_refs']:
                current['text_refs'][depth].append(data)
        parser.CharacterDataHandler = characters
        def reject_dtd(*unused):
            raise ValueError('DTD/entity declarations are not allowed in vendor OVAL')
        parser.StartDoctypeDeclHandler = reject_dtd
        parser.ParseFile(stream)
        keep, pending = set(), list(seeds)
        while pending:
            key = pending.pop()
            if key in keep:
                continue
            if key not in components:
                raise ValueError('Missing OVAL reference closure: ' + key)
            keep.add(key)
            pending.extend(components[key]['refs'])
        if not generator or not root_end:
            raise ValueError('Missing OVAL generator/root')
        def copy(out, begin, finish):
            lookup.seek(begin); out.write(lookup.read(finish - begin)); out.write(b'\n')
        with destination.open('wb') as out:
            copy(out, 0, root_end)
            copy(out, generator['start'], generator['end'])
            for section, (begin, finish, name) in sections.items():
                rows = sorted((components[key] for key in keep if components[key]['section'] == section), key=lambda r: r['start'])
                if not rows:
                    continue
                copy(out, begin, finish)
                for component in rows:
                    copy(out, component['start'], component['end'])
                out.write(('</' + name + '>\n').encode())
            out.write(('</' + root_name + '>\n').encode())
    return {'original_sha256': sha(source), 'subset_sha256': sha(destination), 'retained_component_ids': sorted(keep),
            'method': 'Original byte slices with full reference closure; no condition/state edits'}


def docker(*args, check=True, timeout=180):
    result = subprocess.run(['docker', *map(str, args)], capture_output=True, text=True,
                            encoding='utf-8', timeout=timeout)
    if check and result.returncode:
        raise RuntimeError('Docker assessment operation failed: ' + str(args[0]))
    return result


def remove_owned(name, nonce):
    if not re.fullmatch(r'ts-(?:assessment|oval)-[a-f0-9]{32}', name) or not name.endswith(nonce):
        raise ValueError('Unsafe assessment cleanup target')
    inspection = docker('inspect', name, check=False)
    if inspection.returncode:
        return
    data = json.loads(inspection.stdout)[0]
    if data['Config']['Labels'].get('com.tutorservice.assessment') != nonce:
        raise RuntimeError('Refusing cleanup of non-owned assessment container')
    docker('rm', '-f', name)


class Probe:
    """No application entrypoint, runtime secrets, project volumes or network."""
    def __init__(self, image):
        self.image = image
        self.nonce = uuid.uuid4().hex
        self.name = 'ts-assessment-' + self.nonce
        self.created = False
        self.checked = {}
        self.binary_checked = {}

    def __enter__(self):
        info = json.loads(docker('image', 'inspect', self.image).stdout)[0]
        args = ['run', '-d', '--name', self.name, '--label', 'com.tutorservice.assessment=' + self.nonce,
                '--label', 'com.docker.compose.project=ts-security-' + self.nonce,
                '--network', 'none', '--read-only', '--cap-drop', 'ALL', '--pids-limit', '64', '--memory', '128m']
        # Override image-declared VOLUMEs with disposable tmpfs, never anonymous/named project volumes.
        for volume in (info.get('Config', {}).get('Volumes') or {}):
            args += ['--tmpfs', volume + ':rw,size=1m']
        args[0:2] = ['create']
        try:
            docker(*args, '--entrypoint', 'sleep', self.image, '3600')
            self.created = True
            docker('start', self.name)
            fmt = '${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\t${Status}\n'
            self.packages = parse_packages(self.exec('dpkg-query', '-W', '-f=' + fmt).stdout)
            self.os = {}
            for line in self.exec('cat', '/etc/os-release').stdout.splitlines():
                if '=' in line:
                    key, value = line.split('=', 1)
                    self.os[key] = value.strip('"')
        except BaseException:
            self.__exit__()
            raise
        return self

    def exec(self, *args, check=True):
        return docker('exec', '-w', '/', self.name, *args, check=check)

    def package(self, name):
        if name not in self.packages and name + ':amd64' in self.packages:
            name += ':amd64'
        if name not in self.packages or not SAFE_PACKAGE.fullmatch(name):
            raise ValueError('Installed package missing')
        if name not in self.checked:
            verification = self.exec('dpkg', '--verify', name, check=False)
            proof = verify_lines(verification.stdout, verification.returncode)
            if verification.stderr.strip():
                proof['valid'] = False
            manifest = self.exec('cat', '/var/lib/dpkg/info/' + name + '.md5sums', check=False)
            # An empty/missing manifest is not proof of installed code integrity.
            proof['valid'] = proof['valid'] and manifest.returncode == 0 and bool(manifest.stdout.strip())
            proof['manifest_sha256'] = hashlib.sha256(manifest.stdout.encode()).hexdigest()
            self.checked[name] = dict(self.packages[name], name=name, integrity=proof,
                                      checksums={p.split(None, 1)[1]: p.split(None, 1)[0]
                                                 for p in manifest.stdout.splitlines() if len(p.split(None, 1)) == 2})
        return self.checked[name]

    def binary(self, artifact):
        paths = sorted({row['path'] for row in artifact['locations'] if row.get('path', '').startswith('/')})
        key = tuple(paths)
        if key in self.binary_checked:
            return self.binary_checked[key]
        proofs = []
        for path in paths:
            if not SAFE_PATH.fullmatch(path) or '..' in Path(path).parts:
                raise ValueError('Unsupported binary path')
            canonical = self.exec('readlink', '-f', path).stdout.strip()
            alternatives = [canonical, path]
            if path.startswith('/usr/bin/'):
                alternatives.append(path.removeprefix('/usr'))
            elif path.startswith('/bin/'):
                alternatives.append('/usr' + path)
            owner = None
            for candidate in dict.fromkeys(alternatives):
                lookup = self.exec('dpkg-query', '-S', candidate, check=False)
                lines = lookup.stdout.strip().splitlines()
                if lookup.returncode == 0 and len(lines) == 1 and ': /' in lines[0]:
                    owner = lines[0].split(': /', 1)[0]
                    break
            if not owner or not SAFE_PACKAGE.fullmatch(owner):
                raise ValueError('Unambiguous dpkg file ownership missing')
            package = self.package(owner)
            actual_md5 = self.exec('md5sum', path).stdout.split()[0]
            expected = {package['checksums'][p.lstrip('/')] for p in alternatives
                        if p.lstrip('/') in package['checksums']}
            if expected != {actual_md5} or not package['integrity']['valid']:
                raise ValueError('Binary/package integrity mismatch')
            proofs.append({'path': path, 'canonical': canonical, 'sha256': self.exec('sha256sum', path).stdout.split()[0],
                           'owner': package['name'], 'source': package['source'], 'source_version': package['source_version']})
        if not proofs or len({(p['source'], p['source_version']) for p in proofs}) != 1:
            raise ValueError('Binary source identity missing or ambiguous')
        self.binary_checked[key] = proofs
        return proofs

    def compare(self, installed, fixed):
        return self.exec('dpkg', '--compare-versions', installed, 'ge', fixed, check=False).returncode

    def source_integrity(self, source, minimum=None):
        related = [name for name, package in self.packages.items() if package['source'] == source]
        if not related:
            raise ValueError('Source family missing')
        for name in related:
            package = self.package(name)
            if not package['integrity']['valid']:
                raise ValueError('Related source package integrity unverified')
            if minimum is not None and self.compare(package['source_version'], minimum) != 0:
                raise ValueError('Partial source-family upgrade; related library precedes fix')
        return related

    def __exit__(self, *args):
        remove_owned(self.name, self.nonce)


def run_oval(probe, feed, output, wanted):
    tar = output / 'backend-rootfs.tar'
    docker('export', '--output', tar, probe.name)
    xml = output / 'ubuntu.oval.xml'
    with bz2.open(feed) as source, xml.open('wb') as target:
        while chunk := source.read(1024 * 1024):
            target.write(chunk)
    subset = output / 'ubuntu-selected.oval.xml'
    subset_receipt = subset_oval(xml, subset, wanted | {'CVE-2022-2068'})
    verifier = json.loads(docker('image', 'inspect', 'tutorservice-openscap:1.4.2').stdout)[0]['Id']
    version = docker('run', '--rm', '--network', 'none', '--read-only', '--cap-drop', 'ALL',
                     '--entrypoint', 'oscap', verifier, '--version').stdout
    if not version.startswith('OpenSCAP command line tool (oscap) 1.4.2\n') or 'probe_dpkginfo' not in version:
        raise ValueError('Unexpected OpenSCAP version or missing dpkg probe')
    scap_output = output / 'scap'
    scap_output.mkdir()
    result = scap_output / 'ubuntu-results.xml'
    nonce = uuid.uuid4().hex
    name = 'ts-oval-' + nonce
    args = ['run', '--rm', '--name', name, '--label', 'com.tutorservice.assessment=' + nonce,
            '--network', 'none', '--read-only', '--cap-drop', 'ALL', '--pids-limit', '128',
            '--memory', '1200m', '--cpus', '1', '--tmpfs', '/tmp:rw,size=640m',
            '--mount', 'type=bind,source=' + str(tar) + ',target=/input/rootfs.tar,readonly',
            '--mount', 'type=bind,source=' + str(subset) + ',target=/input/oval.xml,readonly',
            '--mount', 'type=bind,source=' + str(scap_output) + ',target=/output', '--entrypoint', 'sh', verifier,
            '-c', 'mkdir /tmp/root && tar -xf /input/rootfs.tar --no-same-owner -C /tmp/root && '
            'OSCAP_PROBE_ROOT=/tmp/root OSCAP_EVALUATION_TARGET=chroot:///tmp/root '
            'oscap oval eval --results /output/ubuntu-results.xml /input/oval.xml && '
            # Synthetic offline metadata is only a probe positive control, never actual image evidence.
            "awk '/^Package: /{p=($2==\"openssl\"||$2==\"libssl3\")} "
            "p && /^Version: /{$0=\"Version: 3.0.2-0ubuntu1.4\"} {print}' "
            '/tmp/root/var/lib/dpkg/status > /tmp/status && mv /tmp/status /tmp/root/var/lib/dpkg/status && '
            'OSCAP_PROBE_ROOT=/tmp/root OSCAP_EVALUATION_TARGET=chroot:///tmp/root '
            'oscap oval eval --id oval:com.ubuntu.jammy:def:202220680000000 '
            '--results /output/positive-control.xml /input/oval.xml']
    try:
        run = docker(*args, check=False, timeout=1800)
    finally:
        remove_owned(name, nonce)
    (output / 'ubuntu-openscap.log').write_text(run.stdout + run.stderr, encoding='utf-8')
    if run.returncode != 0 or not result.exists():
        raise RuntimeError('Offline OVAL evaluation failed; no assessment accepted')
    control = scap_output / 'positive-control.xml'
    if oval_results(control).get('oval:com.ubuntu.jammy:def:202220680000000') != 'true':
        raise ValueError('Offline dpkg positive control failed')
    return oval_results(result), {'verifier_image': verifier, 'results_sha256': sha(result),
                                  'verifier_version': '1.4.2', 'verifier_version_output_sha256': hashlib.sha256(version.encode()).hexdigest(),
                                  'verifier_recipe_sha256': sha(ROOT / 'verification/openscap/Dockerfile'),
                                  'rootfs_sha256': sha(tar), 'input_xml_sha256': sha(xml),
                                  'subset': subset_receipt,
                                  'positive_control_sha256': sha(control), 'positive_control': 'synthetic old package metadata -> true'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scan-dir', type=Path, required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--reference', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-z0-9-]{1,40}', args.label):
        raise ValueError('Unsafe assessment label')
    output = ROOT / 'outputs/security' / args.label
    output.mkdir(exist_ok=False)
    now = dt.datetime.now(UTC)
    spec = importlib.util.spec_from_file_location('security_scan', ROOT / 'scripts/scan-dependencies.py')
    scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
    _, current = scan.running_inventory()
    reference = json.loads(args.reference.read_text('utf-8'))
    identity = lambda rows: sorted((r['service'], r['image']) for r in rows)
    validate_snapshot(reference, current)
    inputs = {str(args.reference.resolve()): sha(args.reference), str(Path(__file__).resolve()): sha(Path(__file__))}
    for relative, digest in reference['input_sha256'].items():
        path = (ROOT / relative.replace('\\', '/')).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != digest:
            raise ValueError('Raw scan dependency/configuration input changed')
        inputs[str(path)] = digest
    policy_path = ROOT / 'verification/ubuntu-notice-policy.json'
    policy = json.loads(policy_path.read_text('utf-8'))
    inputs[str(policy_path)] = sha(policy_path)
    if not re.fullmatch(r'USN-[0-9]+-[0-9]+', policy['notice']) or policy['url'] != 'https://ubuntu.com/security/notices/' + policy['notice'] + '.json':
        raise ValueError('Untrusted notice URL')
    with urllib.request.urlopen(policy['url'], timeout=60) as response:
        if response.geturl() != policy['url']:
            raise ValueError('Unexpected notice redirect')
        notice_data = response.read(2 * 1024 * 1024 + 1)
    if len(notice_data) > 2 * 1024 * 1024:
        raise ValueError('Notice size exceeds policy')
    notice = validate_notice(notice_data, policy, now)
    (output / 'notice.json').write_bytes(notice_data)
    feeds = {'debian': download(DEBIAN, output / 'debian.json', now),
             'ubuntu': download(UBUNTU, output / 'ubuntu.xml.bz2', now)}
    tracker = json.loads((output / 'debian.json').read_text('utf-8'))
    findings = []
    report = {'started_at': now.isoformat(), 'feeds': feeds, 'raw_security_pass': reference['security_pass'],
              'scope': reference['scope'], 'inventory': current, 'assessment_complete': False,
              'assessed_security_pass': False, 'findings': findings, 'package_proofs': {}}
    report['input_sha256'] = inputs
    report['notice'] = {'policy': policy, 'published': notice['published'], 'body_sha256': sha(output / 'notice.json')}
    destination = output / 'assessment.json'
    for row in reference['results']:
        name = row['target']
        raw = verify_raw(row, args.scan_dir, now)
        scan.validate_report(raw)
        blockers = [m for m in raw['matches'] if m['vulnerability']['severity'] in ('High', 'Critical')]
        if not blockers:
            continue
        with Probe(row['source']) as probe:
            os_id, release = probe.os.get('ID'), probe.os.get('VERSION_CODENAME')
            oval, mapping, eligible = {}, {}, set()
            if os_id == 'ubuntu' and release == 'jammy' and probe.os.get('VERSION_ID') == '22.04':
                mapping, eligible = oval_index(output / 'ubuntu.xml.bz2', {m['vulnerability']['id'] for m in blockers})
                oval, report['ubuntu_evaluation'] = run_oval(probe, output / 'ubuntu.xml.bz2', output,
                                                           {m['vulnerability']['id'] for m in blockers})
            for match in blockers:
                artifact, vuln = match['artifact'], match['vulnerability']
                item = {'target': name, 'image': row['source'], 'id': vuln['id'], 'severity': vuln['severity'],
                        'artifact_id': artifact['id'], 'purl': artifact['purl'], 'type': artifact['type'],
                        'package': artifact['name'], 'version': artifact['version'], 'namespace': vuln['namespace'],
                        'status': 'unresolved', 'reason': 'Unsupported artifact or distribution'}
                try:
                    if artifact['type'] == 'binary':
                        item['files'] = probe.binary(artifact)
                        source, version = item['files'][0]['source'], item['files'][0]['source_version']
                        item['related_packages'] = probe.source_integrity(source)
                    elif artifact['type'] == 'deb':
                        package = probe.package(artifact['name'])
                        if package['version'] != artifact['version'] or not package['integrity']['valid']:
                            raise ValueError('Package version or integrity mismatch')
                        source, version = package['source'], package['source_version']
                    else:
                        raise ValueError('No automatic assessment for this artifact type')
                    item.update(source_package=source, installed_source_version=version)
                    if os_id == 'debian' and (release, probe.os.get('VERSION_ID')) in (('bookworm', '12'), ('trixie', '13')):
                        record = tracker.get(source, {}).get(vuln['id'], {}).get('releases', {}).get(release)
                        item['vendor_record'] = record
                        item['status'], item['reason'] = debian_decision(record, version, probe.compare)
                        if artifact['type'] == 'binary' and item['status'] == 'vendor_fixed_verified':
                            probe.source_integrity(source, record['fixed_version'])
                    elif os_id == 'ubuntu' and release == 'jammy' and probe.os.get('VERSION_ID') == '22.04':
                        item['oval_definitions'] = mapping.get(vuln['id'], [])
                        item['status'], item['reason'] = ubuntu_decision(item['oval_definitions'], oval, eligible)
                        result = notice_decision(vuln['id'], source, version, policy, feeds['ubuntu']['sha256'], probe.compare)
                        if result:
                            probe.source_integrity(source, policy['fixed_version'])
                            item['prior_oval_status'] = item['status']
                            item['notice'] = policy['notice']
                            item['status'], item['reason'] = result
                except (ValueError, IndexError) as error:
                    item['status'], item['reason'] = 'unresolved', str(error)
                findings.append(item)
            report['package_proofs'][name] = {key: {k: v for k, v in value.items() if k != 'checksums'}
                                              for key, value in probe.checked.items()}
        destination.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(name + ': ' + str(dict(collections.Counter(i['status'] for i in findings if i['target'] == name))), flush=True)
    _, after = scan.running_inventory()
    if identity(after) != identity(current):
        raise ValueError('Images changed during assessment')
    for receipt in feeds.values():
        fresh(dt.datetime.fromisoformat(receipt['last_modified']), dt.datetime.now(UTC))
    validate_notice(notice_data, policy, dt.datetime.now(UTC))
    for path, digest in inputs.items():
        if sha(Path(path)) != digest:
            raise ValueError('Assessment input changed during execution')
    report['finished_at'] = dt.datetime.now(UTC).isoformat()
    if len(findings) != sum(r['counts'].get('High', 0) + r['counts'].get('Critical', 0) for r in reference['results']):
        raise ValueError('Incomplete finding assessment')
    report['assessment_complete'] = True
    report['assessed_security_pass'] = all(i['status'] in VERIFIED for i in findings)
    report['counts'] = dict(collections.Counter(i['status'] for i in findings))
    destination.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Assessment collected; raw scan unchanged; ' + str(report['counts']), flush=True)
    if not report['assessed_security_pass']:
        raise SystemExit('Unresolved or vendor-affected High/Critical findings remain')


if __name__ == '__main__':
    main()
