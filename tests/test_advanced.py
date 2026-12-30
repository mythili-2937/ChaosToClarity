import shutil
import pymupdf
import pytest
from .test_extraction import client, post
from backend.services import document_extractor


def scan(mixed=False):
    with pymupdf.open() as original, pymupdf.open() as doc:
        page = original.new_page(width=500, height=240)
        page.insert_text((32, 90), "Scholarship deadline 2030", fontsize=28)
        if mixed:
            doc.new_page().insert_text((32, 80), "Native paragraph")
        image = page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes()
        target = doc.new_page(width=500, height=240)
        target.insert_image(target.rect, stream=image)
        return doc.tobytes(deflate=True)


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract not installed")
@pytest.mark.parametrize("mixed", [False, True])
def test_real_ocr(client, mixed):
    info = post(client, "scan.pdf", scan(mixed)).json()
    assert info["ocr_pages"] == [2 if mixed else 1]
    record = client.app.state.documents.records[info["document_id"]]
    assert "scholarship deadline 2030" in record.sources[-1].text.lower()
    assert record.sources[-1].method == "ocr"


def test_no_ocr(client, monkeypatch):
    def absent(*args):
        raise FileNotFoundError
    monkeypatch.setattr(document_extractor, "recognize", absent)
    info = post(client, "mixed.pdf", scan(True)).json()
    assert info["incomplete_pages"] == [2] and info["quality"] == "partial"
    assert post(client, "scan.pdf", scan()).json()["error"]["code"] == "OCR_UNAVAILABLE"


def test_risks(client):
    from .test_evidence import notice
    from .test_analysis import draft
    from backend.services.requirement_extractor import build, Draft
    from backend.services.eligibility_engine import evaluate
    record = notice(client, ["Minimum score 7", "Maximum score 5", "Deadline 2020-01-01",
                             "Either degree or diploma accepted.", "Awards normally subject to approval."])
    data = draft()
    data["requirements"].append(dict(data["requirements"][0], source_number=2,
        quote="Maximum score 5", description="Maximum score 5", operator="lte", values=["5"]))
    a = build(record, Draft(**data))
    assert {"Conflicting rules", "Expired deadline", "Ambiguous wording",
            "Possible alternative"} <= {r.category for r in a.risks}
    assert evaluate(a, {"score": 6}).needs_verification == 2
    assert all(r.evidence_ids for r in a.risks)


def test_report(client):
    from .test_evidence import notice
    from .test_analysis import draft
    from backend.services.requirement_extractor import build, Draft
    from fastapi.testclient import TestClient
    r = notice(client, ["Minimum score 7", "Submit a transcript.", "Deadline 2030-05-09"])
    r.analysis = build(r, Draft(**draft()))
    url = "/api/v1/reports/decision"
    body = dict(document_id=r.info.document_id, profile={"score": 5, "unused": "PRIVATESECRET"})
    assert TestClient(client.app).post(url, json=body).status_code == 403
    res = client.post(url, json=body)
    assert "no-store" in res.headers["cache-control"]
    with pymupdf.open(stream=res.content, filetype="pdf") as pdf:
        text = " ".join(page.get_text() for page in pdf)
        assert all(t in text for t in ("ChaosToClarity", "Eligibility gap", "Your answer: 5",
                                       "Paragraph 1", "2030-05-09", "transcript"))
        assert "PRIVATESECRET" not in text
        assert all(round(p.rect.width) == 595 for p in pdf)


@pytest.mark.parametrize("name", ["scholarship", "welfare", "internship"])
def test_demo(client, name, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.services import ai_analyzer
    monkeypatch.setattr(ai_analyzer, "generate", lambda *_: pytest.fail("Unexpected inference"))
    snapshot = client.post("/api/v1/documents/demo/" + name).json()
    a = snapshot["analysis"]
    assert a["demo"] and a["profile_questions"] and a["risks"]
    assert a["required_documents"] and a["deadlines"] and a["hidden_conditions"]
    assert all(e["verified"] for e in a["evidence"])
    key = a["document_id"]
    base = "/api/v1/documents/" + key
    assert client.get(base + "/preview").content.startswith(b"%PDF")
    assert TestClient(client.app).get(base).status_code == 403
    body = {"document_id":key, "profile":{}}
    for route in ("eligibility/evaluate", "action-plan/generate", "reports/decision"):
        assert client.post("/api/v1/" + route, json=body).status_code == 200
    assert client.get(base).json()["analysis"] == a


def test_rate_limit(tmp_path):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    from backend.config import Settings
    with TestClient(create_app(Settings(APP_ENV="test", UPLOAD_DIR=tmp_path, REQUESTS_PER_MINUTE=1))) as c:
        assert c.get("/api/v1/config").status_code == 200
        assert c.get("/api/v1/config").status_code == 429
        assert c.get("/api/v1/health").status_code == 200


@pytest.mark.parametrize("status,code,calls", [
    (403, "AI_KEY", 1), (404, "AI_MODEL", 1), (429, "AI_QUOTA", 1),
    (503, "AI_TEMPORARY", 3), (504, "AI_TIMEOUT", 3), (400, "AI_REQUEST", 1)])
def test_provider(monkeypatch, status, code, calls):
    from backend.services import ai_analyzer as ai
    from backend.config import Settings
    delays = []
    monkeypatch.setattr(ai.time, "sleep", delays.append)

    def fail(*args):
        raise ai.APIError(status, {"error":{"message":"private diagnostic"}})
    monkeypatch.setattr(ai, "once", fail)
    with pytest.raises(ai.ProviderFailure) as failure:
        ai.generate(Settings(), "test")
    assert failure.value.code == code
    assert delays == [.5, 1][:calls-1]


def test_duplicate(client, monkeypatch):
    from backend.services import ai_analyzer
    from .test_analysis import URL, CONSENT, draft
    key = post(client,"a.pdf",scan(True)).json()["document_id"]
    body = {"document_id":key}
    def duplicate(*args):
        assert client.post(URL, json=body, headers=CONSENT).status_code == 409
        return ai_analyzer.Draft(**draft())
    monkeypatch.setattr(ai_analyzer, "generate", duplicate)
    assert client.post(URL, json=body, headers=CONSENT).status_code == 200


def test_concurrency(tmp_path):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    from backend.config import Settings
    from backend.services.protection import Admission
    from threading import Event, Thread
    app = create_app(Settings(APP_ENV="test", UPLOAD_DIR=tmp_path, MAX_CONCURRENT_REQUESTS=1))
    entered, release = Event(), Event()
    with TestClient(app) as c:
        middleware = app.middleware_stack
        while not isinstance(middleware, Admission):
            middleware = middleware.app
        original = middleware.app

        async def pause(scope, receive, send):
            if scope["type"] == "http":
                import asyncio
                entered.set()
                await asyncio.to_thread(release.wait, 4)
            await original(scope, receive, send)
        middleware.app = pause
        t = Thread(target=c.get, args=("/api/v1/config",))
        t.start()
        try:
            assert entered.wait(3)
            assert c.get("/api/v1/config").status_code == 429
        finally:
            release.set()
            t.join()
        assert c.get("/api/v1/config").status_code == 200


def test_demo_simulation_and_pdf(client):
    a = client.post("/api/v1/documents/demo/scholarship").json()["analysis"]
    url = "/api/v1/eligibility/evaluate"
    payload = {"document_id": a["document_id"], "profile": {"cgpa":6, "income": 150000}}
    baseline = client.post(url, json=payload).json()
    assert baseline["overall_status"] == "eligibility_gap_detected"
    changed = dict(payload, profile={"cgpa": 9, "income": 150000})
    assert client.post(url, json=changed).json()["overall_status"] == "meets_extracted_requirements"
    assert client.post(url, json=payload).json() == baseline
    res = client.post("/api/v1/reports/decision", json=payload)
    with pymupdf.open(stream=res.content, filetype="pdf") as pdf:
        assert len(pdf) >= 2
        assert "DEMO" in pdf[0].get_text()
        assert all("ChaosToClarity" in page.get_text() for page in pdf)


def test_invalid_provider_response(monkeypatch):
    from backend.services import ai_analyzer as ai
    from backend.config import Settings
    with pytest.raises(ai.ProviderFailure) as failure:
        with monkeypatch.context() as m:
            m.setattr(ai, "once", lambda *_: ai.Draft.model_validate_json("{}"))
            ai.generate(Settings(), "sample")
    assert failure.value.code == "AI_RESPONSE"


def test_partial_quality(client, monkeypatch):
    monkeypatch.setattr(document_extractor, "recognize", lambda *_: ("unclear wording", True))
    result = post(client, "scan.pdf", scan()).json()
    assert result["quality"] == "partial" and result["incomplete_pages"] == [1]
    assert "Low-confidence" in result["warnings"][0]


def test_retry_success(monkeypatch):
    from backend.services import ai_analyzer as ai
    from backend.config import Settings
    from .test_analysis import draft
    attempts = []
    def transient(*args):
        attempts.append(True)
        if len(attempts) == 1:
            raise TimeoutError()
        return ai.Draft(**draft())
    monkeypatch.setattr(ai, "once", transient)
    monkeypatch.setattr(ai.time, "sleep", lambda _: None)
    assert ai.generate(Settings(), "test").title == "Test"
    assert len(attempts) == 2


def test_unconfirmed_report(client):
    info = client.post("/api/v1/documents/demo/welfare").json()["file"]
    res = client.post("/api/v1/reports/decision",
                      json={"document_id":info["document_id"],"profile":{"income":"x"*513}})
    assert res.status_code == 422 and "xxx" not in res.text
