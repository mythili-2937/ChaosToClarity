from pydantic import BaseModel
from typing import Literal
from .common import DocumentResponse


class UploadResponse(DocumentResponse):
    filename: str
    file_type: Literal["pdf", "docx"]
    page_count: int | None
    character_count: int
    status: Literal["extracted"]




class Source(BaseModel):
    original_text: str
    text: str
    page_number: int | None
    paragraph_number: int | None


class Deletion(BaseModel):
    document_id: str
    status: Literal["deleted"]


class SourcePreview(BaseModel):
    number: int
    total: int
    text: str
    kind: Literal["page", "paragraph"]
