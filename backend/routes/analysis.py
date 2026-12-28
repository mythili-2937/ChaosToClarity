from . import pending_router
from ..schemas.analysis import Analysis, ActionPlan
from ..schemas.common import DocumentRef
from ..schemas.profile import ProfileRequest

router = pending_router()


@router.post("/documents/analyze", summary="AI document analysis")
def analyze(body: DocumentRef) -> Analysis:
    ...


@router.post("/action-plan/generate", summary="Personalised action planning")
def generate(body: ProfileRequest) -> ActionPlan:
    ...
