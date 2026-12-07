"""ASGI composition root; public import path and engine-factory injection stay stable."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from app.context import ContextLimit
from app.core.config import Settings
from app.core.errors import context_limit, invalid
from app.core.lifespan import application_lifespan
from app.repositories.health import create_engine
from app.routers import tutor, memory, rag, graph, health


@asynccontextmanager
async def lifespan(application):
    async with application_lifespan(application, create_engine):
        yield


def create_app():
    application = FastAPI(title="TutorService internal AI service", docs_url=None, redoc_url=None,
                          openapi_url=None, lifespan=lifespan)
    for router in (graph.router, rag.router, tutor.router, memory.router, health.router):
        application.include_router(router)
    application.add_exception_handler(ContextLimit, context_limit)
    application.add_exception_handler(RequestValidationError, invalid)
    return application


app = create_app()
