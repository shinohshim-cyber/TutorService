import asyncio
import hashlib
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlalchemy.exc import DBAPIError
from app.context import empty
from app.repositories.checkpoint import CheckpointRepository
from app.repositories.graph import GraphRepository
from app.schemas.memory import MemoryRequest
from app.schemas.graph import Snapshot
from app.services.memory import ShortMemory


@pytest.mark.parametrize('blocked_step', ['scan', 'delete'])
def test_sweep_timeout_rolls_back_before_unlock_and_can_recover(monkeypatch, blocked_step):
    import app.services.memory as memory_module
    monkeypatch.setattr(memory_module, 'SWEEP_TIMEOUT_SECONDS', 0.01)

    async def scenario():
        events = []
        session = uuid4()
        connection = SimpleNamespace(active=False)
        blocked = True

        @asynccontextmanager
        async def begin():
            connection.active = True
            try:
                yield connection
            except BaseException:
                events.append('rollback')
                raise
            else:
                events.append('commit')
            finally:
                connection.active = False

        async def scope(conn, identifier):
            assert conn is connection and conn.active and identifier == session
            return {'deleted': True, 'active': False}

        async def wait_at(step):
            assert connection.active
            if blocked and step == blocked_step:
                try:
                    await asyncio.Event().wait()
                finally:
                    assert connection.active
                    events.append('redis-cancelled')

        async def keys(identifier):
            await wait_at('scan')
            return [('checkpoint:' + str(session) + '-candidate:').encode()]

        async def delete(key):
            await wait_at('delete')

        async def swept(conn, identifier):
            assert conn is connection and conn.active
            events.append('swept')

        service = ShortMemory.__new__(ShortMemory)
        service.engine = SimpleNamespace(begin=begin)
        service.repository = SimpleNamespace(scope=scope, swept=swept)
        service.redis = SimpleNamespace(delete=delete)
        service.keys = keys
        with pytest.raises(TimeoutError):
            await service.sweep_session(session)
        assert events == ['redis-cancelled', 'rollback']
        assert not connection.active
        blocked = False
        await service.sweep_session(session)
        assert events == ['redis-cancelled', 'rollback', 'swept', 'commit']
        assert not connection.active
    asyncio.run(scenario())


@pytest.mark.parametrize('reject_second_guard', [False, True])
def test_memory_saver_and_second_guard_stage_share_one_transaction(reject_second_guard):
    async def scenario():
        events, scopes = [], []
        job = uuid4()
        request = MemoryRequest(workerId=uuid4(), generation=3, attempt=2, fence=7, question='질문', answer='답변')
        scope = {'memoryEpoch': 0, 'sessionId': str(uuid4()), 'jobSeq': 1}
        class Connection:
            active = False
            guards = 0
            async def execute(self, statement, params):
                assert self.active
                scopes.append(self)
                if 'checkpoint_guard(' in str(statement):
                    events.append('guard'); self.guards += 1
                    assert params == {'j': job, 'w': request.workerId, 'g': 3, 'a': 2, 'f': 7}
                    if self.guards == 2 and reject_second_guard:
                        raise DBAPIError('guard', {}, SimpleNamespace(sqlstate='P0001'))
                    return SimpleNamespace(scalar_one=lambda: scope)
                assert 'checkpoint_stage(' in str(statement)
                assert params['h'] == hashlib.sha256('답변'.encode()).hexdigest()
                assert '답변' not in str(statement)
                events.append('stage')
        connection = Connection()
        @asynccontextmanager
        async def begin():
            events.append('begin'); connection.active = True
            try:
                yield connection
            except BaseException:
                events.append('rollback'); raise
            else:
                events.append('commit')
            finally:
                connection.active = False
        class Dialogue:
            async def ainvoke(self, state, config):
                assert connection.active
                await asyncio.sleep(0)
                assert connection.active
                events.append('saver')
            async def aget_state(self, config):
                return SimpleNamespace(config={'configurable': {**config['configurable'], 'checkpoint_id': 'saved'}})
        service = ShortMemory.__new__(ShortMemory)
        service.engine = SimpleNamespace(begin=begin)
        service.repository = CheckpointRepository()
        service.graph = Dialogue()
        async def recover(): pass
        async def read_state(value): return empty()
        service.recover, service.read_state = recover, read_state
        if reject_second_guard:
            with pytest.raises(HTTPException) as failure:
                await service.operation(job, request, save=True)
            assert failure.value.status_code == 409
            assert events == ['begin', 'guard', 'saver', 'guard', 'rollback']
        else:
            assert await service.operation(job, request, save=True) == {'checkpointId': 'saved'}
            assert events == ['begin', 'guard', 'saver', 'guard', 'stage', 'commit']
        assert scopes and all(value is connection for value in scopes)
        assert not connection.active
    asyncio.run(scenario())


@pytest.mark.parametrize('case', ['accepted', 'stale', 'conflict', 'identity_collision'])
def test_graph_projection_mutations_keep_one_explicit_transaction(case):
    async def scenario():
        payload = Snapshot(kind='DOCUMENT', entityId=uuid4(), version=2, token=uuid4(), active=False)
        events = []
        class Transaction:
            committed = False
            async def __aenter__(self): events.append('begin'); return self
            async def __aexit__(self, *error): events.append('exit' if self.committed else 'rollback')
            async def run(self, query, params):
                assert params['key'] == payload.key
                assert params['entity'] == str(payload.entityId)
                events.append(query)
                if query.startswith('MERGE (s:TutorGraphScope'):
                    row = {'kind': 'DOCUMENT', 'version': 3 if case == 'stale' else 2 if case == 'conflict' else 0,
                           'token': 'other', 'hash': 'other'}
                else:
                    row = {'count': 1 if case == 'identity_collision' else 0}
                async def single(): return row
                return SimpleNamespace(single=single)
            async def commit(self): events.append('commit'); self.committed = True
        tx = Transaction()
        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self, *error): pass
            async def begin_transaction(self, **kwargs):
                assert kwargs == {'timeout': 5}
                return tx
        class Driver:
            def session(self, **kwargs):
                assert kwargs == {'database': 'neo4j'}
                return Session()
        repository = GraphRepository(SimpleNamespace(neo4j_password=''))
        repository.driver = Driver()
        if case == 'identity_collision':
            with pytest.raises(HTTPException) as failure:
                await repository.project(payload)
            assert failure.value.status_code == 409
        else:
            result = await repository.project(payload)
            assert result == ({'accepted': True, 'version': 2, 'token': str(payload.token)} if case == 'accepted'
                              else {'accepted': False, 'reason': case.upper()})
        assert tx.committed == (case == 'accepted')
        assert events[-1] == ('exit' if case == 'accepted' else 'rollback')
        assert events.count('commit') == (1 if case == 'accepted' else 0)
    asyncio.run(scenario())
