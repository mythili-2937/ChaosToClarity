from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from time import time
import pytest
from backend.main import create_app
from backend.services import alerts, mail
from backend.services.accounts import Database
from .test_accounts import TestClient, settings, account
from .test_admin import signup
from .test_security import enroll


def test_lock_and_reset(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as a,TestClient(create_app(cfg)) as b:
        data,email=signup(a)
        invalid=dict(data,password="wrong-password-test")
        for _ in range(4):
            assert b.post(account+"login",json=invalid).status_code==401
        r=b.post(account+"login",json=invalid)
        assert r.status_code==429 and r.json()["error"]["code"]=="LOGIN_LOCKED"
        assert r.headers["retry-after"]=="900"
        assert b.post(account+"login",json=data).status_code==429
        state=a.get(account+"security").json()
        assert state["locked_until"]>time()
        assert sum(e["kind"]=="Temporary sign-in lock" for e in state["events"])==1
        token,_=a.app.state.documents.issue(email,"reset")
        data["password"]=uuid4().hex
        assert b.post(account+"reset-password",json=dict(data,token=token)).is_success
        assert b.post(account+"login",json=data).is_success
        assert a.get(account+"me").status_code==401


def test_rolling_window_expiry(tmp_path,monkeypatch):
    now=int(time())
    monkeypatch.setattr(alerts,"time",lambda:now)
    with TestClient(create_app(settings(tmp_path))) as c:
        data,_=signup(c)
        invalid=dict(data,password=uuid4().hex)
        for _ in range(4):
            assert c.post(account+"login",json=invalid).status_code==401
        now+=601
        for _ in range(4):
            assert c.post(account+"login",json=invalid).status_code==401
        assert c.post(account+"login",json=invalid).status_code==429
        now+=899
        assert c.post(account+"login",json=data).headers["retry-after"]=="1"
        now+=2
        assert c.post(account+"login",json=data).is_success


def test_mfa_challenge_does_not_count(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as c:
        data,_=signup(c)
        enroll(c,data)
        for _ in range(5):
            assert c.post(account+"login",json=data).json()["error"]["code"]=="SECOND_FACTOR"
        for _ in range(4):
            assert c.post(account+"login",json=dict(data,code="invalid")).status_code==401
        assert c.post(account+"login",json=dict(data,code="invalid")).status_code==429


def test_detection(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as c:
        data,_=signup(c)
        db=c.app.state.documents
        def sign(address,agent):
            db.authenticate(data["username"],data["password"],False,address,agent=agent)
        sign("192.0.2.43","Firefox/123 Linux private-canary")
        sign("192.0.2.50","Firefox/124 Linux")
        events=c.get(account+"security").json()["events"]
        flags=[e for e in events if e["kind"].startswith("Unusual")]
        assert len(flags)==1 and flags[0]["network"]=="192.0.2.0/24"
        assert "private-canary" not in str(events)
        for _ in range(3):
            c.post(account+"login",json=dict(data,password=uuid4().hex))
        sign("192.0.2.50","Firefox/124 Linux")
        assert "recent failed attempts" in str(c.get(account+"security").json())


def test_delivery_retry_and_privacy(tmp_path,monkeypatch,caplog):
    # Independent SQLite store with no background task for deterministic queue checks.
    from backend.config import Settings
    db=Database(Settings(UPLOAD_DIR=tmp_path))
    db.init()
    token,_=db.issue("sample@example.org","verify")
    password=uuid4().hex
    db.authenticate("sample",password,True,"192.0.2.55",proof=token)
    db.authenticate("sample",password,False,"203.0.113.97",agent="Chrome/123 Linux sensitive")
    original=mail.send
    def fail(*args):
        raise RuntimeError("private-canary")
    monkeypatch.setattr(mail,"send",fail)
    assert alerts.send_next(db)
    assert "private-canary" not in caplog.text
    assert not alerts.send_next(db)
    with db.transaction(True) as q:
        q("UPDATE alert_queue SET due=0")
    monkeypatch.setattr(mail,"send",original)
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(alerts.send_next,[db,db]))==1
    files=list((tmp_path/"mail-preview").glob("*-alert-*.txt"))
    assert len(files)==1
    text=files[0].read_text()
    assert "Unusual sign-in" in text and "203.0.113.0/24" in text
    assert all(x not in text for x in ("203.0.113.97","sensitive",password,token))


def test_parallel_failures(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as a,TestClient(create_app(cfg)) as b:
        data,_=signup(a)
        def fail(c):
            return c.post(account+"login",json=dict(data,password=uuid4().hex)).status_code
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(fail,[a,b]*3))==[401]*4+[429]*2
        assert a.post(account+"login",json=data).status_code==429


def test_admin_unlock_preserves_suspension(tmp_path):
    from backend.services.admin import set_role
    cfg=settings(tmp_path).model_copy(update={"LOGIN_FAILURE_LIMIT":3})
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        root,email=signup(a)
        data,_=signup(b)
        set_role(a.app.state.documents,root["username"],email,True)
        assert a.post(account+"login",json=root).is_success
        for _ in range(3):
            r=b.post(account+"login",json=dict(data,password="incorrect-value"))
        assert r.status_code==429
        admin="/api/v1/admin/"
        target=a.get(admin+"users",params={"search":data["username"]}).json()["users"][0]
        assert target["locked_until"]
        path=admin+"users/"+target["id"]+"/actions/"
        assert b.post(path+"unlock").status_code==403
        assert a.post(path+"suspend").is_success
        assert a.post(path+"unlock").is_success
        assert b.post(account+"login",json=data).status_code==403
        assert a.post(path+"reactivate").is_success
        assert b.post(account+"login",json=data).is_success
        assert "lock removed" in str(b.get(account+"security").json())
