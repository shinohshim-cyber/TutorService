from fastapi import APIRouter, Depends
from app.core.security import service_auth
from app.schemas.rag import ParseInput, EmbedInput
from app.schemas.responses import ParseResponse, EmbedResponse
from app.services.rag import Rag
from app.routers.dependencies import get_rag

router = APIRouter(prefix='/internal/v1/ai/rag', dependencies=[Depends(service_auth)])


@router.post('/parse', response_model=None)
async def rag_parse(payload: ParseInput, service: Rag = Depends(get_rag)) -> ParseResponse:
    return await service.parse(payload)


@router.post('/embed', response_model=None)
async def rag_embed(payload: EmbedInput, service: Rag = Depends(get_rag)) -> EmbedResponse:
    return await service.embed(payload)
