import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
from fastapi import HTTPException
from app.core import lifespan as lifecycle
from app.services.health import HealthService

APP = Path(__file__).resolve().parents[1] / 'app'


def imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (name.name for name in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield node.module or ''


def test_mvc_import_boundaries_and_query_ownership():
    forbidden = {
        'routers': ('app.repositories', 'sqlalchemy', 'neo4j', 'redis', 'langgraph', 'langchain'),
        'schemas': ('app.services', 'app.repositories', 'app.routers', 'app.main', 'sqlalchemy', 'neo4j', 'redis', 'langgraph', 'langchain', 'fastapi'),
        'services': ('app.routers', 'app.main', 'neo4j'),
        'repositories': ('app.routers', 'app.services', 'app.main'),
    }
    for layer, denied in forbidden.items():
        paths = list((APP / layer).glob('*.py'))
        assert paths, layer
        for path in paths:
            tree = ast.parse(path.read_text('utf-8'))
            for name in imports(tree):
                assert not any(name == prefix or name.startswith(prefix + '.') for prefix in denied), (path, name)
            if layer in ('services', 'repositories'):
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module == 'fastapi':
                        assert not any(name.name in ('Request', 'APIRouter', 'Depends') for name in node.names), path
            if layer in ('routers', 'services'):
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        assert not node.value.startswith(('SELECT aichat.', 'MATCH (', 'MERGE (', 'UNWIND $', 'SHOW CONSTRAINTS')), path
    checkpoint = ast.parse((APP / 'repositories/checkpoint.py').read_text('utf-8'))
    assert not any(isinstance(n, ast.Attribute) and n.attr in ('begin', 'connect', 'commit', 'rollback') for n in ast.walk(checkpoint))


def test_graph_migration_resource_is_available_after_relocation():
    from app.services.graph import Graph
    from app.services.graph import MIGRATION
    assert MIGRATION.is_file() and Graph.checksum()


def resources(monkeypatch, *, fail_start=False, fail_close=False):
    events = []
    monkeypatch.setattr(lifecycle, 'Settings', lambda: SimpleNamespace(ai_db_url='unused', checkpoint_redis_password='configured'))
    monkeypatch.setattr(lifecycle, 'Tutor', lambda settings: object())
    monkeypatch.setattr(lifecycle, 'Rag', lambda settings: object())
    async def close_graph():
        events.append('graph.close')
    monkeypatch.setattr(lifecycle, 'Graph', lambda settings: SimpleNamespace(close=close_graph))
    async def maintain():
        try:
            await asyncio.Event().wait()
        finally:
            events.append('maintenance.cancelled')
    async def close_memory():
        events.append('memory.close')
        if fail_close:
            raise RuntimeError('close failed')
    def memory(*args):
        if fail_start:
            raise RuntimeError('startup failed')
        return SimpleNamespace(maintain=maintain, close=close_memory)
    monkeypatch.setattr(lifecycle, 'ShortMemory', memory)
    engine = SimpleNamespace(dispose=lambda: events.append('engine.dispose'))
    return events, lambda *args, **kwargs: engine


@pytest.mark.parametrize('fail_close', [False, True])
def test_shutdown_cancels_maintenance_and_attempts_all_resource_cleanup(monkeypatch, fail_close):
    async def scenario():
        events, factory = resources(monkeypatch, fail_close=fail_close)
        async def run():
            async with lifecycle.application_lifespan(SimpleNamespace(state=SimpleNamespace()), factory):
                await asyncio.sleep(0)
        if fail_close:
            with pytest.raises(RuntimeError, match='close failed'):
                await run()
        else:
            await run()
        assert events == ['maintenance.cancelled', 'memory.close', 'graph.close', 'engine.dispose']
    asyncio.run(scenario())


def test_partial_startup_failure_closes_created_graph_and_engine(monkeypatch):
    async def scenario():
        events, factory = resources(monkeypatch, fail_start=True)
        with pytest.raises(RuntimeError, match='startup failed'):
            async with lifecycle.application_lifespan(SimpleNamespace(state=SimpleNamespace()), factory):
                pytest.fail('Startup failure cannot enter the request-serving scope')
        assert events == ['graph.close', 'engine.dispose']
    asyncio.run(scenario())


def test_readiness_failure_is_sanitized_and_stops_later_dependencies():
    async def scenario():
        repository = SimpleNamespace(check=Mock(side_effect=RuntimeError('private DB password')))
        memory = SimpleNamespace(recover=AsyncMock(), redis=SimpleNamespace(ping=AsyncMock()))
        with pytest.raises(HTTPException) as failure:
            await HealthService(repository, memory).ready()
        assert failure.value.status_code == 503 and failure.value.detail == 'Service unavailable'
        memory.recover.assert_not_awaited()
        memory.redis.ping.assert_not_awaited()
    asyncio.run(scenario())
