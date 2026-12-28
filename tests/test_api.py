import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_openapi():
    spec = client.get("/openapi.json").json()
    assert len(spec["paths"]) == 8
    for path, methods in spec["paths"].items():
        assert path.startswith("/api/v1/")
        for operation in methods.values():
            responses = operation["responses"]
            assert "200" in responses and "501" not in responses
            for status, response in responses.items():
                if int(status) >= 400:
                    schema = response["content"]["application/json"]["schema"]
                    assert schema["$ref"].endswith("/ErrorResponse")
    assert "Deadline" in spec["components"]["schemas"]
    assert "ActionPlan" in spec["components"]["schemas"]


@pytest.mark.parametrize("path", ["documents/upload", "documents/analyze",
                                  "eligibility/evaluate", "action-plan/generate"])
def test_invalid_request(path):
    response = client.post("/api/v1/" + path, json={"private": "sensitive"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "sensitive" not in response.text


@pytest.mark.parametrize("path", ["documents/analyze", "eligibility/evaluate", "action-plan/generate"])
def test_unknown_document(path):
    res = client.post("/api/v1/" + path, json={"document_id": "missing", "profile": {}})
    assert res.status_code == 404
    assert res.json()["error"]["details"] is None
