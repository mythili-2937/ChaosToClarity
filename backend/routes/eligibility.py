from fastapi import APIRouter, HTTPException, Request, Response
from .document import COOKIE
from ..schemas.eligibility import Evaluation
from ..schemas.profile import ProfileRequest
from ..services.eligibility_engine import evaluate

router = APIRouter()


@router.post("/eligibility/evaluate")
async def evaluate_profile(body: ProfileRequest, request: Request, response: Response) -> Evaluation:
    record = request.app.state.documents.get(body.document_id, request.cookies.get(COOKIE))
    if record.analysis is None:
        raise HTTPException(409)
    response.headers["Cache-Control"] = "no-store"
    return evaluate(record.analysis, body.profile)
