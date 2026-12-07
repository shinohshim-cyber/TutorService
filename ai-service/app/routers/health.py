from fastapi import APIRouter, Depends
from app.schemas.responses import StatusResponse
from app.services.health import HealthService
from app.routers.dependencies import get_health

router = APIRouter(prefix='/internal/v1/health')


@router.get('/live', response_model=None)
def live() -> StatusResponse:
    return {'status': 'UP'}


@router.get('/ready', response_model=None)
async def ready(service: HealthService = Depends(get_health)) -> StatusResponse:
    return await service.ready()
