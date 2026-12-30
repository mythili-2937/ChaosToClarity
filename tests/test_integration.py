from fastapi.testclient import TestClient
from backend.config import Settings
from backend.main import create_app
from backend.services import ai_analyzer
from .test_extraction import client, post, pdf
from .test_analysis import CONSENT, URL, draft


def test_public_configuration(tmp_path):
    settings = Settings(APP_ENV="test", UPLOAD_DIR=tmp_path, MAX_UPLOAD_SIZE_MB=4, DOCUMENT_TTL_MINUTES=12,
                        GEMINI_API_KEY="private-test-value", GEMINI_MODEL="model")
    with TestClient(create_app(settings)) as c:
        r = c.get("/api/v1/config")
        assert r.json() == dict(max_upload_size_mb=4, document_ttl_minutes=12,
                                analysis_configured=True, analysis_character_limit=200000)
        assert r.headers["cache-control"] == "no-store"


def test_snapshot_expiry(client):
    assert client.get("/api/v1/config").json()["analysis_configured"] is False
    info = post(client, "file.pdf", pdf()).json()
    key = info["document_id"]
    url = "/api/v1/documents/" + key
    snapshot = client.get(url)
    assert snapshot.json()["file"] == info
    assert snapshot.json()["analysis"] is None
    assert "no-store" in snapshot.headers["cache-control"]
    assert TestClient(client.app).get(url).status_code == 403
    client.app.state.documents.records[key].expires = 0
    assert client.get(url).status_code == 404


def test_snapshot_read_only(client, monkeypatch):
    calls = []
    def provider(*args):
        calls.append(True)
        return ai_analyzer.Draft(**draft())
    monkeypatch.setattr(ai_analyzer, "generate", provider)
    key = post(client, "file.pdf", pdf()).json()["document_id"]
    url = "/api/v1/documents/" + key
    before = client.app.state.documents.records[key].expires
    assert client.get(url).json()["analysis"] is None and not calls
    result = client.post(URL, headers=CONSENT, json={"document_id": key})
    assert result.status_code == 200
    assert client.get(url).json()["analysis"] == result.json()
    assert client.app.state.documents.records[key].expires == before
    assert len(calls) == 1
    assert client.delete(url).status_code == 200
    assert client.get(url).status_code == 404
