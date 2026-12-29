from typing import Literal
from pydantic import BaseModel, JsonValue
from .common import DocumentResponse


class EligibilityResult(BaseModel):
    requirement_id: str
    status: Literal["satisfied", "not_satisfied", "needs_verification"]
    user_value: JsonValue
    expected_value: JsonValue
    explanation: str
    evidence_ids: list[str]


class Evaluation(DocumentResponse):
    overall_status: Literal["meets_extracted_requirements",
                            "eligibility_gap_detected", "needs_verification"]
    total_requirements: int
    satisfied: int
    not_satisfied: int
    needs_verification: int
    results: list[EligibilityResult]
