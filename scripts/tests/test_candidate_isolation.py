import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import sys
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))


def module(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + '.py'))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


scope = module('verification_scope')
runner = module('verify-ai-candidate')


class IsolationTest(unittest.TestCase):
    def test_host_secrets_and_compose_override_cannot_override_env_file(self):
        root = SCRIPTS.parent
        clean = scope.compose_environment(root, {'AUTH_JWT_KEY': 'original', 'OLLAMA_URL': 'external',
                                               'COMPOSE_FILE': 'foreign.yml', 'PATH': 'keep'})
        self.assertEqual(clean, {'PATH': 'keep'})

    def test_default_and_incomplete_scope(self):
        root = Path('/workspace')
        self.assertEqual(scope.configuration(root, {})[:3], ('tutorservice', root / '.env', root / 'outputs'))
        for env in ({'TUTOR_VERIFY_PROJECT': 'tutorservice'}, {'TUTOR_VERIFY_ENV_FILE': 'other'}):
            with self.assertRaises(ValueError):
                scope.configuration(root, env)

    def test_nonce_paths_and_manifest_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = 'tutorservice-candidate-' + 'a' * 12
            output = root / 'outputs/ai-candidate' / ('a' * 12)
            output.mkdir(parents=True)
            for name in ('.env', 'compose.json'):
                (output / name).write_text('')
            manifest = output / 'manifest.json'
            manifest.write_text(json.dumps({'project': project, 'workspace': str(root)}))
            env = {'TUTOR_VERIFY_PROJECT': project, 'TUTOR_VERIFY_ENV_FILE': str(output / '.env'),
                   'TUTOR_VERIFY_OUTPUT_ROOT': str(output)}
            self.assertEqual(scope.configuration(root, env)[0], project)
            for key, value in [('TUTOR_VERIFY_ENV_FILE', str(root / '.env')),
                               ('TUTOR_VERIFY_OUTPUT_ROOT', str(root / 'outputs/other'))]:
                with self.assertRaises(ValueError):
                    scope.configuration(root, {**env, key: value})
            manifest.write_text(json.dumps({'project': 'tutorservice', 'workspace': str(root)}))
            with self.assertRaises(ValueError):
                scope.configuration(root, env)

    def test_build_pull_and_delete_cannot_escape_guard(self):
        project = 'tutorservice-candidate-' + 'a' * 12
        self.assertEqual(scope.guarded_arguments(project, ['up', '-d'])[:4], ['up', '--no-build', '--pull', 'never'])
        for args in (['down', '-v'], ['up', '--build'], ['up', '--pull', 'always'], ['up', '--pull=always'], ['rm']):
            with self.assertRaises(ValueError):
                scope.guarded_arguments(project, args)

    def config(self):
        project = 'tutorservice-candidate-' + 'a' * 12
        images = {s: 'sha256:' + 'a' * 64 for s in runner.SERVICES}
        config = {'services': {s: {'image': i} for s, i in images.items()},
                  'volumes': {'data': {'name': project + '_data'}},
                  'networks': {'internal': {'name': project + '_internal'}}}
        return config, project, images

    def test_original_external_volume_and_wrong_image_rejected(self):
        config, project, images = self.config()
        runner.validate_config(config, project, images)
        for kind in ('volumes', 'networks'):
            for altered in ({'name': 'tutorservice_data'}, {'name': project + '_data', 'external': True}):
                bad = copy.deepcopy(config)
                bad[kind][next(iter(bad[kind]))] = altered
                with self.assertRaises(ValueError):
                    runner.validate_config(bad, project, images)
        config['services']['ai-worker']['image'] = 'another-image'
        with self.assertRaises(ValueError):
            runner.validate_config(config, project, images)

    def test_arbitrary_or_writable_bind_rejected(self):
        config, project, images = self.config()
        for mount in ({'type': 'bind', 'source': str(runner.ROOT / '.env'), 'read_only': True},
                      {'type': 'bind', 'source': str(runner.ROOT / 'infra/redis/start.sh'), 'read_only': False}):
            config['services']['redis']['volumes'] = [mount]
            with self.assertRaises(ValueError):
                runner.validate_config(config, project, images)

    def test_foreign_or_anonymous_volume_prevents_candidate_tests(self):
        project = 'tutorservice-candidate-' + 'a' * 12
        for name in ('tutorservice_postgres-data', 'a' * 64):
            with self.assertRaises(ValueError):
                runner.validate_candidate_mounts([{'volumes': [name]}], project)

    def test_foreign_container_prevents_candidate_stop(self):
        with patch.object(runner, 'call', return_value='abc') as call, patch.object(runner, 'snapshot', side_effect=ValueError('foreign project')):
            with self.assertRaises(ValueError):
                runner.stop_candidate('tutorservice-candidate-' + 'a' * 12)
            self.assertEqual(call.call_count, 1)

    def test_original_identity_change_prevents_recovery_actions(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, 'ROOT', Path(tmp).resolve()):
            project = 'tutorservice-candidate-' + 'a' * 12
            path = runner.ROOT / 'outputs/ai-candidate' / ('a' * 12) / 'manifest.json'
            path.parent.mkdir(parents=True)
            rows = [{'service': s, 'id': s, 'image': 'old', 'volumes': []} for s in runner.SERVICES]
            path.write_text(json.dumps({'project': project, 'workspace': str(runner.ROOT), 'original': rows}))
            with patch.object(runner, 'snapshot', return_value={'changed': True}), patch.object(runner, 'call') as call:
                with self.assertRaises(ValueError):
                    runner.recover(path)
                call.assert_not_called()


if __name__ == '__main__':
    unittest.main()
