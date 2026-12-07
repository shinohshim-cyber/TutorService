"""All saver paths run under the database's execution/lifecycle row locks."""
import asyncio
import hashlib
import json
import logging
import time
from typing import TypedDict

from fastapi import HTTPException
from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from langgraph.graph import StateGraph, START, END
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.schemas.tutor import Context
from app.repositories.checkpoint import CheckpointRepository
from app.checkpoint_schema_v1 import ensure
from app.context import empty,flatten,prepare,remember,ContextLimit

SWEEP_TIMEOUT_SECONDS = 5

def window(rows):
    """Phase4's small model budget, retaining complete most-recent pairs."""
    result, size = [], 0
    for i in range(len(rows)-2, -1, -2):
        pair = rows[i:i+2]
        count = sum(len(r['content'].encode()) for r in pair)
        if size + count > 600 or len(result) >= 4:
            break
        result = pair + result
        size += count
    return result


class Dialogue(TypedDict):
    context: dict


class ShortMemory:
    def __init__(self, database_url, password):
        self.engine = create_async_engine(database_url, pool_size=4, max_overflow=0, pool_pre_ping=True,
            connect_args={'options':'-c statement_timeout=10000 -c lock_timeout=5000'})
        self.repository = CheckpointRepository()
        # These calls run while lifecycle rows are locked. Retry on the next
        # maintenance tick/job attempt, never with hidden backoff inside a lock.
        self.redis = Redis(host='checkpoint-redis', password=password, socket_timeout=2, socket_connect_timeout=2,
                           retry=Retry(NoBackoff(), 0))
        self.saver = AsyncRedisSaver(redis_client=self.redis, ttl={'refresh_on_read': False})
        graph = StateGraph(Dialogue)
        graph.add_node('remember', lambda state: state)
        graph.add_edge(START, 'remember')
        graph.add_edge('remember', END)
        self.graph = graph.compile(checkpointer=self.saver)
        self.ready = False
        self.setup_lock = asyncio.Lock()
        self.recovered = False
        self.recovery_lock = asyncio.Lock()

    async def setup(self):
        async with self.setup_lock:
            if not self.ready:
                await ensure(self.saver,self.redis)
                self.ready = True

    async def guard(self, connection, job, request):
        return await self.repository.guard(connection, job, request)

    async def read_state(self, scope):
        config = scope.get('head')
        if scope['deleted'] or not config:
            return empty()
        if not scope['active'] and scope.get('expiresAt') is not None and scope['expiresAt'] <= time.time():
            return empty()
        saved = await self.saver.aget_tuple(config)
        if saved is None:
            return empty()
        state=saved.checkpoint['channel_values'].get('context')
        if state is not None:
            if state.get('version')!=1 or len(state['turns'])>5:
                raise ValueError('Invalid context version')
            for row in flatten(state['turns']):Context(**row)
            return state
        values = saved.checkpoint['channel_values'].get('history', [])
        for row in values:
            Context(**row)
        state=empty()
        rows=window(values)
        state['turns']=[{'question':rows[i]['content'],'answer':rows[i+1]['content'],
            'source':{'checkpointId':config['configurable']['checkpoint_id'],'pair':i//2},'seq':0}
            for i in range(0,len(rows),2)]
        return state

    async def read(self,scope):
        return flatten((await self.read_state(scope))['turns'])

    async def operation(self, job, request, save=False):
        try:
            await self.recover()
            # No model call or background saver task escapes this transaction.
            async with self.engine.begin() as connection:
                scope = await self.guard(connection, job, request)
                if request.memoryEpoch!=scope['memoryEpoch']:raise HTTPException(409,detail='Memory conflict')
                original = await self.read_state(scope)
                memories=[m.model_dump(mode='json') for m in request.memories]
                documents=[d.model_dump(mode='json') for d in request.rag]
                paths=[p.model_dump(mode='json') for p in request.graph]
                if not save:
                    _,history,summary,info=prepare(original,request.question or '',memories=memories,rag=documents,graph=paths)
                    selected=[m for m in memories if m['id'] in info['memoryIds']]
                    return {'history':history,'summary':summary,'memories':selected,'rag':[d for d in documents if d['id'] in info['ragIds']],'graph':[p for p in paths if p['id'] in info['graphIds']],'estimatedTokens':info['after'],'estimator':info['estimator']}
                if not request.question or not request.answer:
                    raise HTTPException(422, detail='Invalid memory state')
                namespace = f'{job}-{request.attempt}-{request.fence}'
                # checkpoint_ns is reserved for LangGraph subgraphs. Isolate executions
                # in a server-issued storage thread ID, distinct from the business thread.
                config = {'configurable': {'thread_id': scope['sessionId']+'-'+namespace, 'checkpoint_ns': ''}}
                state,meta=remember(original,request.question,request.answer,job,scope['jobSeq'],memories=memories,rag=documents,graph=paths)
                # Run the dialogue-state graph through all official checkpoint and
                # pending-write paths; its saver tasks finish before releasing DB locks.
                await self.graph.ainvoke({'context':state}, config=config)
                final = {**(await self.graph.aget_state(config)).config,'context_meta':meta}
                await self.guard(connection, job, request)  # lease may have elapsed during Redis I/O
                await self.repository.stage(connection, job, request, json.dumps(final),
                    hashlib.sha256(request.answer.encode()).hexdigest())
                return {'checkpointId':final['configurable']['checkpoint_id']}
        except ContextLimit:
            raise HTTPException(413,detail='Context limit') from None
        except DBAPIError as error:
            if getattr(error.orig, 'sqlstate', None) == 'P0001':
                raise HTTPException(409, detail='Memory conflict') from None
            raise HTTPException(503, detail='Memory unavailable') from None
        except HTTPException:
            raise
        except Exception as error:
            logging.getLogger(__name__).warning('Memory operation unavailable (%s)',type(error).__name__)
            raise HTTPException(503, detail='Memory unavailable') from None

    async def keys(self, session):
        rows = []
        for prefix in ('checkpoint', 'checkpoint_latest', 'checkpoint_write', 'write_keys_zset'):
            rows += [key async for key in self.redis.scan_iter(match=f'{prefix}:{session}-*', count=100)]
        return rows

    async def sweep_session(self, session):
        # Cancellation exits/rolls back the transaction before the next tick.
        async with asyncio.timeout(SWEEP_TIMEOUT_SECONDS), self.engine.begin() as connection:
            scope = await self.repository.scope(connection, session)
            head = scope.get('head')
            keep = set()
            if head:
                keep.add(head['configurable']['thread_id'][len(str(session))+1:])
            if scope.get('runningNamespace'):
                keep.add(scope['runningNamespace'])
            expired = not scope['active'] and scope.get('expiresAt') is not None and scope['expiresAt'] <= time.time()
            for key in await self.keys(session):
                namespace = key.decode().split(':')[1][len(str(session))+1:]
                if scope['deleted'] or expired or namespace not in keep:
                    await self.redis.delete(key)
                elif scope['active']:
                    await self.redis.persist(key)
                elif scope.get('expiresAt') is not None:
                    await self.redis.pexpireat(key, int(scope['expiresAt'] * 1000))
            if scope['deleted']:
                await self.repository.swept(connection, session)

    async def sweep(self):
        await self.setup()
        async with self.engine.connect() as connection:
            sessions = await self.repository.sessions(connection)
        for session in sessions:
            await self.sweep_session(session)

    async def maintain(self):
        while True:
            try:
                await self.recover()
                await self.sweep()
            except Exception:
                # No Redis/Saver exception details, keys or dialogue in logs.
                pass
            await asyncio.sleep(1)

    async def recover(self):
        async with self.recovery_lock:
            if not self.recovered:
                await self.sweep()
                self.recovered = True

    async def close(self):
        await self.redis.aclose()
        await self.engine.dispose()
