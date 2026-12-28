from . import errors
from fastapi import APIRouter, Request
from ..schemas.common import Health

router = APIRouter()


@router.get("/health", responses=errors(), summary="Check service availability")
def health(request: Request) -> Health:
    return Health(service=request.app.title, version=request.app.version)
