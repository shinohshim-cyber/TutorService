import asyncio
import base64
import json
import math
import sys
import httpx
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field
from app.tutor import ModelSettings
from app.model_slot import model_slot

MODEL='bge-m3:latest'
DIGEST='7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab'
PROFILE='bge-m3-79076464-1024-byte500-80-v1'


class ParseInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    contentBase64:str=Field(max_length=174764)
    mediaType:str


class EmbedInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    texts:list[str]=Field(min_length=1,max_length=4)


class Rag:
    def __init__(self,settings):
        self.settings=settings;self.busy=False;self.parsing=False

    async def parse(self,payload):
        if self.parsing:raise HTTPException(503,detail='Parser busy')
        self.parsing=True;process=None
        try:
            process=await asyncio.create_subprocess_exec(sys.executable,'-X','utf8','-m','app.rag_parser',stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
            out,_=await asyncio.wait_for(process.communicate(payload.model_dump_json().encode()),10)
            if process.returncode or len(out)>150000:raise ValueError()
            return json.loads(out)
        except asyncio.CancelledError:raise
        except Exception:raise HTTPException(422,detail='Invalid document') from None
        finally:
            self.parsing=False
            if process is not None and process.returncode is None:
                process.kill();await process.wait()

    async def embed(self,payload):
        if any(not t.strip() or len(t.encode())>1600 for t in payload.texts):raise HTTPException(422,detail='Invalid embedding input')
        if self.busy:raise HTTPException(503,detail='Embedding busy')
        self.busy=True
        try:
            async with asyncio.timeout(50),model_slot(self.settings.rag_ollama_url,getattr(self.settings,'ollama_serial_path','')),httpx.AsyncClient(timeout=45,trust_env=False) as client:
                tags=await client.get(self.settings.rag_ollama_url+'/api/tags');tags.raise_for_status()
                if not any(m.get('name')==MODEL and m.get('digest')==DIGEST for m in tags.json().get('models',[])):raise ValueError('Model')
                show=await client.post(self.settings.rag_ollama_url+'/api/show',json={'model':MODEL});show.raise_for_status()
                limits=[v for k,v in show.json().get('model_info',{}).items() if k.endswith('.context_length') and isinstance(v,int)]
                if not limits or max(limits)<2048:raise ValueError('Context')
                response=await client.post(self.settings.rag_ollama_url+'/api/embed',json={'model':MODEL,'input':payload.texts,'truncate':False,'keep_alive':'5m'})
                response.raise_for_status();vectors=response.json().get('embeddings',[])
                if len(vectors)!=len(payload.texts):raise ValueError('Count')
                for row in vectors:
                    if len(row)!=1024 or not all(isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v) for v in row) or sum(v*v for v in row)<1e-12:raise ValueError('Dimension/value')
                return {'profile':PROFILE,'digest':DIGEST,'vectors':vectors}
        except asyncio.CancelledError:raise
        except Exception:raise HTTPException(503,detail='Embedding unavailable') from None
        finally:self.busy=False
