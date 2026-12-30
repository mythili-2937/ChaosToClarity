from . import errors
from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool

from ..services.action_generator import generate
from .document import COOKIE
from ..schemas.analysis import Analysis, ActionPlan
from ..schemas.common import DocumentRef
from ..schemas.profile import ProfileRequest
from ..services import ai_analyzer

router = APIRouter()


@router.post("/documents/analyze", responses=errors(403, 404, 409, 413, 422, 503),
             description="Set X-Gemini-Consent to yes to send extracted text to Google Gemini.")
async def analyze(body: DocumentRef, request: Request, response: Response,
                  x_gemini_consent: str = Header(default="")) -> Analysis:
    store = request.app.state.documents
    cookie = request.state.owner
    record = await run_in_threadpool(store.get, body.document_id, cookie)
    if x_gemini_consent != "yes":
        raise HTTPException(403)
    response.headers["Cache-Control"] = "no-store"
    if record.analysis:
        return record.analysis
    if record.analyzing:
        raise HTTPException(409)
    if hasattr(store, "reserve"):
        lease = await run_in_threadpool(store.reserve, body.document_id, cookie)
        result = None
        try:
            result = await run_in_threadpool(ai_analyzer.analyze, request.app.state.settings, record)
        finally:
            await run_in_threadpool(store.finish, body.document_id, cookie, lease, result)
        return result
    record.analyzing = True
    try:
        result = await run_in_threadpool(ai_analyzer.analyze, request.app.state.settings, record)
        await run_in_threadpool(store.get, body.document_id, cookie)
        record.analysis = result
        return result
    finally:
        record.analyzing = False


@router.post("/action-plan/generate", responses=errors(403, 404, 409, 413, 422),
             description="Recompute eligibility using the current profile and cached analysis.",
             summary="Generate a personalised action plan")
async def action_plan(body: ProfileRequest, request: Request, response: Response) -> ActionPlan:
    record = await run_in_threadpool(request.app.state.documents.get, body.document_id, request.state.owner)
    if record.analysis is None:
        raise HTTPException(409)
    response.headers["Cache-Control"] = "no-store"
    return generate(record.analysis, body.profile)
