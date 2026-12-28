from typing import Literal
from pydantic import BaseModel, JsonValue


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str = "0.1.0"


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: JsonValue = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class DocumentRef(BaseModel):
    document_id: str


class DocumentResponse(DocumentRef):
    warnings: list[str] = []




class PublicSettings(BaseModel):
    max_upload_size_mb: int
    document_ttl_minutes: int
    analysis_configured: bool
    analysis_character_limit: int
