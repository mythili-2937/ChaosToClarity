from fastapi import UploadFile, Response
from . import pending_router
from ..schemas.document import UploadResponse

router = pending_router()


@router.post("/documents/upload", summary="Document upload and extraction")
def upload(file: UploadFile) -> UploadResponse:
    ...


@router.get("/documents/{document_id}/preview", summary="Original document preview",
            response_class=Response)
def preview(document_id: str) -> Response:
    ...


@router.delete("/documents/{document_id}", summary="Document deletion", response_class=Response)
def delete(document_id: str) -> Response:
    ...
