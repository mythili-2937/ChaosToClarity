from time import monotonic
from math import ceil
from . import errors, PREVIEW
from fastapi import APIRouter, HTTPException, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool

from ..schemas.document import UploadResponse, Deletion, SourcePreview, ReviewSnapshot
from ..services.document_extractor import extract

router = APIRouter(prefix="/documents")
COOKIE = "ctc_session"


@router.post("/upload", responses=errors(400, 413, 415, 422, 503),
             description="Upload a PDF or DOCX. Keep the returned session cookie for subsequent requests.")
async def upload(request: Request, response: Response, file: UploadFile) -> UploadResponse:
    limit = request.app.state.settings.MAX_UPLOAD_SIZE_MB * 1024**2
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413)
    name = file.filename or ""
    result = await run_in_threadpool(extract, name, data)
    info, owner = request.app.state.documents.save(request.cookies.get(COOKIE), name, data, *result)
    response.set_cookie(COOKIE, owner, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", path="/api/v1")
    response.headers["Cache-Control"] = "no-store"
    return info


@router.get("/{document_id}/preview", response_model=SourcePreview, responses=PREVIEW,
            description="Original file by default. Pass source for one numbered page or paragraph as JSON.")
async def preview(document_id: str, request: Request, response: Response,
                  source: int | None = Query(None, ge=1)):
    item = request.app.state.documents.get(document_id, request.cookies.get(COOKIE))
    pdf = item.info.file_type == "pdf"
    if source is not None:
        if source > len(item.sources):
            raise HTTPException(404)
        response.headers["Cache-Control"] = "private, no-store"
        return SourcePreview(number=source, total=len(item.sources),
                             kind="page" if pdf else "paragraph",
                             text=item.sources[source - 1].original_text)
    mime = "application/pdf" if pdf else (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    return Response(item.data, media_type=mime, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": 'inline; filename="original.pdf"' if pdf else
                               'attachment; filename="original.docx"',
    })


@router.delete("/{document_id}", response_model=Deletion, responses=errors(403, 404, 422))
async def delete(document_id: str, request: Request):
    request.app.state.documents.delete(document_id, request.cookies.get(COOKIE))
    return {"document_id": document_id, "status": "deleted"}


@router.get("/{document_id}", responses=errors(403, 404, 422),
            summary="Restore an owned document and any cached analysis without calling Gemini")
async def restore(document_id: str, request: Request, response: Response) -> ReviewSnapshot:
    item = request.app.state.documents.get(document_id, request.cookies.get(COOKIE))
    response.headers["Cache-Control"] = "private, no-store"
    return ReviewSnapshot(file=item.info, analysis=item.analysis, analyzing=item.analyzing,
                          remaining_seconds=max(0, ceil(item.expires - monotonic())))
