from fastapi import APIRouter, Depends
from app.core.security import service_auth
from app.schemas.graph import Schema, Snapshot, Lookup, Audit
from app.schemas.responses import GraphStatusResponse, GraphProjectionResponse, GraphLookupResponse, GraphAuditResponse
from app.services.graph import Graph
from app.routers.dependencies import get_graph

router = APIRouter(prefix='/internal/v1/ai/graph', dependencies=[Depends(service_auth)])


@router.post('/schema', response_model=None)
async def graph_schema(payload: Schema, service: Graph = Depends(get_graph)) -> GraphStatusResponse:
    return await service.call('schema', payload)


@router.post('/status', response_model=None)
async def graph_status(service: Graph = Depends(get_graph)) -> GraphStatusResponse:
    return await service.call('status')


@router.post('/project', response_model=None)
async def graph_project(payload: Snapshot, service: Graph = Depends(get_graph)) -> GraphProjectionResponse:
    return await service.call('project', payload)


@router.post('/lookup', response_model=None)
async def graph_lookup(payload: Lookup, service: Graph = Depends(get_graph)) -> GraphLookupResponse:
    return await service.call('lookup', payload)


@router.post('/audit', response_model=None)
async def graph_audit(payload: Audit, service: Graph = Depends(get_graph)) -> GraphAuditResponse:
    return await service.call('audit', payload)
