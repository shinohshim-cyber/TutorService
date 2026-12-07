import asyncio
import time
import re
from typing import TypedDict
import httpx
from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import START, END, StateGraph
from app.schemas.tutor import Context, MemoryQuote, RagQuote, GraphQuote, TutorInput
from app.context import Budget, ContextLimit, SYSTEM, estimate, memory_quotes, rag_quotes, graph_quotes
from app.ollama_transport import NoTruncationTransport
from app.model_slot import model_slot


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
