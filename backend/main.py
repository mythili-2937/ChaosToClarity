from fastapi import Depends, Request
from fastapi.concurrency import run_in_threadpool
from .routes import account, admin, security
from .services.accounts import Database
from .services import alerts
from .services.gateway import Gateway
from .services.protection import Admission, ProviderFailure, provider_error
import asyncio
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
        try:
            await run_in_threadpool(store.purge) if isinstance(store, Database) else store.purge()
        except Exception:
            logger.error("Storage cleanup failed. Retrying next interval.")


class LimitUpload:
    """Bound multipart requests before the framework spools large files."""
    def __init__(self, app, limit):
        self.app = app
        self.limit = limit + 65536  # multipart envelope

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        if scope["path"].rstrip("/") == "/api/v1/documents/upload":
            request = Request(scope)
            try:
                await run_in_threadpool(account.require_user, request)
            except HTTPException as exc:
                response = await handle_error(request, exc)
                return await response(scope, receive, send)
        remaining = self.limit if scope["path"].rstrip("/") == "/api/v1/documents/upload" else 131072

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
    if isinstance(application.state.documents, Database):
        await run_in_threadpool(application.state.documents.init)
    logger.info("Starting %s (%s)", application.title, settings.APP_ENV)
    tasks = [asyncio.create_task(sweep(application.state.documents))]
    if isinstance(application.state.documents, Database):
        tasks.append(asyncio.create_task(alerts.worker(application.state.documents)))
        from .live_check import run
        tasks.append(asyncio.create_task(run_in_threadpool(run,application.state.documents)))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        if isinstance(application.state.documents, DocumentStore):
            application.state.documents.records.clear()
        logger.info("Stopping %s", application.title)


async def handle_error(request, exc):
    status = exc.status_code if isinstance(exc, HTTPException) else 500
    if isinstance(exc, RequestValidationError):
        status = 422
    code, message = {
        400: ("BAD_REQUEST", "Invalid or unreadable document. Use an unlocked PDF or DOCX with selectable text."),
        401: ("SIGN_IN", "Sign in to continue."),
        403: ("ACCESS_DENIED", "Access denied."),
        404: ("NOT_FOUND", "Resource not found."),
        409: ("CONFLICT", "Complete document analysis before continuing."),
        405: ("METHOD_NOT_ALLOWED", "Unsupported method."),
        413: ("FILE_TOO_LARGE", "File too large."),
        415: ("INVALID_FILE_TYPE", "Only PDF and DOCX are supported."),
        422: ("VALIDATION_ERROR", "Check the request fields and try again."),
        429: ("BUSY", "Document processing is busy. Retry shortly."),
        501: ("NOT_IMPLEMENTED", getattr(exc, "detail", "Unavailable.")),
        500: ("INTERNAL_ERROR", "Internal server error."),
        503: ("SERVICE_UNAVAILABLE", "Service unavailable. For analysis, check the Gemini key, model and quota."),
    }.get(status, ("REQUEST_ERROR", "Request failed."))
    if isinstance(exc,HTTPException) and isinstance(exc.detail,str):
        code,message={
            "login_locked": ("LOGIN_LOCKED","Sign-in paused after repeated failures. Wait or use Forgot password."),
            "second_factor": ("SECOND_FACTOR","Enter your authenticator or recovery code."),
            "bad_code": ("INVALID_CODE","Invalid or already used code. Try a fresh code."),
            "admin_mfa": ("ADMIN_MFA","Enable two-factor authentication before using administration."),
            "security": ("SECURITY_STATE","Setup expired or security settings changed. Start again."),
            "mfa_key": ("MFA_UNAVAILABLE","Authenticator service unavailable. Contact the operator."),
        }.get(exc.detail,(code,message))
    if status == 400 and getattr(exc, "detail", "") == "invalid_link":
        code, message = "INVALID_LINK", "Link expired, invalid or already used. Request a new link."
    if status == 429 and getattr(exc, "detail", "") == "quota":
        code, message = "QUOTA", "Usage limit reached. Check your account for limits and retry later."
    if status == 409 and getattr(exc, "detail", "") == "unavailable":
        code, message = "UNAVAILABLE", "Choose another username."
    if status == 400 and getattr(exc, "detail", "") == "ocr_missing":
        code, message = "OCR_UNAVAILABLE", "No readable text. Install Tesseract or upload a searchable PDF."
    elif status == 400 and getattr(exc, "detail", "") == "parser_limit":
        code, message = "PARSER_LIMIT", "Processing failed or exceeded limits. Try a smaller document."
    elif status == 400 and getattr(exc, "detail", "") == "unreadable":
        code, message = "NO_TEXT", "No readable text. Try a clearer scan or a text-based file."
    if request.url.path.endswith("/documents/analyze"):
        if status == 413:
            message = "Too much text for analysis. Try a shorter document."
        elif status == 409:
            message = "Analysis is still running. Please retry shortly."
    if status == 503 and request.url.path.endswith("/documents/upload"):
        message = "Document storage is full. Delete a previous upload or retry later."
    if status==503 and getattr(exc,"detail","")=="mail_pending":
        code,message="MAIL_PENDING","Email service is awaiting configuration. Please try again later."
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    headers = exc.headers if isinstance(exc, HTTPException) else None
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


def create_app(settings: config.Settings | None = None) -> FastAPI:
    settings = settings or config.load_settings()
    production = settings.APP_ENV == "production"
    application = FastAPI(title=settings.APP_NAME, version=config.VERSION, lifespan=lifespan,
                          openapi_url=None if production else "/openapi.json")
    application.state.settings = settings
    application.state.documents = DocumentStore(settings.DOCUMENT_TTL_MINUTES) if settings.APP_ENV == "test" else Database(settings)
    application.add_middleware(LimitUpload, limit=settings.MAX_UPLOAD_SIZE_MB * 1024**2)
    application.add_middleware(Admission, settings=settings)
    if production:
        application.add_middleware(Gateway, settings=settings)
    application.add_exception_handler(ProviderFailure, provider_error)
    for error in (Exception, RequestValidationError, HTTPException):
        application.add_exception_handler(error, handle_error)
    if settings.APP_ENV != "test":
        application.include_router(security.router, prefix=config.API_PREFIX, tags=["security"])
        application.include_router(admin.router, prefix=config.API_PREFIX, tags=["admin"])
        application.include_router(account.router, prefix=config.API_PREFIX, tags=["accounts"])
    for module in (health, document, analysis, eligibility):
        application.include_router(module.router, prefix=config.API_PREFIX,
                                   dependencies=[] if module is health else [Depends(account.require_user)],
                                   tags=[module.__name__.split(".")[-1]])
    application.mount("/", StaticFiles(directory=config.FRONTEND, html=True), name="frontend")
    return application


app = create_app()

if __name__ == "__main__":
    import uvicorn
    settings = app.state.settings
    uvicorn.run(app, host=settings.APP_HOST, port=settings.APP_PORT, access_log=False)
