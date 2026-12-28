from typing import Literal, NoReturn
from fastapi import HTTPException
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


def unavailable(feature: str) -> NoReturn:
    raise HTTPException(501, f"{feature} is unavailable in B4.")
