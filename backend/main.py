from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import config
from .routes import health, analysis, eligibility, document
from .schemas.common import ErrorDetail, ErrorResponse

app = FastAPI(title=config.APP_NAME, version="0.1.0")


@app.exception_handler(Exception)
@app.exception_handler(RequestValidationError)
@app.exception_handler(HTTPException)
async def handle_error(request, exc):
    status = 422 if isinstance(exc, RequestValidationError) else getattr(exc, "status_code", 500)
    code, message = {
        404: ("NOT_FOUND", "Resource not found."),
        405: ("METHOD_NOT_ALLOWED", "Unsupported method."),
        422: ("VALIDATION_ERROR", "Invalid request."),
        501: ("NOT_IMPLEMENTED", getattr(exc, "detail", "Unavailable.")),
        500: ("INTERNAL_ERROR", "Internal server error."),
    }.get(status, ("REQUEST_ERROR", "Request failed."))
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(body.model_dump(), status_code=status)


for module in (health, document, analysis, eligibility):
    app.include_router(module.router, prefix="/api/v1", tags=[module.__name__.split(".")[-1]])

app.mount("/", StaticFiles(directory=config.FRONTEND, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=config.APP_HOST, port=config.APP_PORT)
