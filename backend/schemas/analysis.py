from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, JsonValue
from .common import DocumentResponse
from .profile import ProfileQuestion
from .evidence import Evidence


class Requirement(BaseModel):
    id: str
    field: str
    description: str
    operator: Literal["gte", "lte", "gt", "lt", "eq", "neq", "in", "not_in",
                      "exists", "manual_review"]
    expected_value: JsonValue
    unit: str | None = None
    mandatory: bool
    evidence_ids: list[str] = Field(min_length=1)


class Analysis(DocumentResponse):
    document_type: str
    title: str
    summary: str
    requirements: list[Requirement]
    hidden_conditions: list[JsonValue]
    deadlines: list[JsonValue]
    required_documents: list[JsonValue]
    profile_questions: list[ProfileQuestion]
    evidence: list[Evidence]


class ActionItem(BaseModel):
    id: str
    title: str
    description: str
    priority: Literal["high", "medium", "low"]
    deadline: date | None = None
    status: Literal["pending", "completed"] = "pending"
    evidence_ids: list[str]


class ActionPlan(DocumentResponse):
    actions: list[ActionItem]
    required_documents: list[JsonValue]
    deadlines: list[JsonValue]
