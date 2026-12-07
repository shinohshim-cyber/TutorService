import asyncio
import hashlib
import uuid
import httpx
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from app.worker import Worker, Settings
from app.schemas.tutor import TutorInput


def claim():
    job, session = str(uuid.uuid4()), str(uuid.uuid4())
    return {'jobId': job, 'generation': 1, 'attempt': 1, 'fence': 3, 'input': {'sessionId': session, 'threadId': str(uuid.uuid4()), 'turnId': job, 'fence': 3, 'history': [], 'question': '가상 질문'}}


def test_real_graph_streams_message_chunks(monkeypatch):
    async def scenario():
        worker = Worker(Settings(redis_password='unused', ai_worker_jwt_key='ab' * 32))
        worker.tutor.model = FakeListChatModel(responses=['가상 스트리밍 답변'])
        monkeypatch.setattr(worker.tutor,'validate_usage',lambda metadata,projected:{'promptTokens':1,'outputTokens':1,'estimatedTokens':projected})
        async def check():
            pass
        monkeypatch.setattr(worker.tutor, 'check_model', check)
        chunks = []
        async def collect(value):
            chunks.append(value)
        try:
            result = await worker.tutor.run(TutorInput(**claim()['input']), on_delta=collect)
            assert ''.join(chunks) == result['answer'] == '가상 스트리밍 답변'
            assert len(chunks) > 1
        finally:
            await worker.http.aclose()
            worker.redis.close()
    asyncio.run(scenario())


def test_worker_batches_utf8_preview_and_retries_identical_result(monkeypatch):
    async def scenario():
        worker = Worker(Settings(redis_password='unused', ai_worker_jwt_key='ab' * 32))
        calls = []
        class Fake:
            async def run(self, payload, on_delta):
                await on_delta('가' * 100)
                return {'answer': '정상 답변'}
        worker.tutor = Fake()
        async def rpc(path, data):
            calls.append((path, data))
            if path.endswith('/memory/load'):
                return httpx.Response(200,json={'history':[]})
            if path.endswith('/memory/save'):
                return httpx.Response(200,json={'checkpointId':str(uuid.uuid4())})
            if path.endswith('/result'):
                if len([p for p, _ in calls if p.endswith('/result')]) == 1:
                    raise httpx.ReadError('lost response')
                return httpx.Response(200)
            return httpx.Response(204)
        monkeypatch.setattr(worker, 'rpc', rpc)
        try:
            assert await worker.execute(claim())
            previews = [v for p, v in calls if p.endswith('/preview')]
            assert [p['seq'] for p in previews] == [1, 2]
            assert all(len(p['delta'].encode()) <= 256 for p in previews)
            results = [v for p, v in calls if p.endswith('/result')]
            assert results[0] == results[1]
            assert results[0]['resultHash'] == hashlib.sha256('정상 답변'.encode()).hexdigest()
        finally:
            await worker.http.aclose()
            worker.redis.close()
    asyncio.run(scenario())


def test_worker_rejected_preview_never_submits_result(monkeypatch):
    async def scenario():
        worker = Worker(Settings(redis_password='unused', ai_worker_jwt_key='ab' * 32))
        calls = []
        class Fake:
            async def run(self, payload, on_delta):
                await on_delta('가' * 100)
                return {'answer': '거절되어야 할 결과'}
        worker.tutor = Fake()
        async def rpc(path, data):
            calls.append(path)
            if path.endswith('/memory/load'):
                return httpx.Response(200,json={'history':[]})
            return httpx.Response(409)
        monkeypatch.setattr(worker, 'rpc', rpc)
        try:
            assert not await worker.execute(claim())
            assert not any(path.endswith('/result') for path in calls)
        finally:
            await worker.http.aclose()
            worker.redis.close()
    asyncio.run(scenario())


def test_worker_rejected_checkpoint_never_submits_result(monkeypatch):
    async def scenario():
        worker=Worker(Settings(redis_password='unused',ai_worker_jwt_key='ab'*32))
        calls=[]
        class Fake:
            async def run(self,payload,on_delta):
                return {'answer':'가상 답변'}
        worker.tutor=Fake()
        async def rpc(path,data):
            calls.append(path)
            if path.endswith('/memory/load'):
                return httpx.Response(200,json={'history':[]})
            return httpx.Response(409)
        monkeypatch.setattr(worker,'rpc',rpc)
        try:
            assert not await worker.execute(claim())
            assert any(p.endswith('/memory/save') for p in calls)
            assert not any(p.endswith('/result') for p in calls)
        finally:
            await worker.http.aclose()
            worker.redis.close()
    asyncio.run(scenario())
