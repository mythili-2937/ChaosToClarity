from . import pending_router
from ..schemas.eligibility import Evaluation
from ..schemas.profile import ProfileRequest

router = pending_router()


@router.post("/eligibility/evaluate", summary="Rule-based eligibility evaluation")
def evaluate(body: ProfileRequest) -> Evaluation:
    ...
