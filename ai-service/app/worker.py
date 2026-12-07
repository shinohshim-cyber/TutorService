"""Redis transport is at-least-once; Spring/PostgreSQL owns execution authority."""
import asyncio
import contextlib
import hashlib
import json
from pathlib import Path
import time
import uuid
import signal

import httpx
import jwt
from pydantic import Field
import redis
from app.core.config import ModelSettings
from app.services.tutor import Tutor
from app.schemas.tutor import TutorInput
from app.context import ContextLimit

STREAM, GROUP = 'tutor:ai:jobs', 'ai-v1'


class Settings(ModelSettings):
    redis_host: str = 'redis'
    redis_password: str
    ai_worker_jwt_key: str = Field(pattern=r'^[0-9a-fA-F]{64}$')
    spring_url: str = 'http://backend:8080'


class StaleExecution(Exception):
    pass


class Worker:
    def __init__(self, settings):
        self.settings = settings
        self.id = str(uuid.uuid4())
        self.redis = redis.Redis(host=settings.redis_host, password=settings.redis_password, decode_responses=True, socket_timeout=3, socket_connect_timeout=3)
        self.http = httpx.AsyncClient(timeout=5, trust_env=False)
        self.tutor = Tutor(settings)
        self.stopping = False

    async def rpc(self, path, data):
        raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
        now = int(time.time())
        claims = {'iss': 'tutor-worker', 'aud': 'tutor-spring', 'sub': 'ai-worker', 'scope': 'ai:worker', 'jti': str(uuid.uuid4()), 'iat': now, 'nbf': now, 'exp': now + 30, 'bodyHash': hashlib.sha256(raw).hexdigest()}
        token = jwt.encode(claims, bytes.fromhex(self.settings.ai_worker_jwt_key), algorithm='HS256')
        timeout=70 if path.endswith('/memory/load') else 15 if path.endswith('/memory/save') else 5
        return await self.http.post(self.settings.spring_url + '/internal/v1/ai' + path, content=raw, headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},timeout=timeout)

    async def heartbeat(self, job, execution, generation):
        while not generation.done():
            await asyncio.sleep(10)
            if generation.done():
                return
            try:
                response = await self.rpc('/jobs/' + job + '/heartbeat', execution)
                if response.status_code != 204:
                    generation.cancel()
                    return
            except Exception:
                generation.cancel()
                return

    async def execute(self, claim):
        job = claim['jobId']
        execution = {name: claim[name] for name in ['generation', 'attempt', 'fence']}
        execution['workerId'] = self.id
        pending, count, seq = '', 0, 0

        async def flush():
            nonlocal pending, seq
            if not pending:
                return
            seq += 1
            response = await self.rpc('/jobs/' + job + '/preview', {**execution, 'seq': seq, 'delta': pending})
            if response.status_code != 204:
                raise StaleExecution()
            pending = ''

        async def delta(value):
            nonlocal pending, count
            count += len(value.encode())
            if count > 8000:
                raise ValueError('Output limit')
            for char in value:
                if len((pending + char).encode()) > 256:
                    await flush()
                pending += char
            if len(pending.encode()) >= 96:
                await flush()

        async def generate():
            loaded = await self.rpc('/jobs/' + job + '/memory/load', execution)
            if loaded.status_code != 200:
                if loaded.status_code==413:raise ContextLimit()
                raise StaleExecution() if loaded.status_code == 409 else RuntimeError('Memory unavailable')
            payload = {**claim['input'], 'history': loaded.json()['history'],'summary':loaded.json().get('summary',''),'memories':loaded.json().get('memories',[]),'rag':loaded.json().get('rag',[]),'graph':loaded.json().get('graph',[])}
            return await self.tutor.run(TutorInput(**payload), on_delta=delta)
        task = asyncio.create_task(generate())
        beat = asyncio.create_task(self.heartbeat(job, execution, task))
        try:
            generated=await task
            answer = generated['answer']
            await flush()
            result = {**execution, 'body': answer, 'resultHash': hashlib.sha256(answer.encode()).hexdigest()}
            saved = await self.rpc('/jobs/' + job + '/memory/save', result)
            if saved.status_code != 200:
                if saved.status_code==413:raise ContextLimit()
                raise StaleExecution() if saved.status_code == 409 else RuntimeError('Memory unavailable')
            result['checkpointId'] = saved.json()['checkpointId']
            # A lost response after commit resubmits exactly the same accepted attempt/hash.
            for _ in range(3):
                try:
                    response = await self.rpc('/jobs/' + job + '/result', result)
                    if response.status_code == 200:
                        if generated.get('usage'):
                            Path('/tmp/tutor-context-metrics.json').write_text(json.dumps(generated['usage']))
                        return True
                    if response.status_code == 409:
                        return False
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(.5)
        except ContextLimit:
            with contextlib.suppress(Exception):
                await self.rpc('/jobs/'+job+'/failure',{**execution,'errorCode':'CONTEXT_LIMIT'})
            return False
        except (asyncio.CancelledError, StaleExecution):
            return False
        except Exception as error:
            # Class only: never log provider bodies, prompts, tokens or student material.
            print('AI generation failed: '+type(error).__name__,flush=True)
            with contextlib.suppress(Exception):
                await self.rpc('/jobs/' + job + '/failure', {**execution, 'errorCode': 'MODEL_UNAVAILABLE'})
        finally:
            beat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await beat
        return False

    async def process(self, identifier, fields):
        try:
            job = str(uuid.UUID(fields['jobId']))
        except (KeyError, ValueError):
            await self.ack(identifier)
            return
        response = await self.rpc('/jobs/' + job + '/claim', {'workerId': self.id})
        done = response.status_code in (204, 404)
        if response.status_code == 200:
            done = await self.execute(response.json())
        if done:
            await self.ack(identifier)

    async def ack(self, identifier):
        await asyncio.to_thread(self.redis.xack, STREAM, GROUP, identifier)
        await asyncio.to_thread(self.redis.xdel, STREAM, identifier)

    async def liveness(self):
        while True:
            Path('/tmp/tutor-worker-heartbeat').touch()
            await asyncio.sleep(5)

    async def run(self):
        live = asyncio.create_task(self.liveness())
        warned = 0
        try:
            while not self.stopping:
                try:
                    try:
                        await asyncio.to_thread(self.redis.xgroup_create, STREAM, GROUP, id='0', mkstream=True)
                    except redis.ResponseError as error:
                        if 'BUSYGROUP' not in str(error):
                            raise
                    own = await asyncio.to_thread(self.redis.xreadgroup, GROUP, self.id, {STREAM: '0'}, count=10)
                    reclaimed = await asyncio.to_thread(self.redis.xautoclaim, STREAM, GROUP, self.id, 60000, '0-0', count=10)
                    new = await asyncio.to_thread(self.redis.xreadgroup, GROUP, self.id, {STREAM: '>'}, count=10)
                    entries = [item for _, rows in own + new for item in rows] + list(reclaimed[1])
                    seen = set()
                    for identifier, fields in entries:
                        if self.stopping:
                            break
                        if identifier not in seen:
                            seen.add(identifier)
                            await self.process(identifier, fields)
                except Exception:
                    if time.monotonic() - warned > 60:
                        print('AI worker dependency unavailable; retrying', flush=True)
                        warned = time.monotonic()
                await asyncio.sleep(1)
        finally:
            live.cancel()
            await self.http.aclose()
            self.redis.close()


async def main():
    worker = Worker(Settings())
    task = asyncio.create_task(worker.run())
    def stop():
        worker.stopping = True
        task.cancel()
    try:
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop)
    except NotImplementedError:
        pass
    with contextlib.suppress(asyncio.CancelledError):
        await task


if __name__ == '__main__':
    asyncio.run(main())
