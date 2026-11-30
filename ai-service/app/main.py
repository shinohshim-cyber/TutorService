from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field
from pydantic_settings import BaseSettings
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from app.tutor import Tutor, TutorInput, service_auth


class Settings(BaseSettings):
    ai_db_url: str
    ai_service_jwt_key: str = Field(pattern=r'^[0-9a-fA-F]{64}$')
    ollama_url: str = 'http://host.docker.internal:11434'
    ollama_model: str = 'gemma4:e2b'
    ollama_model_digest: str = 'b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2'
    ai_model_timeout_seconds: float = Field(default=90, gt=0, le=90)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    engine = create_engine(settings.ai_db_url, pool_size=2, max_overflow=0, pool_pre_ping=True)
    app.state.engine = engine
    app.state.settings = settings
    app.state.tutor = Tutor(settings)
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="TutorService internal AI service", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, error: RequestValidationError):
    return JSONResponse(status_code=422, content={'detail': 'Invalid request'})


@app.post('/internal/v1/ai/tutor', dependencies=[Depends(service_auth)])
async def tutor(payload: TutorInput, request: Request):
    return await request.app.state.tutor.run(payload)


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
def ready(request: Request) -> dict[str, str]:
    try:
        with request.app.state.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Service unavailable") from None
    return {"status": "UP"}
