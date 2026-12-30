from .mail_helpers import verified
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.config import Settings


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with TestClient(create_app(Settings(UPLOAD_DIR=tmp_path_factory.mktemp("api")))) as c:
        assert c.post("/api/v1/account/register", json=verified(c, {"username":"tester","password":"synthetic12345"})).is_success
        yield c


def test_openapi(client):
    spec = client.get("/openapi.json").json()
    assert len(spec["paths"]) == 32
    assert "/api/v1/admin/security" in spec["paths"]
    for suffix in ("audit","trust","devices/{ref}"):
        assert "/api/v1/account/security/"+suffix in spec["paths"]
    assert {"/api/v1/" + path for path in ("config", "health", "documents/upload",
        "documents/{document_id}", "documents/{document_id}/preview", "documents/analyze",
        "eligibility/evaluate", "action-plan/generate")} <= set(spec["paths"])
    assert "/api/v1/documents/demo/{name}" in spec["paths"]
    assert "/api/v1/reports/decision" in spec["paths"]
    for path, methods in spec["paths"].items():
        assert path.startswith("/api/v1/")
        for operation in methods.values():
            responses = operation["responses"]
            assert ("200" in responses or "202" in responses) and "501" not in responses
            for status, response in responses.items():
                if int(status) >= 400:
                    schema = response["content"]["application/json"]["schema"]
                    assert schema["$ref"].endswith("/ErrorResponse")
    assert "Deadline" in spec["components"]["schemas"]
    assert "ActionPlan" in spec["components"]["schemas"]


@pytest.mark.parametrize("path", ["documents/upload", "documents/analyze",
                                  "eligibility/evaluate", "action-plan/generate"])
def test_invalid_request(path, client):
    response = client.post("/api/v1/" + path, json={"private": "sensitive"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "sensitive" not in response.text


@pytest.mark.parametrize("path", ["documents/analyze", "eligibility/evaluate", "action-plan/generate"])
def test_unknown_document(path, client):
    res = client.post("/api/v1/" + path, json={"document_id": "missing", "profile": {}})
    assert res.status_code == 404
    assert res.json()["error"]["details"] is None
