from fastapi import APIRouter, Depends
from app.core.security import service_auth
from app.schemas.tutor import TutorInput
from app.schemas.responses import TutorResponse, ModelResponse
from app.services.health import model_status
from app.services.tutor import Tutor
from app.core.config import Settings
from app.routers.dependencies import get_tutor, get_settings

router = APIRouter(prefix='/internal/v1/ai', dependencies=[Depends(service_auth)])


@router.post('/tutor', response_model=None)
async def tutor(payload: TutorInput, service: Tutor = Depends(get_tutor)) -> TutorResponse:
    return await service.run(payload)


@router.get('/model', response_model=None)
async def model(service: Tutor = Depends(get_tutor), settings: Settings = Depends(get_settings)) -> ModelResponse:
    return await model_status(service, settings)
