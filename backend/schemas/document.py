from pydantic import BaseModel
from typing import Literal
from .common import DocumentResponse
from .analysis import Analysis


class UploadResponse(DocumentResponse):
    filename: str
    quality: str = "readable"
    ocr_pages: list[int] = []
    incomplete_pages: list[int] = []
    demo: bool = False
    file_type: Literal["pdf", "docx"]
    page_count: int | None
    character_count: int
    status: Literal["extracted"]




class Source(BaseModel):
    method: str = "text"
    incomplete: bool = False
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


class ReviewSnapshot(BaseModel):
    file: UploadResponse
    analysis: Analysis | None
    remaining_seconds: int
    analyzing: bool
