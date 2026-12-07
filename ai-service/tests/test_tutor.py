import asyncio
import hashlib
import json
import time
import uuid

import jwt
import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app import main
from app.services.tutor import Tutor
from app.schemas.tutor import TutorInput
CHECK_MODEL = Tutor.check_model


def payload():
    return {'sessionId': str(uuid.uuid4()), 'threadId': str(uuid.uuid4()), 'turnId': str(uuid.uuid4()), 'fence': 1, 'history': [], 'question': '분수 1/2과 1/4을 더하는 방법을 알려 주세요.'}


def token(raw, **changes):
    now = int(time.time())
    claims = {'iss': 'tutor-spring', 'aud': 'tutor-ai', 'sub': 'tutor-backend', 'scope': 'tutor:generate', 'jti': str(uuid.uuid4()), 'iat': now, 'nbf': now, 'exp': now + 30, 'bodyHash': hashlib.sha256(raw).hexdigest()}
    claims.update(changes)
    return jwt.encode(claims, bytes.fromhex('ab' * 32), algorithm='HS256')


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('AI_DB_URL', 'postgresql+psycopg://unused')
    monkeypatch.setattr(main, 'create_engine', lambda *args, **kwargs: create_engine('sqlite://'))
    async def check(self):
        pass
    async def generate(self, state):
        return {'answer': '분모를 4로 맞추면 2/4 + 1/4 = 3/4입니다.'}
    monkeypatch.setattr(Tutor, 'check_model', check)
    monkeypatch.setattr(Tutor, 'generate', generate)
    with TestClient(main.app) as result:
        yield result


def send(client, body, **claims):
    raw = json.dumps(body, ensure_ascii=False).encode()
    return client.post('/internal/v1/ai/tutor', content=raw, headers={'Authorization': 'Bearer ' + token(raw, **claims), 'Content-Type': 'application/json'})


def test_graph_returns_bounded_korean_answer_and_identity(client):
    request = payload()
    response = send(client, request)
    assert response.status_code == 200
    assert response.json()['turnId'] == request['turnId']
    assert response.json()['fence'] == 1 and '3/4' in response.json()['answer']


@pytest.mark.parametrize('claims', [{'aud': 'tutor-web'}, {'scope': 'admin'}, {'sub': 'student'}, {'bodyHash': '00'}, {'exp': 1}, {'exp': int(time.time()) + 600}])
def test_internal_token_rejects_wrong_audience_scope_body_expiration(client, claims):
    assert send(client, payload(), **claims).status_code == 401


def test_unauthorized_schema_and_size_hide_inputs(client):
    assert client.post('/internal/v1/ai/tutor', json=payload()).status_code == 401
    request = {**payload(), 'studentId': 'private-student-marker'}
    response = send(client, request)
    assert response.status_code == 422 and 'private-student-marker' not in response.text
    assert send(client, {**payload(), 'question': '가' * 667}).status_code == 422
    assert send(client, {**payload(), 'history': [{'role': 'ASSISTANT', 'content': 'bad'}]}).status_code == 422
    assert client.post('/internal/v1/ai/tutor', content=b'x' * 16385).status_code == 413


def test_model_error_empty_output_and_timeout_are_sanitized(client, monkeypatch):
    async def bad(state, config=None):
        raise RuntimeError('private-model-error')
    monkeypatch.setattr(main.app.state.tutor.graph, 'ainvoke', bad)
    response = send(client, payload())
    assert response.status_code == 503 and 'private-model-error' not in response.text
    assert not main.app.state.tutor.busy
    with pytest.raises(ValueError):
        Tutor.validate({'answer': ''})
    async def slow(state, config=None):
        await asyncio.sleep(1)
    monkeypatch.setattr(main.app.state.tutor.graph, 'ainvoke', slow)
    main.app.state.settings.ai_model_timeout_seconds = 0.02
    assert send(client, payload()).status_code == 503
    assert not main.app.state.tutor.busy


def test_one_active_model_call_and_recovery(client, monkeypatch):
    async def scenario():
        entered, release = asyncio.Event(), asyncio.Event()
        async def held(state, config=None):
            entered.set()
            await release.wait()
            return {'answer': '정상 답변'}
        tutor = main.app.state.tutor
        monkeypatch.setattr(tutor.graph, 'ainvoke', held)
        first = asyncio.create_task(tutor.run(TutorInput(**payload())))
        await entered.wait()
        with pytest.raises(HTTPException) as error:
            await tutor.run(TutorInput(**payload()))
        assert error.value.status_code == 503
        release.set()
        assert (await first)['answer'] == '정상 답변'
        assert not tutor.busy
    asyncio.run(scenario())


def test_digest_mismatch_is_rejected_before_generation(client, monkeypatch):
    original = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={'models': [{'name': 'gemma4:e2b', 'digest': 'wrong-digest'}]}))
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: original(transport=transport, **kwargs))
    monkeypatch.setattr(Tutor, 'check_model', CHECK_MODEL)
    assert send(client, payload()).status_code == 503
