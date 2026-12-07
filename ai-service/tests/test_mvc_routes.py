"""Exercise the real router/auth/schema pipeline without external data or model calls."""
import hashlib
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
import jwt
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.core.security import service_auth
from app.routers import tutor, memory, rag, graph, health

JOB = str(uuid4())
IDENTITY = {'sessionId': str(uuid4()), 'threadId': str(uuid4()), 'turnId': str(uuid4()), 'fence': 1,
            'history': [], 'question': '분수를 알려 주세요.'}
EXECUTION = {'workerId': str(uuid4()), 'generation': 1, 'attempt': 1, 'fence': 1}
CASES = [
    ('POST', '/internal/v1/ai/tutor', 'tutor:generate', IDENTITY, 'tutor', 'run'),
    ('GET', '/internal/v1/ai/model', 'tutor:generate', None, 'tutor', 'check_model'),
    ('POST', f'/internal/v1/ai/memory/{JOB}/load', 'tutor:memory', EXECUTION, 'memory', 'operation'),
    ('POST', f'/internal/v1/ai/memory/{JOB}/save', 'tutor:memory', {**EXECUTION, 'question': '질문', 'answer': '답변'}, 'memory', 'operation'),
    ('POST', '/internal/v1/ai/rag/parse', 'tutor:rag', {'contentBase64': 'YQ==', 'mediaType': 'text/plain'}, 'rag', 'parse'),
    ('POST', '/internal/v1/ai/rag/embed', 'tutor:rag', {'texts': ['분수']}, 'rag', 'embed'),
    ('POST', '/internal/v1/ai/graph/schema', 'tutor:graph', {'version': 1}, 'graph', 'call'),
    ('POST', '/internal/v1/ai/graph/status', 'tutor:graph', None, 'graph', 'call'),
    ('POST', '/internal/v1/ai/graph/project', 'tutor:graph', {'kind': 'DOCUMENT', 'entityId': JOB, 'version': 1, 'token': JOB, 'active': False}, 'graph', 'call'),
    ('POST', '/internal/v1/ai/graph/lookup', 'tutor:graph', {'studentId': JOB, 'seeds': ['fraction'], 'documentIds': [], 'observationIds': [], 'now': 1}, 'graph', 'call'),
    ('POST', '/internal/v1/ai/graph/audit', 'tutor:graph', {'keys': []}, 'graph', 'call'),
]


def headers(raw, scope, **changes):
    now = int(time.time())
    claims = {'iss': 'tutor-spring', 'aud': 'tutor-ai', 'sub': 'tutor-backend', 'scope': scope,
              'jti': str(uuid4()), 'iat': now, 'nbf': now, 'exp': now + 30,
              'bodyHash': hashlib.sha256(raw).hexdigest()}
    claims.update(changes)
    return {'Authorization': 'Bearer ' + jwt.encode(claims, bytes.fromhex('ab' * 32), algorithm='HS256'),
            'Content-Type': 'application/json'}


@pytest.fixture
def api():
    app = create_app()
    app.state.settings = SimpleNamespace(ai_service_jwt_key='ab' * 32, ollama_model='fixture', ollama_model_digest='d' * 64)
    marker = {'protocolField': ['kept', {'version': 2}]}
    app.state.tutor = SimpleNamespace(run=AsyncMock(return_value=marker), check_model=AsyncMock())
    app.state.memory = SimpleNamespace(operation=AsyncMock(return_value=marker))
    app.state.rag = SimpleNamespace(parse=AsyncMock(return_value=marker), embed=AsyncMock(return_value=marker))
    app.state.graph = SimpleNamespace(call=AsyncMock(return_value=marker))
    app.state.health = SimpleNamespace(ready=AsyncMock(return_value={'status': 'UP'}))
    # Do not enter TestClient's lifespan: these tests inject services, never real DB/model clients.
    client = TestClient(app)
    yield app, client, marker
    client.close()


def test_route_inventory_and_auth_dependencies_are_complete():
    protected = [route for module in (tutor, memory, rag, graph) for route in module.router.routes]
    public = list(health.router.routes)
    assert len(protected) == 11 and len(public) == 2
    for route in protected:
        assert any(dependency.call is service_auth for dependency in route.dependant.dependencies)
        assert route.response_model is None  # Preserve existing flexible internal JSON, no new output filtering.
    for route in public:
        assert not route.dependant.dependencies or all(d.call is not service_auth for d in route.dependant.dependencies)
    actual = {(next(iter(r.methods)), r.path.replace('{job}', JOB)) for r in protected}
    assert actual == {(method, path) for method, path, *_ in CASES}


@pytest.mark.parametrize('method,path,scope,payload,component,operation', CASES)
def test_signed_route_delegates_and_preserves_json(api, method, path, scope, payload, component, operation):
    app, client, marker = api
    raw = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else b''
    response = client.request(method, path, content=raw, headers=headers(raw, scope))
    assert response.status_code == 200
    if path.endswith('/model'):
        assert response.json() == {'status': 'UP', 'model': 'fixture', 'digest': 'd' * 64,
                                   'numCtx': 4096, 'numPredict': 256, 'concurrency': 1}
    else:
        assert response.json() == marker
    call = getattr(getattr(app.state, component), operation)
    call.assert_awaited_once()
    if component == 'memory':
        assert str(call.call_args.args[0]) == JOB
        assert call.call_args.args[1].fence == 1
        assert call.call_args.kwargs == ({'save': True} if path.endswith('/save') else {})
    if component == 'graph':
        assert call.call_args.args[0] == path.rsplit('/', 1)[1]


@pytest.mark.parametrize('method,path,scope,payload,component,operation', CASES)
def test_every_protected_route_rejects_unsigned_wrong_scope_and_body_hash(api, method, path, scope, payload, component, operation):
    app, client, _ = api
    raw = json.dumps(payload).encode() if payload is not None else b''
    for auth in ({'Content-Type': 'application/json'}, headers(raw, 'invalid'), headers(raw, scope, bodyHash='00')):
        response = client.request(method, path, content=raw, headers=auth)
        assert response.status_code == 401
        assert response.json() == {'detail': 'Unauthorized'}
    getattr(getattr(app.state, component), operation).assert_not_awaited()


@pytest.mark.parametrize('method,path,scope,payload,component,operation', CASES)
def test_route_size_limits_precede_schema_validation(api, method, path, scope, payload, component, operation):
    app, client, _ = api
    limit = 180000 if path in ('/internal/v1/ai/rag/parse', '/internal/v1/ai/graph/project') else 16384
    raw = b' ' * (limit - 1) + b'{}'
    response = client.request(method, path, content=raw, headers=headers(raw, scope))
    assert response.status_code == 413
    assert response.json() == {'detail': 'Request too large'}
    getattr(getattr(app.state, component), operation).assert_not_awaited()


def test_disabled_memory_is_sanitized_and_does_not_bypass_auth(api):
    app, client, _ = api
    app.state.memory = None
    path = f'/internal/v1/ai/memory/{JOB}/load'
    raw = json.dumps(EXECUTION).encode()
    assert client.post(path, content=raw).status_code == 401
    response = client.post(path, content=raw, headers=headers(raw, 'tutor:memory'))
    assert response.status_code == 503 and response.json() == {'detail': 'Memory unavailable'}


@pytest.mark.parametrize('method,path,scope,payload,component,operation', [case for case in CASES if case[3] is not None])
def test_unknown_request_fields_are_hidden(api, method, path, scope, payload, component, operation):
    app, client, _ = api
    raw = json.dumps({**payload, 'private-marker': 'not-for-response'}).encode()
    response = client.request(method, path, content=raw, headers=headers(raw, scope))
    assert response.status_code == 422 and response.json() == {'detail': 'Invalid request'}
    getattr(getattr(app.state, component), operation).assert_not_awaited()
