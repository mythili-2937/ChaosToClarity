from typing import Literal
from pydantic import BaseModel, JsonValue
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
