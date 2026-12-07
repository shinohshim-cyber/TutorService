from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.context import ContextLimit


async def context_limit(request: Request, error: ContextLimit):
    return JSONResponse(status_code=413, content={'detail': 'Context limit'})


async def invalid(request: Request, error: RequestValidationError):
    return JSONResponse(status_code=422, content={'detail': 'Invalid request'})
