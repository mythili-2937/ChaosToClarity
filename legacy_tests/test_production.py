from cryptography.fernet import Fernet
from .mail_helpers import verified
import pytest
from fastapi.testclient import TestClient
from backend.config import Settings
from backend.main import create_app

origin = "https://team.example"
password = "synthetic-test-password-12345"
base = dict(MFA_KEY=Fernet.generate_key().decode(),APP_ENV="production", PUBLIC_ORIGIN=origin, DATABASE_URL="postgresql://test",
            SMTP_HOST="smtp.example.org", SMTP_USER="test", SMTP_FROM="test@example.org", SMTP_PASSWORD="dummy", GEMINI_API_KEY="test", GEMINI_MODEL="test")


@pytest.mark.parametrize("key", ["MFA_KEY","SMTP_HOST","SMTP_PASSWORD","DATABASE_URL", "GEMINI_API_KEY", "PUBLIC_ORIGIN", "GEMINI_MODEL"])
def test_closed(key):
    with pytest.raises(ValueError):
        Settings(**{**base, key: ""})


def test_private_access(tmp_path):
    settings = Settings(**{**base, "DATABASE_URL": "sqlite:///"+str(tmp_path / "accounts.db")}, UPLOAD_DIR=tmp_path)
    assert password not in settings.model_dump_json() + repr(settings)
    with TestClient(create_app(settings), base_url=origin) as c:
        assert c.get("/api/v1/health").status_code == 200
        assert c.get("/api/v1/account/me").status_code == 401
        assert c.get("http://team.example/").status_code == 403
        assert c.post("/api/v1/account/register", headers={"Origin":origin},
                      json=verified(c, {"username":"tester","password":password})).status_code == 200
        assert c.get("https://other.example/").status_code == 403
        assert c.get("/docs").status_code == 404
        page = c.get("/")
        assert page.status_code == 200 and "no-store" in page.headers["cache-control"]
        assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
        demo = "/api/v1/documents/demo/scholarship"
        assert c.post(demo, headers={"Origin":"https://other.example"}).status_code == 403
        assert c.post(demo).status_code == 403
        c.headers.update({"Origin":origin})
        result = c.post(demo)
        assert result.status_code == 200 and all(cookie.secure for cookie in c.cookies.jar)
        assert c.post("/api/v1/documents/analyze", json={"document_id":"x"*140000}).status_code == 413


def test_worker(tmp_path):
    from .test_extraction import pdf, word
    with TestClient(create_app(Settings(**{**base, "DATABASE_URL": "sqlite:///"+str(tmp_path / "accounts.db")}, UPLOAD_DIR=tmp_path)), base_url=origin) as c:
        assert c.post("/api/v1/account/register", headers={"Origin":origin},
                      json=verified(c, {"username":"tester","password":password})).status_code == 200
        c.headers.update({"Origin": origin})
        for ext, data, status in [("pdf", pdf(), 200), ("docx", word(), 200), ("pdf", b"bad", 415)]:
            r = c.post("/api/v1/documents/upload", files={"file": ("sample."+ext, data)})
            assert r.status_code == status


def test_admin_requires_factor(tmp_path):
    from backend.services.admin import set_role
    from .test_security import enroll
    cfg=Settings(**{**base,"DATABASE_URL":"sqlite:///"+str(tmp_path/"security.db")},UPLOAD_DIR=tmp_path)
    with TestClient(create_app(cfg), base_url=origin) as c:
        c.headers.update({"Origin":origin})
        credentials={"username":"operator","password":password}
        assert c.post("/api/v1/account/register", json=verified(c,credentials)).is_success
        email=c.get("/api/v1/account/me").json()["email"]
        set_role(c.app.state.documents,"operator",email,True)
        assert c.post("/api/v1/account/login",json=credentials).is_success
        assert c.get("/api/v1/admin/overview").status_code==403
        _,_,codes=enroll(c,credentials)
        assert c.get("/api/v1/admin/overview").json()["security"]["enrolled"]==1
        assert c.post("/api/v1/account/security/disable",json=dict(credentials,code=codes[0])).status_code==403
        assert c.get("/api/v1/account/security").json()["remaining"]==10
