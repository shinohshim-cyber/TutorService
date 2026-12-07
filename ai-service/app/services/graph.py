"""Graph use cases; PostgreSQL remains the authoritative scope source."""
import asyncio
import hashlib
from pathlib import Path
from fastapi import HTTPException
from app.repositories.graph import GraphRepository

MIGRATION = Path(__file__).resolve().parents[1] / 'graph_migrations' / 'V001__learning_graph.cypher'


class Graph:
    def __init__(self, settings):
        self.repository = GraphRepository(settings)

    @property
    def driver(self):
        return self.repository.driver

    async def close(self):
        await self.repository.close()

    async def run(self, query, params=None):
        """Compatibility adapter for trusted internal callers."""
        return await self.repository.run(query, params)

    @staticmethod
    def checksum():
        return hashlib.sha256(MIGRATION.read_text(encoding='utf-8').replace('\r\n','\n').encode()).hexdigest()

    async def constraints(self):
        return await self.repository.constraints()

    async def status(self):
        rows = await self.repository.schema_state()
        if not rows or rows[0]['checksum'] != self.checksum() or not await self.constraints():
            return {'ready': False, 'reason': 'SCHEMA_NOT_READY'}
        return {'ready': True, 'version': 1, 'checksum': self.checksum(), 'storeId': rows[0]['storeId']}

    async def schema(self, payload):
        existing = await self.repository.schema_checksum()
        if existing and existing[0]['checksum'] != self.checksum():
            raise HTTPException(409, detail='Schema checksum mismatch')
        await self.repository.apply_schema(MIGRATION.read_text(encoding='utf-8').split(';'))
        if not await self.constraints():
            raise HTTPException(409, detail='Constraint mismatch')
        await self.repository.record_schema(self.checksum())
        return await self.status()

    async def project(self, payload):
        if not (await self.status())['ready']:
            raise HTTPException(503, detail='Graph not ready')
        return await self.repository.project(payload)

    async def audit(self, payload):
        return {'items': await self.repository.audit(payload.keys)}

    async def lookup(self, payload):
        status = await self.status()
        if not status['ready']:
            return {**status, 'paths': [], 'items': [], 'observations': []}
        return {**status, **await self.repository.lookup(payload)}

    async def call(self, method, payload=None):
        try:
            async with asyncio.timeout(45 if method == 'schema' else 4):
                operation = getattr(self, method)
                return await operation(payload) if payload is not None else await operation()
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, detail='Graph unavailable') from None
