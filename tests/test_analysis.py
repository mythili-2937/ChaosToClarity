import json
import httpx
from fastapi.testclient import TestClient
from backend.config import Settings
from backend.main import create_app
from .test_extraction import post, pdf, client

URL = "/api/v1/documents/analyze"
CONSENT = {"X-Gemini-Consent": "yes"}


def draft():
    return dict(title="Test", document_type="notice", summary="Example", requirements=[
        dict(field="score", description="Minimum score 7", operator="gte", values=["7"],
             unit="points", mandatory=True, ambiguous=False, input_type="number",
             question="Your score?", source_number=1, quote="Minimum score 7")])


def test_no_key(client):
    key = post(client, "a.pdf", pdf()).json()["document_id"]
    body = {"document_id": key}
    assert client.post(URL, json=body).status_code == 403
    assert client.post(URL, json=body, headers=CONSENT).status_code == 503


def test_sdk(tmp_path, monkeypatch):
    import pymupdf
    with pymupdf.open() as doc:
        doc.new_page().insert_text((50, 70), "Minimum score 7")
        data = doc.tobytes()
    app = create_app(Settings(APP_ENV="test", UPLOAD_DIR=tmp_path, GEMINI_API_KEY="dummy", GEMINI_MODEL="test"))
    with TestClient(app) as c:
        key = post(c, "a.pdf", data).json()["document_id"]
        body = {"document_id": key}
        assert TestClient(app).post(URL, json=body, headers=CONSENT).status_code == 403
        calls = []
        original = httpx.Client.send

        def stub(self, request, **kw):
            if request.url.host == "testserver":
                return original(self, request, **kw)
            calls.append(json.loads(request.content))
            response = {"candidates": [{"content": {"role": "model", "parts": [
                {"text": json.dumps(draft())}]}, "finishReason": "STOP"}]}
            return httpx.Response(200, json=response, request=request)

        monkeypatch.setattr(httpx.Client, "send", stub)
        for _ in range(2):
            res = c.post(URL, json=body, headers=CONSENT)
            assert res.status_code == 200, res.text
            assert res.json()["evidence"][0]["verified"]
            assert res.json()["profile_questions"][0]["field"] == "score"
        assert len(calls) == 1 and "Minimum score 7" in str(calls[0]["contents"])


def test_bad_quote_and_ambiguity(client):
    from backend.services.requirement_extractor import Draft, build
    from backend.services.eligibility_engine import evaluate
    key = post(client, "a.pdf", pdf()).json()["document_id"]
    record = client.app.state.documents.records[key]
    data = draft()
    analysis = build(record, Draft(**data))
    assert not analysis.evidence[0].verified and not analysis.evidence[0].original_text
    assert evaluate(analysis, {"score": 8}).needs_verification == 1
    data["requirements"][0].update(quote="Scholarship", ambiguous=True)
    assert build(record, Draft(**data)).requirements[0].operator == "manual_review"


def test_failure_redaction(client, monkeypatch):
    def fail(*args):
        raise ValueError("private diagnostic")
    monkeypatch.setattr("backend.services.ai_analyzer.generate", fail)
    key = post(client, "a.pdf", pdf()).json()["document_id"]
    res = client.post(URL, json={"document_id": key}, headers=CONSENT)
    assert res.status_code == 503 and "private diagnostic" not in res.text
