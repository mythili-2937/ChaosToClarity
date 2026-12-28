import pytest
from fastapi.testclient import TestClient
from backend.services.requirement_extractor import Draft, build
from backend.services.eligibility_engine import evaluate
from .test_analysis import draft
from .test_extraction import client, pdf, post


@pytest.fixture
def analysis(client):
    key = post(client, "a.pdf", pdf()).json()["document_id"]
    record = client.app.state.documents.records[key]
    data = draft()
    data["requirements"][0]["quote"] = "Scholarship"
    return build(record, Draft(**data))


@pytest.mark.parametrize("op,expected,value,status", [
    ("gte", 7, 7, "satisfied"), ("lte", 7, 8, "not_satisfied"),
    ("lt", 7, 7, "not_satisfied"), ("gt", 7, 8, "satisfied"),
    ("eq", 7, 7, "satisfied"), ("neq", 7, 7, "not_satisfied"),
    ("in", [7, 8], 8, "satisfied"), ("not_in", [7], 7, "not_satisfied"),
    ("exists", None, 0, "satisfied"), ("manual_review", None, 5, "needs_verification"),
    ("gte", 7, True, "needs_verification"), ("gte", 7, "8", "needs_verification"),
    ("gte", 7, {"unit": "percent", "value": 80}, "needs_verification"),
])
def test_rules(analysis, op, expected, value, status):
    rule = analysis.requirements[0]
    rule.operator, rule.expected_value = op, expected
    assert evaluate(analysis, {"score": value}).results[0].status == status


def test_priority(analysis):
    rule = analysis.requirements[0]
    analysis.requirements.append(rule.model_copy(update={"id": "other", "field": "missing"}))
    assert evaluate(analysis, {"score": 6}).overall_status == "eligibility_gap_detected"
    assert evaluate(analysis, {"score": 8}).overall_status == "needs_verification"
    analysis.requirements[1].mandatory = False
    assert evaluate(analysis, {"score": 8}).overall_status == "meets_extracted_requirements"
    analysis.evidence[0].verified = False
    assert evaluate(analysis, {"score": 6}).overall_status == "needs_verification"
    rule.mandatory = False
    analysis.evidence[0].verified = True
    assert evaluate(analysis, {"score": 6}).overall_status == "needs_verification"
    analysis.requirements.clear()
    assert evaluate(analysis, {}).overall_status == "needs_verification"


def test_endpoint(client, analysis):
    url = "/api/v1/eligibility/evaluate"
    payload = dict(document_id=analysis.document_id, profile={"score": 7})
    assert client.post(url, json=payload).status_code == 409
    client.app.state.documents.records[analysis.document_id].analysis = analysis
    assert TestClient(client.app).post(url, json=payload).status_code == 403
    assert client.post(url, json=payload).json()["satisfied"] == 1
    payload["profile"]["score"] = 5
    assert client.post(url, json=payload).json()["not_satisfied"] == 1
