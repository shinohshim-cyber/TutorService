import asyncio
import hashlib
import hmac
import time
import re
from typing import TypedDict, Literal
from uuid import UUID

import httpx
import jwt
from fastapi import HTTPException, Request
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import START, END, StateGraph
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from app.context import Budget,ContextLimit,SYSTEM,estimate,memory_quotes,rag_quotes,graph_quotes
from app.ollama_transport import NoTruncationTransport
from app.model_slot import model_slot


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)
    ollama_url: str = 'http://host.docker.internal:11434'
    ollama_model: str = 'gemma4:e2b'
    ollama_model_digest: str = 'b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2'
    ai_model_timeout_seconds: float = Field(default=90, gt=0, le=90)
    ollama_serial_path:str=''


class Context(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: Literal['USER', 'ASSISTANT']
    content: str = Field(min_length=1, max_length=8000)


class MemoryQuote(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:UUID
    type:Literal['GOAL','PREFERENCE','WEAKNESS','PROGRESS']
    value:str=Field(min_length=1,max_length=360)
    revision:int=Field(ge=1)


class RagQuote(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:UUID
    documentId:UUID
    revision:int=Field(ge=1)
    ordinal:int=Field(ge=1)
    page:int=Field(ge=1,le=20)
    title:str=Field(max_length=100)
    body:str=Field(min_length=1,max_length=500)


class GraphQuote(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:Literal['fraction','numerator','denominator','common-denominator','fraction-addition','simplification','multiplication','division','equation','function','probability','graph']
    label:str=Field(min_length=1,max_length=30)
    depth:int=Field(ge=0,le=2)
    selfReportedDifficulty:bool
    confidence:float=Field(ge=0,le=1,allow_inf_nan=False)


class TutorInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    sessionId: UUID
    threadId: UUID
    turnId: UUID
    fence: int = Field(ge=1)
    history: list[Context] = Field(max_length=10)
    summary: str = Field(default='',max_length=2048)
    memories:list[MemoryQuote]=Field(default_factory=list,max_length=3)
    rag:list[RagQuote]=Field(default_factory=list,max_length=5)
    graph:list[GraphQuote]=Field(default_factory=list,max_length=5)
    question: str = Field(min_length=1, max_length=2000)

    @field_validator('question')
    @classmethod
    def bounded_question(cls, value):
        if not value.strip() or len(value.encode()) > 2000:
            raise ValueError('Invalid question')
        return value

    @field_validator('history')
    @classmethod
    def paired_history(cls, rows):
        if len(rows) % 2 or sum(len(r.content.encode()) for r in rows) > 14000:
            raise ValueError('Invalid history')
        if any(r.role != ('USER' if i % 2 == 0 else 'ASSISTANT') for i, r in enumerate(rows)):
            raise ValueError('Invalid history')
        return rows


async def service_auth(request: Request):
    value = request.headers.get('authorization', '')
    raw = await request.body()
    limit=180000 if request.url.path in ('/internal/v1/ai/rag/parse','/internal/v1/ai/graph/project') else 16384
    if len(raw) > limit:
        raise HTTPException(413, detail='Request too large')
    try:
        if not value.startswith('Bearer ') or len(value) > 4096:
            raise ValueError()
        claims = jwt.decode(value[7:], bytes.fromhex(request.app.state.settings.ai_service_jwt_key), algorithms=['HS256'],
                            issuer='tutor-spring', audience='tutor-ai',
                            options={'require': ['exp', 'iat', 'nbf', 'jti', 'sub', 'scope', 'bodyHash']})
        UUID(claims['jti'])
        expected_scope = 'tutor:graph' if request.url.path.startswith('/internal/v1/ai/graph/') else 'tutor:rag' if request.url.path.startswith('/internal/v1/ai/rag/') else 'tutor:memory' if request.url.path.startswith('/internal/v1/ai/memory/') else 'tutor:generate'
        if claims['sub'] != 'tutor-backend' or claims['scope'] != expected_scope:
            raise ValueError()
        if not 0 < claims['exp'] - claims['iat'] <= 30 or claims['nbf'] != claims['iat']:
            raise ValueError()
        if not hmac.compare_digest(claims['bodyHash'], hashlib.sha256(raw).hexdigest()):
            raise ValueError()
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise HTTPException(401, detail='Unauthorized') from None


class State(TypedDict):
    question: str
    history: list[Context]
    answer: str
    summary: str
    usage: dict
    memories:list[MemoryQuote]
    rag:list[RagQuote]
    graph:list[GraphQuote]


class Tutor:
    def __init__(self, settings):
        self.settings = settings
        self.busy = False
        self.model = ChatOllama(model=settings.ollama_model, base_url=settings.ollama_url, temperature=0,
                                num_ctx=4096, num_predict=256, reasoning=False, keep_alive='5m',
                                client_kwargs={'timeout': settings.ai_model_timeout_seconds, 'trust_env': False},
                                async_client_kwargs={'transport':NoTruncationTransport()})
        graph = StateGraph(State)
        graph.add_node('prepare', lambda state: state)
        graph.add_node('generate', self.generate)
        graph.add_node('validate', self.validate)
        graph.add_edge(START, 'prepare')
        graph.add_edge('prepare', 'generate')
        graph.add_edge('generate', 'validate')
        graph.add_edge('validate', END)
        self.graph = graph.compile()

    async def check_model(self):
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            response = await client.get(self.settings.ollama_url + '/api/tags')
            response.raise_for_status()
            matches = [m for m in response.json().get('models', []) if m.get('name') == self.settings.ollama_model]
            if len(matches) != 1 or matches[0].get('digest') != self.settings.ollama_model_digest:
                raise ValueError('Model mismatch')
            info=await client.post(self.settings.ollama_url+'/api/show',json={'model':self.settings.ollama_model})
            info.raise_for_status()
            limits=[v for k,v in info.json().get('model_info',{}).items() if k.endswith('.context_length') and isinstance(v,int)]
            if not limits or max(limits)<4096:raise ValueError('Model context mismatch')

    async def generate(self, state, config=None):
        history=[c.model_dump() for c in state['history']]
        memories=[m.model_dump(mode='json') for m in state.get('memories',[])]
        documents=[r.model_dump(mode='json') for r in state.get('rag',[])]
        paths=[p.model_dump(mode='json') for p in state.get('graph',[])]
        projected=estimate(history,state.get('summary',''),state['question'],memory_quotes(memories),rag_quotes(documents),graph_quotes(paths))
        if projected>Budget().input or len(history)+1>10:raise ContextLimit()
        messages = [SystemMessage(content=SYSTEM)]
        if paths:messages.append(HumanMessage(content=graph_quotes(paths)))
        if documents:messages.append(HumanMessage(content=rag_quotes(documents)))
        if memories:messages.append(HumanMessage(content=memory_quotes(memories)))
        if state.get('summary'):messages.append(HumanMessage(content=re.sub(r'\[자료\d+\]','',state['summary'])))
        messages += [(HumanMessage if c.role == 'USER' else AIMessage)(content=re.sub(r'\[자료\d+\]','',c.content)) for c in state['history']]
        messages.append(HumanMessage(content=state['question']))
        result = await self.model.ainvoke(messages, config=config)
        return {'answer': result.content,'usage':self.validate_usage(result.response_metadata,projected)}

    @staticmethod
    def validate_usage(metadata,projected):
        prompt=metadata.get('prompt_eval_count');output=metadata.get('eval_count')
        if not isinstance(prompt,int) or not isinstance(output,int) or prompt<=0 or output<0:
            raise ValueError('Missing model usage')
        if prompt>projected or prompt>Budget().input or output>256 or prompt+output+Budget().safety>4096:
            raise ContextLimit('Model usage exceeds budget')
        return {'promptTokens':prompt,'outputTokens':output,'estimatedTokens':projected,'limit':4096,'thinking':False}

    @staticmethod
    def validate(state):
        answer = state.get('answer')
        if not isinstance(answer, str) or not answer.strip() or len(answer.encode()) > 8000 or any(ord(c) < 32 and c not in '\n\t' or ord(c) == 127 for c in answer):
            raise ValueError('Invalid answer')
        if any(not 1<=int(label)<=len(state.get('rag',[])) for label in re.findall(r'\[자료(\d+)\]',answer)):raise ValueError('Invalid citation')
        return {'answer': answer.strip()}

    async def run(self, request: TutorInput, on_delta=None):
        Budget().admit(request.question)
        # No await separates the check/set; a single event loop admits one invocation.
        if self.busy:
            raise HTTPException(503, detail='Tutor busy')
        self.busy = True
        started = time.monotonic()
        try:
            async with asyncio.timeout(self.settings.ai_model_timeout_seconds),model_slot(self.settings.ollama_url,self.settings.ollama_serial_path):
                await self.check_model()
                initial = {'question': request.question, 'history': request.history, 'answer': '', 'summary':request.summary,'memories':request.memories,'rag':request.rag,'graph':request.graph,'usage':{}}
                config = {'recursion_limit': 5, 'callbacks': []}
                if on_delta is None:
                    state = await self.graph.ainvoke(initial, config=config)
                else:
                    state = initial
                    async for mode, data in self.graph.astream(initial, config=config, stream_mode=['messages', 'values']):
                        if mode == 'messages' and isinstance(data[0].content, str) and data[0].content:
                            await on_delta(data[0].content)
                        elif mode == 'values':
                            state = data
                    self.validate(state)
            return {'turnId': str(request.turnId), 'fence': request.fence, 'answer': state['answer'],'usage':state.get('usage',{}), 'elapsedMs': round((time.monotonic() - started) * 1000)}
        except ContextLimit:
            raise
        except Exception:
            raise HTTPException(503, detail='Tutor unavailable') from None
        finally:
            self.busy = False
