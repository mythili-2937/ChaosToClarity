from fastapi import APIRouter
from ..config import APP_NAME
from ..schemas.common import Health

router = APIRouter()


@router.get("/health")
def health() -> Health:
    return Health(service=APP_NAME)
