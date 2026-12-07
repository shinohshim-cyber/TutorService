"""Explicit opt-in isolation for integration harnesses; defaults remain unchanged."""
import json
import re
from pathlib import Path


def compose_environment(root, environ):
    """Explicit env-file wins over inherited Compose interpolation variables."""
    keys = set(re.findall(r'\$\{([A-Z_][A-Z0-9_]*)', (root / 'infra/compose.yml').read_text(encoding='utf-8')))
    return {k: v for k, v in environ.items() if k not in keys and not k.startswith('COMPOSE_')}


def configuration(root, environ):
    names = ('TUTOR_VERIFY_PROJECT', 'TUTOR_VERIFY_ENV_FILE', 'TUTOR_VERIFY_OUTPUT_ROOT')
    values = [environ.get(name) for name in names]
    if not any(values):
        return 'tutorservice', root / '.env', root / 'outputs', None
    if not all(values) or not re.fullmatch(r'tutorservice-candidate-[a-f0-9]{12}', values[0]):
        raise ValueError('Incomplete or invalid isolated verification scope')
    project, env_file, output = values
    expected = (root / 'outputs' / 'ai-candidate' / project.rsplit('-', 1)[1]).resolve()
    if Path(output).resolve() != expected or Path(env_file).resolve() != expected / '.env':
        raise ValueError('Isolated paths must belong to the matching workspace nonce')
    manifest = json.loads((expected / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('project') != project or manifest.get('workspace') != str(root.resolve()):
        raise ValueError('Isolation manifest does not match this workspace/project')
    if not (expected / '.env').is_file() or not (expected / 'compose.json').is_file():
        raise ValueError('Missing isolated credentials or image override')
    return project, expected / '.env', expected, expected / 'compose.json'


def guarded_arguments(project, args):
    if project == 'tutorservice':
        return list(args)
    if not args or args[0] not in {'config', 'ps', 'exec', 'stop', 'start', 'restart', 'up', 'kill', 'logs'}:
        raise ValueError('Unsupported isolated Compose operation')
    if '--build' in args or '--volumes' in args or '-v' in args:
        raise ValueError('Build and volume deletion are forbidden in isolation')
    if args[0] == 'up':
        if '--pull' in args or any(a.startswith('--pull=') for a in args):
            raise ValueError('Isolated pull policy cannot be overridden')
        return [args[0], '--no-build', '--pull', 'never', *args[1:]]
    return list(args)
