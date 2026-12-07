import copy
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('review', Path(__file__).resolve().parents[1] / 'review-ai-candidate-high.py')
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class CandidateReviewTest(unittest.TestCase):
    def test_different_image_or_adopted_scope_rejected(self):
        row = {'image': 'sha256:' + 'a' * 64}
        reference = {'runtime_comparison': {'trixie-runtime': row}, 'candidate_runtime_image': row['image'],
                     'full_service_security_coverage': False, 'product_adopted': False}
        self.assertEqual(review.candidate_row(reference), row)
        for key, value in [('candidate_runtime_image', 'sha256:' + 'b' * 64),
                           ('full_service_security_coverage', True), ('product_adopted', True)]:
            with self.assertRaises(ValueError):
                review.candidate_row({**reference, key: value})

    def raw_fixture(self, directory, age=1):
        now = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)
        built = (now - dt.timedelta(hours=age)).isoformat()
        image = 'sha256:' + 'a' * 64
        target = {'userInput': image, 'imageID': 'platform'}
        bom = {'source': {'metadata': target}, 'artifacts': [{}]}
        data = {'source': {'target': target}, 'descriptor': {'db': {'status': {'built': built}}},
                'matches': [{'vulnerability': {'severity': 'High'}}]}
        for name, obj in [('trixie-runtime.syft.json', bom), ('trixie-runtime.vulnerabilities.json', data)]:
            (directory / name).write_text(json.dumps(obj), encoding='utf-8')
        row = {'image': image, 'sbom_sha256': review.assessment.sha(directory / 'trixie-runtime.syft.json'),
               'report_sha256': review.assessment.sha(directory / 'trixie-runtime.vulnerabilities.json'),
               'counts': {'High': 1}, 'packages': 1, 'database': {'built': built}}
        return row, now

    def test_changed_raw_hash_count_or_sbom_image_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(review.scanner, 'validate_report'):
            directory = Path(tmp)
            row, now = self.raw_fixture(directory)
            review.verify_candidate_raw(row, directory, now)
            for altered in ({**row, 'report_sha256': '0' * 64}, {**row, 'counts': {'High': 2}},
                            {**row, 'image': 'sha256:' + 'b' * 64}, {**row, 'packages': 0}):
                with self.assertRaises(ValueError):
                    review.verify_candidate_raw(altered, directory, now)

    def test_expired_db_or_wrong_database_identity_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(review.scanner, 'validate_report'):
            directory = Path(tmp)
            row, now = self.raw_fixture(directory, age=73)
            with self.assertRaises(ValueError):
                review.verify_candidate_raw(row, directory, now)
            row, now = self.raw_fixture(directory)
            with self.assertRaises(ValueError):
                review.verify_candidate_raw({**row, 'database': {'built': now.isoformat()}}, directory, now)

    def finding_fixture(self):
        match = {'artifact': {'id': 'one', 'type': 'deb', 'name': 'gzip', 'version': '1.13-1+deb13u1'},
                 'vulnerability': {'id': 'CVE-2026-41992', 'severity': 'High', 'namespace': 'debian:distro:debian:13'}}
        package = {'version': '1.13-1+deb13u1', 'source': 'gzip', 'source_version': '1.13-1+deb13u1', 'integrity': {'valid': True}}
        probe = SimpleNamespace(os={'ID': 'debian', 'VERSION_CODENAME': 'trixie', 'VERSION_ID': '13'}, packages={'gzip': package},
                                package=lambda _: package, compare=lambda *_: 0, source_integrity=lambda *_: ['gzip'])
        tracker = {'gzip': {'CVE-2026-41992': {'releases': {'trixie': {'status': 'open', 'nodsa': 'Minor issue'}}}}}
        return match, probe, tracker, package

    def test_open_missing_wrong_os_or_bad_integrity_cannot_be_waived(self):
        match, probe, tracker, package = self.finding_fixture()
        self.assertEqual(review.debian_finding(match, probe, tracker)['status'], 'vendor_affected_or_unfixed')
        self.assertEqual(review.debian_finding(match, probe, {})['status'], 'unresolved')
        probe.os['VERSION_CODENAME'] = 'bookworm'
        self.assertEqual(review.debian_finding(match, probe, tracker)['status'], 'unresolved')
        probe.os['VERSION_CODENAME'] = 'trixie'
        package['integrity']['valid'] = False
        self.assertEqual(review.debian_finding(match, probe, tracker)['status'], 'unresolved')

    def test_fixed_binary_requires_verified_files_and_related_family(self):
        match, probe, tracker, _ = self.finding_fixture()
        tracker['gzip']['CVE-2026-41992']['releases']['trixie'] = {'status': 'resolved', 'fixed_version': '1.13-1+deb13u1'}
        self.assertEqual(review.debian_finding(match, probe, tracker)['status'], 'vendor_fixed_verified')
        match['artifact']['type'] = 'binary'
        probe.binary = lambda _: [{'source': 'gzip', 'source_version': '1.13-1+deb13u1'}]
        def reject(*_):
            raise ValueError('File/family mismatch')
        probe.source_integrity = reject
        self.assertEqual(review.debian_finding(match, probe, tracker)['status'], 'unresolved')

    def test_source_artifact_requires_exact_file_source_and_family_integrity(self):
        match, probe, tracker, _ = self.finding_fixture()
        probe.packages = {}
        probe.binary = lambda _: [{'source': 'gzip', 'source_version': '1.13-1+deb13u1'}]
        self.assertEqual(review.debian_finding(match, probe, tracker)['status'], 'vendor_affected_or_unfixed')
        for source, version in [('other', '1.13-1+deb13u1'), ('gzip', '1.12-1')]:
            probe.binary = lambda _, s=source, v=version: [{'source': s, 'source_version': v}]
            self.assertEqual(review.debian_finding(match, probe, tracker)['status'], 'unresolved')

    def test_only_missing_exact_gzip_info_document_is_permitted(self):
        result = review.assessment.verify_lines('missing /usr/share/info/gzip.info.gz\n', 0)
        self.assertTrue(result['valid'])
        self.assertEqual(result['missing_gzip_info_files'], 1)
        for line in ['missing /usr/share/info/other.info.gz', 'missing /usr/share/info/gzip.info.gz.so',
                     '??5?????? /usr/share/info/gzip.info.gz', 'missing /usr/bin/gzip']:
            self.assertFalse(review.assessment.verify_lines(line + '\n', 0)['valid'])
        self.assertFalse(review.assessment.verify_lines('missing /usr/share/info/gzip.info.gz\n', 1)['valid'])


if __name__ == '__main__':
    unittest.main()
