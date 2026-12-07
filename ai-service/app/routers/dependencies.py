from fastapi import HTTPException, Request
from app.services.tutor import Tutor
from app.services.memory import ShortMemory
from app.services.rag import Rag
from app.services.graph import Graph
from app.services.health import HealthService
from app.core.config import Settings


def get_tutor(request: Request) -> Tutor:
    return request.app.state.tutor


def get_memory(request: Request) -> ShortMemory:
    memory = request.app.state.memory
    if memory is None:
        raise HTTPException(503, detail='Memory unavailable')
    return memory


def get_rag(request: Request) -> Rag:
    return request.app.state.rag


def get_graph(request: Request) -> Graph:
    return request.app.state.graph


def get_health(request: Request) -> HealthService:
    return request.app.state.health


def get_settings(request: Request) -> Settings:
    return request.app.state.settings
