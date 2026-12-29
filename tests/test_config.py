import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.config import Settings, load_settings, ROOT
from backend.main import create_app


@pytest.mark.parametrize("key,value", [
    ("APP_PORT", 0), ("APP_PORT", 65536), ("APP_HOST", " "),
    ("DOCUMENT_TTL_MINUTES", -1), ("MAX_UPLOAD_SIZE_MB", 0),
    ("UPLOAD_DIR", "frontend/private"), ("UPLOAD_DIR", "."),
])
def test_invalid_settings(key, value):
    with pytest.raises(ValidationError):
        Settings(**{key: value})


def test_environment(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("APP_PORT=9000\nAPP_NAME=Example\n")
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.setenv("APP_PORT", "8100")
    settings = load_settings(path)
    assert settings.APP_PORT == 8100 and settings.APP_NAME == "Example"
    assert Settings().UPLOAD_DIR == ROOT / "uploads"


def test_startup_and_privacy(tmp_path):
    settings = Settings(APP_NAME="Test", UPLOAD_DIR=tmp_path / "files", GEMINI_API_KEY="dummy")
    assert "dummy" not in repr(settings) + settings.model_dump_json()
    app = create_app(settings)

    with TestClient(app) as client:
        assert settings.UPLOAD_DIR.is_dir()
        assert client.get("/api/v1/health").json()["service"] == "Test"
        assert "dummy" not in client.get("/openapi.json").text
        for url in ("/.env.example", "/backend/config.py", "/api/v1/missing"):
            response = client.get(url)
            assert response.status_code == 404
            assert response.json()["error"]["code"] == "NOT_FOUND"
