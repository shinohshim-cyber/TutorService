from contextlib import asynccontextmanager
import asyncio
import contextlib
from uuid import UUID
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field
from pydantic_settings import BaseSettings
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from app.tutor import Tutor, TutorInput, service_auth, ModelSettings
from app.memory import ShortMemory, MemoryRequest
from app.context import ContextLimit
from app.rag import Rag,ParseInput,EmbedInput
from app.graph import Graph,Schema,Snapshot,Lookup,Audit


class Settings(ModelSettings):
    neo4j_uri:str='bolt://neo4j:7687'
    neo4j_password:str=''
    rag_ollama_url: str = 'http://host.docker.internal:11434'
    ai_db_url: str
    ai_service_jwt_key: str = Field(pattern=r'^[0-9a-fA-F]{64}$')
    checkpoint_redis_password: str = ''


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    engine = create_engine(settings.ai_db_url, pool_size=2, max_overflow=0, pool_pre_ping=True)
    app.state.engine = engine
    app.state.settings = settings
    app.state.tutor = Tutor(settings)
    app.state.rag = Rag(settings)
    app.state.graph = Graph(settings)
    app.state.memory = ShortMemory(settings.ai_db_url, settings.checkpoint_redis_password) if settings.checkpoint_redis_password else None
    maintenance = asyncio.create_task(app.state.memory.maintain()) if settings.checkpoint_redis_password else None
    try:
        yield
    finally:
        if maintenance:
            maintenance.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await maintenance
        if app.state.memory:
            await app.state.memory.close()
        await app.state.graph.close()
        engine.dispose()


app = FastAPI(title="TutorService internal AI service", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


async def graph_call(request,method,payload=None):
    try:
        async with asyncio.timeout(45 if method=='schema' else 4):
            return await getattr(request.app.state.graph,method)(payload) if payload is not None else await getattr(request.app.state.graph,method)()
    except HTTPException:raise
    except Exception:raise HTTPException(503,detail='Graph unavailable') from None


@app.post('/internal/v1/ai/graph/schema', dependencies=[Depends(service_auth)])
async def graph_schema(payload:Schema,request:Request):return await graph_call(request,'schema',payload)


@app.post('/internal/v1/ai/graph/status', dependencies=[Depends(service_auth)])
async def graph_status(request:Request):return await graph_call(request,'status')


@app.post('/internal/v1/ai/graph/project', dependencies=[Depends(service_auth)])
async def graph_project(payload:Snapshot,request:Request):return await graph_call(request,'project',payload)


@app.post('/internal/v1/ai/graph/lookup', dependencies=[Depends(service_auth)])
async def graph_lookup(payload:Lookup,request:Request):return await graph_call(request,'lookup',payload)


@app.post('/internal/v1/ai/graph/audit', dependencies=[Depends(service_auth)])
async def graph_audit(payload:Audit,request:Request):return await graph_call(request,'audit',payload)


@app.post('/internal/v1/ai/rag/parse', dependencies=[Depends(service_auth)])
async def rag_parse(payload:ParseInput,request:Request):
    return await request.app.state.rag.parse(payload)


@app.post('/internal/v1/ai/rag/embed', dependencies=[Depends(service_auth)])
async def rag_embed(payload:EmbedInput,request:Request):
    return await request.app.state.rag.embed(payload)


@app.exception_handler(ContextLimit)
async def context_limit(request: Request,error: ContextLimit):
    return JSONResponse(status_code=413,content={'detail':'Context limit'})


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, error: RequestValidationError):
    return JSONResponse(status_code=422, content={'detail': 'Invalid request'})


@app.post('/internal/v1/ai/tutor', dependencies=[Depends(service_auth)])
async def tutor(payload: TutorInput, request: Request):
    return await request.app.state.tutor.run(payload)


@app.post('/internal/v1/ai/memory/{job}/load', dependencies=[Depends(service_auth)])
async def memory_load(job: UUID, payload: MemoryRequest, request: Request):
    return await request.app.state.memory.operation(job, payload)


@app.post('/internal/v1/ai/memory/{job}/save', dependencies=[Depends(service_auth)])
async def memory_save(job: UUID, payload: MemoryRequest, request: Request):
    return await request.app.state.memory.operation(job, payload, save=True)


@app.get('/internal/v1/ai/model', dependencies=[Depends(service_auth)])
async def model(request: Request):
    try:
        await request.app.state.tutor.check_model()
    except Exception:
        raise HTTPException(503, detail='Tutor unavailable') from None
    return {'status': 'UP', 'model': request.app.state.settings.ollama_model, 'digest': request.app.state.settings.ollama_model_digest, 'numCtx': 4096, 'numPredict': 256, 'concurrency': 1}


@app.get("/internal/v1/health/live")
def live() -> dict[str, str]:
    return {"status": "UP"}


@app.get("/internal/v1/health/ready")
async def ready(request: Request) -> dict[str, str]:
    try:
        with request.app.state.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        if request.app.state.memory:
            await request.app.state.memory.recover()
            await request.app.state.memory.redis.ping()
    except Exception:
        raise HTTPException(status_code=503, detail="Service unavailable") from None
    return {"status": "UP"}
