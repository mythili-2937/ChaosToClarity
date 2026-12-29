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


