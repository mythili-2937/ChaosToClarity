from . import errors
from ..config import ANALYSIS_CHARACTER_LIMIT
from fastapi import APIRouter, Request, Response
from ..schemas.common import Health, PublicSettings

router = APIRouter()


@router.get("/health", responses=errors(), summary="Check service availability")
def health(request: Request) -> Health:
    return Health(service=request.app.title, version=request.app.version)


@router.get("/config", responses=errors(), summary="Read public interface settings")
async def public_settings(request: Request, response: Response) -> PublicSettings:
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    return PublicSettings(
        max_upload_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        document_ttl_minutes=settings.DOCUMENT_TTL_MINUTES,
        analysis_character_limit=ANALYSIS_CHARACTER_LIMIT,
        analysis_configured=bool(settings.GEMINI_API_KEY.get_secret_value().strip()
                                 and settings.GEMINI_MODEL.strip()),
    )
