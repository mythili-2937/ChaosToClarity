from typing import Literal
from .common import DocumentResponse


class UploadResponse(DocumentResponse):
    filename: str
    file_type: Literal["pdf", "docx"]
    page_count: int | None
    character_count: int
    status: Literal["extracted"]
