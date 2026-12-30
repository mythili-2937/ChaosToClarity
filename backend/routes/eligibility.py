from fastapi.concurrency import run_in_threadpool
from ..services.report import report
from ..schemas.profile import ReportRequest
from . import errors
from fastapi import APIRouter, HTTPException, Request, Response
from .document import COOKIE
from ..schemas.eligibility import Evaluation
from ..schemas.profile import ProfileRequest
from ..services.eligibility_engine import evaluate

router = APIRouter()


@router.post("/eligibility/evaluate", responses=errors(403, 404, 409, 413, 422),
             description="Compare profile answers with the session's analysed requirements.")
async def evaluate_profile(body: ProfileRequest, request: Request, response: Response) -> Evaluation:
    record = await run_in_threadpool(request.app.state.documents.get, body.document_id, request.state.owner)
    if record.analysis is None:
        raise HTTPException(409)
    response.headers["Cache-Control"] = "no-store"
    return evaluate(record.analysis, body.profile)


@router.post("/reports/decision", response_class=Response, responses={
    200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}},
    **errors(403, 404, 409, 413, 422)})
async def decision_report(body: ReportRequest, request: Request):
    store = request.app.state.documents
    cookie = request.state.owner
    record = await run_in_threadpool(store.get, body.document_id, cookie)
    if not record.analysis:
        raise HTTPException(409)
    pdf = await run_in_threadpool(report, record.analysis, body.profile, set(body.completed))
    await run_in_threadpool(store.get, body.document_id, cookie)
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="ChaosToClarity-decision.pdf"',
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
