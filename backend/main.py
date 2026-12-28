import asyncio
from contextlib import suppress
from .services.document_store import DocumentStore
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import config
from .routes import health, analysis, eligibility, document
from .schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger("uvicorn.error")


async def sweep(store):
    while True:
        await asyncio.sleep(30)
        store.purge()


class LimitUpload:
    """Bound multipart requests before the framework spools large files."""
    def __init__(self, app, limit):
        self.app = app
        self.limit = limit + 65536  # multipart envelope

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        remaining = self.limit

        async def bounded():
            nonlocal remaining
            message = await receive()
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise HTTPException(413)
            return message

        await self.app(scope, bounded, send)


@asynccontextmanager
async def lifespan(application: FastAPI):
    settings = application.state.settings
    if not (config.FRONTEND / "index.html").is_file():
        raise RuntimeError("Missing frontend/index.html")
    settings.UPLOAD_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    logger.info("Starting %s (%s)", application.title, settings.APP_ENV)
    task = asyncio.create_task(sweep(application.state.documents))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        application.state.documents.records.clear()
        logger.info("Stopping %s", application.title)


async def handle_error(request, exc):
    status = exc.status_code if isinstance(exc, HTTPException) else 500
    if isinstance(exc, RequestValidationError):
        status = 422
    code, message = {
        400: ("BAD_REQUEST", "Invalid or unreadable document. Use an unlocked PDF or DOCX with selectable text."),
        403: ("ACCESS_DENIED", "Access denied."),
        404: ("NOT_FOUND", "Resource not found."),
        409: ("CONFLICT", "Complete document analysis before continuing."),
        405: ("METHOD_NOT_ALLOWED", "Unsupported method."),
        413: ("FILE_TOO_LARGE", "File too large."),
        415: ("INVALID_FILE_TYPE", "Only PDF and DOCX are supported."),
        422: ("VALIDATION_ERROR", "Check the request fields and try again."),
        501: ("NOT_IMPLEMENTED", getattr(exc, "detail", "Unavailable.")),
        500: ("INTERNAL_ERROR", "Internal server error."),
        503: ("SERVICE_UNAVAILABLE", "Service unavailable. For analysis, check the Gemini key, model and quota."),
    }.get(status, ("REQUEST_ERROR", "Request failed."))
    if request.url.path.endswith("/documents/analyze"):
        if status == 413:
            message = "Too much text for analysis. Try a shorter document."
        elif status == 409:
            message = "Analysis is still running. Please retry shortly."
    if status == 503 and request.url.path.endswith("/documents/upload"):
        message = "Document storage is full. Delete a previous upload or retry later."
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    headers = exc.headers if isinstance(exc, HTTPException) else None
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


def create_app(settings: config.Settings | None = None) -> FastAPI:
    settings = settings or config.load_settings()
    application = FastAPI(title=settings.APP_NAME, version=config.VERSION, lifespan=lifespan)
    application.state.settings = settings
    application.state.documents = DocumentStore(settings.DOCUMENT_TTL_MINUTES)
    application.add_middleware(LimitUpload, limit=settings.MAX_UPLOAD_SIZE_MB * 1024**2)
    for error in (Exception, RequestValidationError, HTTPException):
        application.add_exception_handler(error, handle_error)
    for module in (health, document, analysis, eligibility):
        application.include_router(module.router, prefix=config.API_PREFIX,
                                   tags=[module.__name__.split(".")[-1]])
    application.mount("/", StaticFiles(directory=config.FRONTEND, html=True), name="frontend")
    return application


app = create_app()

if __name__ == "__main__":
    import uvicorn
    settings = app.state.settings
    uvicorn.run(app, host=settings.APP_HOST, port=settings.APP_PORT)
