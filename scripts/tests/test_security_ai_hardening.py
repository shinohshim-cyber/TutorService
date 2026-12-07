import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + '.py'))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


h = module('verify-ai-hardening')
a = module('apply-ai-hardening')


class HardeningTest(unittest.TestCase):
    def test_weak_config_or_foreign_target_rejected(self):
        config = {'project': 'tutorservice', 'service': 'ai-service', 'user': '10001:10001',
                  'privileged': False, 'read_only': True, 'cap_drop': ['ALL'], 'cap_add': None,
                  'security_opt': ['no-new-privileges:true']}
        h.validate_config(config, 'tutorservice')
        for key, value in [('project', 'foreign'), ('service', 'postgres'), ('user', '0:0'),
                           ('privileged', True), ('read_only', False), ('cap_drop', []),
                           ('cap_add', ['SYS_ADMIN']), ('security_opt', []),
                           ('security_opt', ['no-new-privileges:false']),
                           ('security_opt', ['no-new-privileges:true', 'no-new-privileges:false'])]:
            with self.assertRaises(ValueError):
                h.validate_config({**config, key: value}, 'tutorservice')

    def test_kernel_privileges_and_all_four_identities_are_checked(self):
        status = {k: '0000000000000000' for k in h.CAPS}
        status.update(NoNewPrivs='1', Uid='10001\t10001\t10001\t10001', Gid='10001 10001 10001 10001')
        h.validate_status(status)
        for key, value in [('NoNewPrivs', '0'), ('NoNewPrivs', ''), ('Uid', '10001 0 10001 10001'),
                           ('Gid', '10001 10001 0 10001'), *[(key, '1') for key in h.CAPS],
                           ('CapBnd', 'invalid'), ('CapAmb', '')]:
            with self.assertRaises(ValueError):
                h.validate_status({**status, key: value})

    def fixture(self):
        before = [{'service': service, 'id': service, 'image': 'sha256:' + 'a' * 64,
                   'volumes': ['owned-' + service]} for service in sorted(a.r.SERVICES)]
        after = copy.deepcopy(before)
        for row in after:
            if row['service'] in a.AI:
                row['id'] += '-new'
        return before, after

    def test_only_ai_container_ids_may_change(self):
        before, after = self.fixture()
        a.validate_resources(before, after)
        for row in after:
            if row['service'] not in a.NON_AI:
                continue
            changed = copy.deepcopy(after)
            next(x for x in changed if x['service'] == row['service'])['id'] += '-changed'
            with self.assertRaises(ValueError):
                a.validate_resources(before, changed)

    def test_changed_images_volumes_duplicate_and_missing_data_rejected(self):
        before, after = self.fixture()
        for key, value in [('image', 'other-image'), ('volumes', ['foreign-data'])]:
            altered = copy.deepcopy(after)
            altered[0][key] = value
            with self.assertRaises(ValueError):
                a.validate_resources(before, altered)
        for altered in [after + [after[0]], [row for row in after if row['service'] != 'postgres']]:
            with self.assertRaises(ValueError):
                a.validate_resources(before, altered, missing_ai=True)

    def test_recovery_permits_partial_ai_recreation_only(self):
        before, after = self.fixture()
        partial = [row for row in after if row['service'] not in a.AI]
        a.validate_resources(before, partial, missing_ai=True)
        with self.assertRaises(ValueError):
            a.validate_resources(before, partial)

    def test_manifest_path_and_rollback_override_integrity(self):
        before, after = self.fixture()
        with tempfile.TemporaryDirectory() as tmp, patch.object(a, 'ROOT', Path(tmp).resolve()), patch.object(a, 'assert_source'):
            nonce = 'a' * 12
            output = a.ROOT / 'outputs/ai-hardening' / nonce
            output.mkdir(parents=True)
            rollback = output / 'rollback.yml'
            rollback.write_bytes(b'services: {}\n')
            value = {'nonce': nonce, 'workspace': str(a.ROOT), 'project': 'tutorservice', 'before': before,
                     'rollback_sha256': hashlib.sha256(rollback.read_bytes()).hexdigest()}
            path = output / 'manifest.json'
            path.write_text(json.dumps(value), encoding='utf-8')
            with patch.object(a, 'inventory', return_value=after):
                self.assertEqual(a.validate_manifest(path)['nonce'], nonce)
            rollback.write_bytes(b'services: {changed: true}\n')
            with patch.object(a, 'inventory') as inventory:
                with self.assertRaises(ValueError):
                    a.validate_manifest(path)
                inventory.assert_not_called()
            rollback.write_bytes(b'services: {}\n')
            for key, val in [('workspace', 'foreign'), ('project', 'foreign'), ('nonce', 'b' * 12)]:
                path.write_text(json.dumps({**value, key: val}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    a.validate_manifest(path)
