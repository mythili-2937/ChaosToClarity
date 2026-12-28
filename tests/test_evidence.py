from datetime import date
from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
import pytest

from backend.services.action_generator import generate
from backend.services.condition_detector import parse_date
from backend.services.evidence_validator import cite
from backend.services.requirement_extractor import build, Draft
from .test_analysis import draft, CONSENT, URL
from .test_extraction import client, post

PLAN = "/api/v1/action-plan/generate"


def notice(client, lines):
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)
    key = post(client, "notice.docx", buf.getvalue()).json()["document_id"]
    return client.app.state.documents.records[key]


def test_location(client):
    r = notice(client, ["An unrelated paragraph", "Minimum   score 7"])
    assert not cite(r, 1, "Minimum score 7", 1).verified
    match = cite(r, 2, "Minimum score 7", 1)
    assert match.original_text == "Minimum   score 7" and match.paragraph_number == 2
    assert not cite(r, 2, "Minimum score 8", 1).original_text
    with pytest.raises(ValueError):
        cite(r, 3, "x", 1)


@pytest.mark.parametrize("text,expected", [
    ("Deadline 2030-02-01", date(2030, 2, 1)), ("Due by 7 May 2030", date(2030, 5, 7)),
    ("Deadline June 15, 2030", date(2030, 6, 15)), ("Deadline 03/04/2030", None),
    ("Deadline 2030-02-30", None), ("Deadline 2030-02-01 or 2030-03-01", None),
])
def test_dates(text, expected):
    assert parse_date(text) == expected


def test_exception(client):
    record = notice(client, ["Minimum score 7 unless an exemption applies.",
                             "Passport is not required.", "Optional: submit a photograph."])
    a = build(record, Draft(**draft()))
    assert len(a.hidden_conditions) == 1 and not a.required_documents
    assert a.requirements[0].operator == "manual_review"
    assert all("gap" not in item.title for item in generate(a, {"score": 3}).actions)


def test_priorities(client):
    record = notice(client, ["Minimum score 7", "Deadline 2030-02-01", "Deadline 2030-01-03",
                             "Deadline 2029-12-30", "Required documents:", "Income certificate"])
    a = build(record, Draft(**draft()))
    plan = generate(a, {"score": 8}, date(2030, 1, 1))
    assert [item.priority for item in plan.actions] == ["high", "high", "medium", "medium"]
    assert "late" in plan.actions[0].title
    assert plan.required_documents[0].text == "Income certificate"


def test_full_flow(client, monkeypatch):
    record = notice(client, ["Minimum score 7", "Submit a transcript.", "Deadline 03/04/2030",
                             "Only if enrolled full time."])
    body = {"document_id": record.info.document_id, "profile": {"score": 4}}
    assert client.post(PLAN, json=body).status_code == 409
    monkeypatch.setattr("backend.services.ai_analyzer.generate", lambda *_: Draft(**draft()))
    analysis = client.post(URL, json={"document_id": record.info.document_id}, headers=CONSENT).json()
    assert analysis["deadlines"][0]["date_value"] is None
    assert TestClient(client.app).post(PLAN, json=body).status_code == 403
    res = client.post(PLAN, json=body)
    assert res.headers["cache-control"] == "no-store"
    actions = res.json()["actions"]
    assert len(actions) == 4 and any("gap" in a["title"] for a in actions)
    ids = {e["id"] for e in analysis["evidence"] if e["verified"]}
    assert all(set(a["evidence_ids"]) <= ids for a in actions)
    body["profile"]["score"] = 8
    assert len(client.post(PLAN, json=body).json()["actions"]) == 3
    client.delete("/api/v1/documents/" + record.info.document_id)
    assert client.post(PLAN, json=body).status_code == 404
