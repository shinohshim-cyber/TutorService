import asyncio
import contextlib
import hashlib
import json
from pathlib import Path
import signal
import time
import uuid
import httpx
import jwt
from pydantic import Field
from pydantic_settings import BaseSettings,SettingsConfigDict
from app.extractor import graph


class Settings(BaseSettings):
    model_config=SettingsConfigDict(hide_input_in_errors=True)
    ai_memory_worker_jwt_key:str=Field(pattern=r'^[0-9a-fA-F]{64}$')
    spring_url:str='http://backend:8080'


class MemoryWorker:
    def __init__(self,settings):
        self.settings=settings;self.id=str(uuid.uuid4())
        self.http=httpx.AsyncClient(timeout=5,trust_env=False)
        self.graph=graph()

    async def rpc(self,path,data):
        raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode();now=int(time.time())
        claims={'iss':'tutor-memory-worker','aud':'tutor-spring','sub':'memory-worker','scope':'memory:worker','jti':str(uuid.uuid4()),'iat':now,'nbf':now,'exp':now+30,'bodyHash':hashlib.sha256(raw).hexdigest()}
        token=jwt.encode(claims,bytes.fromhex(self.settings.ai_memory_worker_jwt_key),algorithm='HS256')
        return await self.http.post(self.settings.spring_url+'/internal/v1/memory'+path,content=raw,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})

    async def process(self,job):
        result=await self.graph.ainvoke({'sources':job['sources'],'candidates':[]})
        execution={k:job[k] for k in ('attempt','fence','epoch')};execution['workerId']=self.id
        staged=await self.rpc('/jobs/'+job['id']+'/stage',{**execution,'candidates':result['candidates']})
        if staged.status_code!=204:return
        for _ in range(3):
            try:
                response=await self.rpc('/jobs/'+job['id']+'/complete',execution)
                if response.status_code in (200,409,404):return
            except httpx.HTTPError:pass
            await asyncio.sleep(.2)

    async def liveness(self):
        while True:Path('/tmp/tutor-memory-heartbeat').touch();await asyncio.sleep(5)

    async def run(self):
        live=asyncio.create_task(self.liveness());warned=0
        try:
            while True:
                try:
                    response=await self.rpc('/claim',{'workerId':self.id})
                    if response.status_code==200:await self.process(response.json())
                except Exception:
                    if time.monotonic()-warned>60:print('Memory worker dependency unavailable; retrying',flush=True);warned=time.monotonic()
                await asyncio.sleep(.5)
        finally:
            live.cancel()
            with contextlib.suppress(asyncio.CancelledError):await live
            await self.http.aclose()


async def main():
    worker=MemoryWorker(Settings());task=asyncio.create_task(worker.run())
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM,task.cancel)
    with contextlib.suppress(asyncio.CancelledError):await task


if __name__=='__main__':asyncio.run(main())
