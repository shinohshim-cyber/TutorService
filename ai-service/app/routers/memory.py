from uuid import UUID
from fastapi import APIRouter, Depends
from app.core.security import service_auth
from app.schemas.memory import MemoryRequest
from app.schemas.responses import MemoryLoadResponse, MemorySaveResponse
from app.services.memory import ShortMemory
from app.routers.dependencies import get_memory

router = APIRouter(prefix='/internal/v1/ai/memory', dependencies=[Depends(service_auth)])


@router.post('/{job}/load', response_model=None)
async def memory_load(job: UUID, payload: MemoryRequest, service: ShortMemory = Depends(get_memory)) -> MemoryLoadResponse:
    return await service.operation(job, payload)


@router.post('/{job}/save', response_model=None)
async def memory_save(job: UUID, payload: MemoryRequest, service: ShortMemory = Depends(get_memory)) -> MemorySaveResponse:
    return await service.operation(job, payload, save=True)
