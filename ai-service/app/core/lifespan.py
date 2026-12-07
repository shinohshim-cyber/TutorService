"""Resource composition only; cleanup runs even after partial startup/shutdown failure."""
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from app.core.config import Settings
from app.repositories.health import HealthRepository
from app.services.health import HealthService
from app.services.tutor import Tutor
from app.services.memory import ShortMemory
from app.services.rag import Rag
from app.services.graph import Graph


async def stop_maintenance(task):
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


@asynccontextmanager
async def application_lifespan(app, engine_factory):
    async with AsyncExitStack() as resources:
        settings = Settings()
        engine = engine_factory(settings.ai_db_url, pool_size=2, max_overflow=0, pool_pre_ping=True)
        resources.callback(engine.dispose)
        app.state.engine = engine
        app.state.settings = settings
        app.state.tutor = Tutor(settings)
        app.state.rag = Rag(settings)
        app.state.graph = Graph(settings)
        resources.push_async_callback(app.state.graph.close)
        app.state.memory = ShortMemory(settings.ai_db_url, settings.checkpoint_redis_password) if settings.checkpoint_redis_password else None
        if app.state.memory:
            resources.push_async_callback(app.state.memory.close)
        app.state.health = HealthService(HealthRepository(engine), app.state.memory)
        if app.state.memory:
            maintenance = asyncio.create_task(app.state.memory.maintain())
            resources.push_async_callback(stop_maintenance, maintenance)
        yield
