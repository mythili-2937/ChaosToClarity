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


class Finding(BaseModel):
    text: str
    evidence_ids: list[str] = Field(min_length=1)


class Deadline(Finding):
    date_value: date | None = None


class Risk(BaseModel):
    category: str
    severity: Literal["high", "medium", "low"]
    explanation: str
    next_action: str
    evidence_ids: list[str]


class Analysis(DocumentResponse):
    analysis_date: date = Field(default_factory=date.today)
    risks: list[Risk] = []
    incomplete: bool = False
    demo: bool = False
    document_type: str
    title: str
    summary: str
    requirements: list[Requirement]
    hidden_conditions: list[Finding]
    deadlines: list[Deadline]
    required_documents: list[Finding]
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
    required_documents: list[Finding]
    deadlines: list[Deadline]
