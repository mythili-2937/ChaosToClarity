import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"service": "ChaosToClarity", "status": "ok", "version": "0.1.0"}


@pytest.mark.parametrize("path", ["/", "/upload.html", "/profile.html", "/dashboard.html",
                                  "/docs", "/openapi.json"])
def test_pages(path):
    assert client.get(path).status_code == 200


@pytest.mark.parametrize("method,path", [
    ("POST", "documents/upload"), ("POST", "documents/analyze"),
    ("POST", "eligibility/evaluate"), ("POST", "action-plan/generate"),
    ("GET", "documents/demo/preview"), ("DELETE", "documents/demo")
])
def test_pending(method, path):
    response = client.request(method, "/api/v1/" + path)
    assert response.status_code == 501
    error = response.json()["error"]
    assert error["code"] == "NOT_IMPLEMENTED"
    assert "C1" in error["message"] and error["details"] is None
