from .mail_helpers import verified
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient as Browser
from backend.config import Settings
from backend.main import create_app
from .test_extraction import pdf

def TestClient(app):
    return Browser(app, client=(uuid4().hex, 50000))

base = "/api/v1/"
account = base + "account/"
docs = base + "documents/"


def user():
    return {"username": "u"+uuid4().hex[:12], "password": uuid4().hex}


def settings(tmp_path):
    return Settings(UPLOAD_DIR=tmp_path, AUDIT_KEY="isolated-test-only-"*3 if os.getenv("TEST_DATABASE_URL") else "", DATABASE_URL=os.getenv("TEST_DATABASE_URL",""),
                    DAILY_UPLOADS=1, DAILY_ANALYSES=1)


def test_shared_accounts(tmp_path):
    cfg = settings(tmp_path)
    one, two = user(), user()
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        assert a.get(account+"me").status_code == 401
        assert a.post(account+"register", json=verified(a, one)).is_success
        assert b.post(account+"register", json=verified(b, two)).is_success
        assert b.post(account+"login", json={**one, "password":two["password"]}).status_code == 401
        def upload(c):
            return c.post(docs+"upload", files={"file":("x.pdf",pdf())})
        key = upload(a).json()["document_id"]
        assert upload(a).status_code == 429
        assert upload(b).is_success
        assert b.get(docs+key+"/preview").status_code == 404
        assert b.delete(docs+key).status_code == 404
        assert a.post(account+"logout").is_success
        assert a.get(docs+key).status_code == 401
        assert b.post(account+"login", json=one).is_success
        assert b.get(docs+key+"/preview").status_code == 200
        assert upload(b).status_code == 429
        demo = b.post(docs+"demo/scholarship").json()["file"]["document_id"]
    with TestClient(create_app(cfg)) as c:
        assert c.post(account+"login", json=one).is_success
        assert c.get(docs+demo).json()["analysis"]["demo"]
        assert c.get(account+"me").json()["usage"]["uploads"]["used"] == 1
        assert c.request("DELETE", account+"me", json={"password":one["password"]}).is_success
        assert c.post(account+"login", json=one).status_code == 401
        with c.app.state.documents.transaction() as q:
            assert not q("SELECT id FROM documents WHERE id=?",key).fetchone()


def test_quota_race(tmp_path):
    cfg = settings(tmp_path)
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        uid = uuid4().hex
        def charge(i):
            try:
                (a,b)[i%2].app.state.documents.charge(uid,"analyses")
                return True
            except HTTPException as e:
                assert e.status_code == 429
                return False
        with ThreadPoolExecutor(4) as pool:
            assert sum(pool.map(charge,range(8))) == 1


def test_analysis_leases_and_cache(tmp_path, monkeypatch):
    from backend.services import ai_analyzer
    from .test_analysis import draft
    cfg = settings(tmp_path).model_copy(update={"DAILY_UPLOADS": 3})
    credentials = user()
    calls = []
    def simulate(settings, record):
        calls.append(1)
        return ai_analyzer.build(record, ai_analyzer.Draft(**draft()))
    monkeypatch.setattr(ai_analyzer, "analyze", simulate)
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        assert a.post(account+"register", json=verified(a, credentials)).is_success
        assert b.post(account+"login", json=credentials).is_success
        def upload():
            return a.post(docs+"upload", files={"file": ("file.pdf",pdf())}).json()["document_id"]
        def analyze(c, key):
            return c.post(docs+"analyze", json={"document_id":key}, headers={"X-Gemini-Consent":"yes"})
        key = upload()
        original = analyze(a,key)
        assert original.status_code == 200
        assert analyze(b,key).json() == original.json()
        other = upload()
        assert analyze(b,other).status_code == 429
        assert b.get(docs+other).json()["analyzing"] is False
        assert len(calls)==1
        assert b.get(account+"me").json()["usage"]["analyses"]["used"]==1
        assert b.delete(docs+key).is_success
        assert a.get(docs+key).status_code==404


def test_session_revocation(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as c:
        assert c.post(account+"register", json=verified(c, user())).is_success
        session = c.cookies["ctc_account"]
        assert c.post(account+"logout").is_success
        c.cookies.set("ctc_account",session)
        assert c.get(account+"me").status_code==401
        assert c.post(docs+"upload",content=b"untrusted").status_code==401


def test_registration_budget(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        db = client.app.state.documents
        from backend.services.accounts import digest
        addr = uuid4().hex
        for _ in range(5):
            db.charge(digest(addr), "signup", 5, 600)
        import pytest
        with pytest.raises(HTTPException) as exc:
            db.authenticate("temporary", "temporary-value", True, addr)
        assert exc.value.status_code == 429
