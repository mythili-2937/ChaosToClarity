"""Deterministic comparisons only. Unknown or inconsistent inputs stay unresolved."""
from datetime import date
import math
import operator

from ..schemas.eligibility import EligibilityResult, Evaluation

OPS = {"gte": operator.ge, "lte": operator.le, "gt": operator.gt, "lt": operator.lt,
       "eq": operator.eq, "neq": operator.ne}


def normalize(value, kind):
    if kind == "number" and type(value) in (int, float) and math.isfinite(value):
        return value
    if kind == "boolean" and type(value) is bool:
        return value
    if isinstance(value, str) and value.strip():
        if kind == "date":
            return date.fromisoformat(value)
        if kind in ("text", "select"):
            return value.strip().casefold()
    raise ValueError


def check(rule, raw, question, verified):
    if not rule.evidence_ids or not verified.issuperset(rule.evidence_ids):
        return None, "Source quotation could not be confirmed."
    if rule.operator == "manual_review" or not question:
        return None, "Check the original wording and exceptions."
    if raw is None or raw == "":
        return None, "Missing profile value."
    if isinstance(raw, dict):
        if raw.get("unit") != rule.unit:
            return None, "Units do not match."
        raw = raw.get("value")
    kind = question.input_type
    op = rule.operator
    try:
        actual = normalize(raw, kind)
        if op == "exists":
            passed = True
        elif op in ("in", "not_in") and isinstance(rule.expected_value, list) and rule.expected_value:
            choices = [normalize(v, kind) for v in rule.expected_value]
            passed = (actual in choices) == (op == "in")
        elif op in OPS and (op in ("eq", "neq") or kind in ("number", "date")):
            passed = OPS[op](actual, normalize(rule.expected_value, kind))
        else:
            return None, "Unsupported comparison."
    except (ValueError, TypeError, OverflowError):
        return None, "Check the value and expected data type."
    return passed, "Requirement met." if passed else "Requirement not met."


def evaluate(analysis, profile):
    verified = {e.id for e in analysis.evidence if e.verified and e.document_id == analysis.document_id}
    questions = {q.field: q for q in analysis.profile_questions}
    results, mandatory = [], []
    for rule in analysis.requirements:
        raw = profile.get(rule.field)
        passed, explanation = check(rule, raw, questions.get(rule.field), verified)
        if rule.mandatory:
            mandatory.append(passed)
        results.append(EligibilityResult(
            requirement_id=rule.id, user_value=raw, expected_value=rule.expected_value,
            explanation=explanation, evidence_ids=rule.evidence_ids,
            status={True: "satisfied", False: "not_satisfied", None: "needs_verification"}[passed]))
    overall = "needs_verification"
    if False in mandatory:
        overall = "eligibility_gap_detected"
    elif mandatory and all(mandatory) and not analysis.incomplete:
        overall = "meets_extracted_requirements"
    statuses = [r.status for r in results]
    return Evaluation(document_id=analysis.document_id, overall_status=overall,
                      total_requirements=len(results), satisfied=statuses.count("satisfied"),
                      not_satisfied=statuses.count("not_satisfied"),
                      needs_verification=statuses.count("needs_verification"), results=results,
                      warnings=[*analysis.warnings, "Check the original notice. This is not an official decision."])
