from typing import Literal
from pydantic import BaseModel, JsonValue, field_validator
from .common import DocumentRef


class ProfileQuestion(BaseModel):
    id: str
    field: str
    label: str
    input_type: Literal["text", "number", "select", "boolean", "date"]
    required: bool
    options: list[JsonValue] = []
    validation: dict[str, JsonValue] = {}


class ProfileRequest(DocumentRef):
    profile: dict[str, JsonValue]


class ReportRequest(ProfileRequest):
    completed: list[str] = []

    @field_validator("profile")
    @classmethod
    def bound_report_values(cls, values):
        if len(values) > 100 or any(len(str(v)) > 512 for v in values.values()):
            raise ValueError("Report answers must be short.")
        return values
