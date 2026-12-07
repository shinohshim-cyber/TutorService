import copy
import hashlib
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('evidence', Path(__file__).resolve().parents[1] / 'verify-security-evidence.py')
evidence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evidence)


class EvidenceTest(unittest.TestCase):
    def fixture(self):
        body = b'first\nsecond\n'
        data = {'input_sha256': {'lock': hashlib.sha256(body.replace(b'\n', b'\r\n')).hexdigest()},
                'repository_input_sha256': {'lock': hashlib.sha256(body).hexdigest()},
                'repository_input_blob_ids': {'lock': 'a' * 40}, 'input_serialization': {'lock': 'crlf'}}
        return data, body

    def test_measured_crlf_and_repository_lf_are_distinct_and_both_verified(self):
        data, body = self.fixture()
        evidence.verify_inputs(data, lambda oid: body)
        for key in ('input_sha256', 'repository_input_sha256'):
            bad = copy.deepcopy(data)
            bad[key]['lock'] = '0' * 64
            with self.subTest(key=key), self.assertRaises(ValueError):
                evidence.verify_inputs(bad, lambda oid: body)

    def test_unknown_serialization_and_invalid_blob_fail_closed(self):
        data, body = self.fixture()
        data['input_serialization']['lock'] = 'ignore'
        with self.assertRaises(ValueError):
            evidence.verify_inputs(data, lambda oid: body)
        data['repository_input_blob_ids']['lock'] = '--invalid'
        with self.assertRaises(ValueError):
            evidence.verify_inputs(data, lambda oid: body)

    def test_published_reference_cannot_escape_scope_or_hide_hash_mismatch(self):
        data = {'raw_reference': 'verification/report.json', 'raw_reference_sha256': evidence.sha(b'{}\n'),
                'raw_reference_hash_scope': 'repository_git_blob_lf'}
        evidence.verify_reference(data, lambda path: b'{}\n')
        with self.assertRaises(ValueError):
            evidence.verify_reference(data, lambda path: b'changed\n')
        data['raw_reference'] = '../private'
        with self.assertRaises(ValueError):
            evidence.verify_reference(data, lambda path: b'{}\n')
