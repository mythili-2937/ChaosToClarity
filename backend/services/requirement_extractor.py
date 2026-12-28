"""Keep the provider schema flat. Build IDs and source links on the server."""
import math
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..schemas.analysis import Analysis, Requirement
from ..schemas.evidence import Evidence
from ..schemas.profile import ProfileQuestion


class Rule(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    field: str
    description: str
    operator: Literal["gte", "lte", "gt", "lt", "eq", "neq", "in", "not_in",
                      "exists", "manual_review"]
    values: list[str]
    unit: str
    mandatory: bool
    ambiguous: bool
    input_type: Literal["number", "boolean", "text", "date"]
    question: str
    source_number: int
    quote: str


class Draft(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    title: str
    document_type: str
    summary: str
    requirements: list[Rule]


def convert(value, kind):
    value = value.strip()
    if not value:
        raise ValueError
    if kind == "number":
        number = float(value)
        if not math.isfinite(number):
            raise ValueError
        return number
    if kind == "boolean":
        if value.lower() not in ("true", "false"):
            raise ValueError
        return value.lower() == "true"
    if kind == "date":
        return date.fromisoformat(value).isoformat()
    return value


def build(record, draft):
    result = Analysis(document_id=record.info.document_id, title=draft.title,
                      document_type=draft.document_type, summary=draft.summary,
                      requirements=[], hidden_conditions=[], deadlines=[], required_documents=[],
                      profile_questions=[], evidence=[], warnings=list(record.info.warnings))
    questions = {}
    for n, rule in enumerate(draft.requirements, 1):
        if not re.fullmatch("[a-z][a-z0-9_]{0,63}", rule.field):
            raise ValueError("Invalid field")
        if not 1 <= rule.source_number <= len(record.sources):
            raise ValueError("Unknown source")
        source = record.sources[rule.source_number - 1]
        quote = rule.quote.strip()
        verified = bool(quote and quote in source.original_text)
        evidence = Evidence(id=f"EV_{n:03}", document_id=result.document_id,
                            page_number=source.page_number, paragraph_number=source.paragraph_number,
                            original_text=quote if verified else "", verified=verified)
        result.evidence.append(evidence)
        op = rule.operator
        expected = None
        if not verified:
            result.warnings.append(f"REQ_{n:03} quotation could not be matched.")
        unit = rule.unit.strip() or None
        previous = questions.get(rule.field)
        if previous and (previous.input_type != rule.input_type or
                         previous.validation.get("unit") != unit):
            raise ValueError("Inconsistent field definitions")
        try:
            if rule.ambiguous or op == "manual_review":
                raise ValueError
            if op != "exists":
                values = [convert(v, rule.input_type) for v in rule.values]
                if op in ("in", "not_in") and values:
                    expected = values
                elif len(values) == 1 and op not in ("in", "not_in"):
                    expected = values[0]
                else:
                    raise ValueError
        except (ValueError, OverflowError):
            op = "manual_review"
        result.requirements.append(Requirement(
            id=f"REQ_{n:03}", field=rule.field, description=rule.description,
            operator=op, expected_value=expected, unit=unit, mandatory=rule.mandatory,
            evidence_ids=[evidence.id]))
        if verified and op != "manual_review":
            if previous:
                previous.required |= rule.mandatory
            else:
                questions[rule.field] = ProfileQuestion(
                    id=f"Q_{n:03}", field=rule.field, label=rule.question,
                    input_type=rule.input_type, required=rule.mandatory,
                    validation={"unit": unit} if unit else {})
    result.profile_questions = list(questions.values())
    if not result.requirements:
        result.warnings.append("No requirements extracted. Check the original document.")
    return result
