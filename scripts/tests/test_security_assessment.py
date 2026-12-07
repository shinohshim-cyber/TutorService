import datetime as dt
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import json
import bz2

spec = importlib.util.spec_from_file_location('assessment', Path(__file__).resolve().parents[1] / 'assess-security.py')
assessment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assessment)


class AssessmentTest(unittest.TestCase):
    def test_raw_and_current_image_mismatch_rejected(self):
        inventory = [{'service': str(i), 'image': 'sha256:' + str(i)} for i in range(9)]
        ref = {'coverage_complete': True, 'inventory': inventory}
        assessment.validate_snapshot(ref, inventory)
        changed = [dict(row) for row in inventory]; changed[0]['image'] = 'different'
        for current in (inventory[:-1], changed, inventory[:-1] + [inventory[0]]):
            with self.assertRaises(ValueError):
                assessment.validate_snapshot(ref, current)

    def test_raw_hash_and_counts_are_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory); now = dt.datetime.now(dt.timezone.utc)
            (path / 'target.syft.json').write_text('{}', encoding='utf-8')
            (path / 'target.vulnerabilities.json').write_text('{"matches":[]}', encoding='utf-8')
            row = {'target': 'target', 'sbom_sha256': assessment.sha(path / 'target.syft.json'),
                   'report_sha256': assessment.sha(path / 'target.vulnerabilities.json'),
                   'database': {'built': now.isoformat()}, 'counts': {}}
            assessment.verify_raw(row, path, now)
            with self.assertRaises(ValueError):
                assessment.verify_raw(dict(row, counts={'High': 1}), path, now)
            (path / 'target.syft.json').write_text('{"changed":true}', encoding='utf-8')
            with self.assertRaises(ValueError):
                assessment.verify_raw(row, path, now)

    def test_cleanup_rejects_non_owned_container(self):
        nonce = 'a' * 32
        inspection = assessment.subprocess.CompletedProcess([], 0, json.dumps([{'Config': {'Labels': {'com.tutorservice.assessment': 'other'}}}]), '')
        with patch.object(assessment, 'docker', return_value=inspection) as docker:
            with self.assertRaises(RuntimeError):
                assessment.remove_owned('ts-assessment-' + nonce, nonce)
            self.assertEqual(docker.call_count, 1)
        with self.assertRaises(ValueError):
            assessment.remove_owned('tutorservice-postgres-1', nonce)
    def test_expired_future_and_naive_evidence_rejected(self):
        now = dt.datetime(2026, 12, 4, tzinfo=dt.timezone.utc)
        assessment.fresh(now - dt.timedelta(hours=71), now)
        for timestamp in (now - dt.timedelta(hours=73), now + dt.timedelta(hours=1), now.replace(tzinfo=None)):
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                assessment.fresh(timestamp, now)

    def test_no_dsa_and_unresolved_are_not_exceptions(self):
        for record in ({'status': 'open', 'nodsa': 'Minor issue'}, {'status': 'undetermined'}, None,
                       {'status': 'resolved'}, {'status': 'resolved', 'fixed_version': '<unknown>'}):
            status, _ = assessment.debian_decision(record, '1.0-1', lambda a, b: 0)
            self.assertNotIn(status, assessment.VERIFIED)

    def test_vendor_fixed_requires_dpkg_success(self):
        record = {'status': 'resolved', 'fixed_version': '1:1.0~rc1-2'}
        for comparison, expected in ((0, 'vendor_fixed_verified'), (1, 'vendor_affected_or_unfixed'), (2, 'unresolved')):
            status, _ = assessment.debian_decision(record, '1:1.0-3', lambda a, b: comparison)
            self.assertEqual(status, expected)

    def test_notice_requires_reviewed_body_scope_and_unexpired_approval(self):
        now = dt.datetime(2026, 12, 4, tzinfo=dt.timezone.utc)
        notice = {'id': 'USN-1-1', 'is_hidden': False, 'cves_ids': ['CVE-TEST'],
                  'release_packages': {'jammy': [{'name': 'openssl', 'is_source': True, 'version': '1.0-2'}]}}
        data = json.dumps(notice).encode()
        policy = {'notice': 'USN-1-1', 'body_sha256': assessment.hashlib.sha256(data).hexdigest(),
                  'reviewed_at': now.isoformat(), 'review_before': (now + dt.timedelta(hours=72)).isoformat(),
                  'cves': ['CVE-TEST'], 'release': 'jammy', 'source_package': 'openssl', 'fixed_version': '1.0-2'}
        assessment.validate_notice(data, policy, now)
        for changed in (dict(policy, body_sha256='wrong'), dict(policy, release='other'),
                        dict(policy, fixed_version='2.0'), dict(policy, cves=['other']),
                        dict(policy, review_before=now.isoformat())):
            with self.assertRaises(ValueError):
                assessment.validate_notice(data, changed, now)

    def test_notice_cannot_override_new_oval_or_unfixed_source_version(self):
        policy = {'cves': ['CVE-TEST'], 'source_package': 'openssl', 'fixed_version': '1.0-2',
                  'supersedes_oval_sha256': 'old-feed'}
        self.assertIsNotNone(assessment.notice_decision('CVE-TEST', 'openssl', '1.0-3', policy, 'old-feed', lambda a,b:0))
        for cve, source, feed, result in [('other','openssl','old-feed',0), ('CVE-TEST','other','old-feed',0),
                                          ('CVE-TEST','openssl','new-feed',0), ('CVE-TEST','openssl','old-feed',1)]:
            self.assertIsNone(assessment.notice_decision(cve, source, '1.0-1', policy, feed, lambda a,b:result))

    def test_partial_upgrade_of_related_library_is_rejected(self):
        probe = assessment.Probe('image')
        probe.packages = {'tool': {'source':'openssl'}, 'library': {'source':'openssl'}}
        probe.package = lambda name: {'source_version': 'new' if name=='tool' else 'old', 'integrity': {'valid':True}}
        probe.compare = lambda installed, fixed: 0 if installed == 'new' else 1
        with self.assertRaises(ValueError):
            probe.source_integrity('openssl', 'new')

    def test_explicit_vendor_not_affected_is_distinct(self):
        status, _ = assessment.debian_decision({'status': 'resolved', 'fixed_version': '0'}, '1.0', lambda a, b: 2)
        self.assertEqual(status, 'vendor_not_affected_verified')

    def test_missing_binary_and_modified_doc_are_not_ignored(self):
        for output in ('missing /usr/bin/openssl', '??5?????? /usr/share/doc/pkg/readme',
                       'missing /etc/ssl/openssl.cnf', 'missing /usr/share/doc/../../bin/tool',
                       'missing /usr/share/lintian/overrides/../tool'):
            with self.subTest(output=output):
                self.assertFalse(assessment.verify_lines(output, 0)['valid'])

    def test_only_missing_docs_and_exact_packaging_metadata_allowed(self):
        result = assessment.verify_lines('missing /usr/share/doc/pkg/readme\nmissing /usr/share/lintian/overrides/libkrb5-3', 0)
        self.assertTrue(result['valid'])
        self.assertEqual(result['missing_documentation_files'], 1)
        self.assertEqual(result['missing_lintian_metadata'], 1)
        self.assertFalse(assessment.verify_lines('', 1)['valid'])

    def test_package_metadata_requires_installed_source_identity(self):
        rows = assessment.parse_packages('lib:amd64\t2:1.0-3\tsource\t2:1.0-3\tinstall ok installed\nold\t1.0\told\t1.0\tdeinstall ok config-files\n')
        self.assertEqual(list(rows), ['lib:amd64'])
        for text in ('pkg\t1.0\t\t\tinstall ok installed', 'broken-row', 'pkg\t1.0\tpkg\t1.0\thold ok installed'):
            with self.assertRaises(ValueError):
                assessment.parse_packages(text)

    def test_oval_unknown_error_not_evaluated_and_missing_never_waive(self):
        for value in ('unknown', 'error', 'not evaluated', 'not applicable', None):
            status, _ = assessment.ubuntu_decision(['def'], {'def': value}, {'def'})
            self.assertEqual(status, 'unresolved')
        self.assertEqual(assessment.ubuntu_decision([], {}, set())[0], 'unresolved')
        self.assertEqual(assessment.ubuntu_decision(['def'], {'def': 'false'}, set())[0], 'unresolved')
        self.assertEqual(assessment.ubuntu_decision(['def'], {'def': 'true'}, {'def'})[0], 'ubuntu_condition_true')
        self.assertEqual(assessment.ubuntu_decision(['def'], {'def': 'false'}, {'def'})[0], 'ubuntu_condition_false_verified')

    def test_subset_keeps_exact_conditions_and_reference_closure(self):
        with tempfile.TemporaryDirectory() as directory:
            path, output = Path(directory) / 'input.xml', Path(directory) / 'subset.xml'
            original = ('<?xml version="1.0"?><oval_definitions xmlns="http://oval.mitre.org/XMLSchema/oval-definitions-5" xmlns:x="urn:test">'
                        '<generator><x:product_name>검증 &gt; 입력</x:product_name></generator><definitions>'
                        '<definition id="oval:com.ubuntu.jammy:def:100"><criteria/></definition>'
                        '<definition id="keep"><metadata><reference ref_id="CVE-TEST"/></metadata><criteria><criterion test_ref="test"/></criteria></definition>'
                        '<definition id="drop"><criteria/></definition></definitions><tests>'
                        '<x:dpkginfo_test id="test"><x:object object_ref="object"/><x:state state_ref="state"/></x:dpkginfo_test></tests>'
                        '<objects><x:dpkginfo_object id="object"><x:name var_ref="variable"/></x:dpkginfo_object></objects>'
                        '<states><x:dpkginfo_state id="state"/></states><variables>'
                        '<constant_variable id="variable"><value>openssl</value></constant_variable></variables></oval_definitions>')
            path.write_text(original, encoding='utf-8')
            receipt = assessment.subset_oval(path, output, {'CVE-TEST'})
            self.assertEqual(set(receipt['retained_component_ids']), {'oval:com.ubuntu.jammy:def:100', 'keep', 'test', 'object', 'state', 'variable'})
            data = output.read_text('utf-8')
            self.assertNotIn('id="drop"', data)
            for exact in ('<x:dpkginfo_state id="state"/>', '<x:object object_ref="object"/>', '<value>openssl</value>'):
                self.assertIn(exact, data)
            assessment.ET.parse(output)
            path.write_text(original.replace('state_ref="state"', 'state_ref="missing"'), encoding='utf-8')
            with self.assertRaises(ValueError):
                assessment.subset_oval(path, output, {'CVE-TEST'})

    def test_subset_rejects_dtd_entities(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'input.xml'
            path.write_text('<!DOCTYPE a [<!ENTITY x "unsafe">]><a>&x;</a>', encoding='utf-8')
            with self.assertRaises(ValueError):
                assessment.subset_oval(path, Path(directory) / 'out.xml', set())

    def test_host_kernel_conditions_cannot_waive_image_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'feed.bz2'
            xml = ('<oval_definitions><definitions><definition id="def">'
                   '<metadata><reference ref_id="CVE-TEST"/></metadata>'
                   '<criteria><criterion test_ref="test"/></criteria></definition></definitions>'
                   '<tests><uname_test id="test"><object object_ref="object"/></uname_test></tests>'
                   '<objects><uname_object id="object"/></objects></oval_definitions>')
            path.write_bytes(bz2.compress(xml.encode()))
            mapping, eligible = assessment.oval_index(path, {'CVE-TEST'})
            self.assertEqual(mapping['CVE-TEST'], ['def'])
            self.assertFalse(eligible)
            self.assertEqual(assessment.ubuntu_decision(['def'], {'def': 'false'}, eligible)[0], 'unresolved')

    def test_oval_requires_exact_true_ubuntu_inventory_and_single_system(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'result.xml'
            for value in ('false', 'unknown', 'error'):
                path.write_text('<oval_results xmlns="http://oval.mitre.org/XMLSchema/oval-results-5"><results><system><definitions>'
                                '<definition definition_id="oval:com.ubuntu.jammy:def:100" result="' + value + '"/>'
                                '</definitions></system></results></oval_results>', encoding='utf-8')
                with self.assertRaises(ValueError):
                    assessment.oval_results(path)
            path.write_text('<oval_results xmlns="http://oval.mitre.org/XMLSchema/oval-results-5"><results><system><definitions>'
                            '<definition definition_id="oval:com.ubuntu.jammy:def:100" result="true"/>'
                            '<definition definition_id="cve" result="false"/>'
                            '</definitions></system></results></oval_results>', encoding='utf-8')
            self.assertEqual(assessment.oval_results(path)['cve'], 'false')
            path.write_text('<oval_results xmlns="http://oval.mitre.org/XMLSchema/oval-results-5"><results>'
                            '<system><definitions><definition definition_id="oval:com.ubuntu.jammy:def:100" result="true"/>'
                            '</definitions></system><system/></results></oval_results>', encoding='utf-8')
            with self.assertRaises(ValueError):
                assessment.oval_results(path)


if __name__ == '__main__':
    unittest.main()
