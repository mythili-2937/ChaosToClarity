from uuid import uuid4
import pytest
from backend.main import create_app
from backend.services.admin import set_role
from .test_accounts import TestClient, settings, user, docs, account
from .mail_helpers import verified
from .test_extraction import pdf

url="/api/v1/admin/"


def signup(client):
    data=user()
    assert client.post(account+"register",json=verified(client,data)).is_success
    return data,client.get(account+"me").json()["email"]


def test_controls(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        assert a.get(url+"overview").status_code==401
        root,email=signup(a)
        db=a.app.state.documents
        who,_=signup(b)
        assert b.get(url+"users").status_code==403
        assert b.post(url+"limits",json=dict(uploads=1,analyses=1,site_limit=1)).status_code==403
        with pytest.raises(ValueError):
            set_role(db,root["username"],"wrong@example.org",True)
        set_role(db,root["username"],email,True)
        assert a.get(url+"overview").status_code==401
        assert a.post(account+"login",json=root).is_success
        def find(name):
            return a.get(url+"users",params={"search":name}).json()["users"][0]
        actor=find(root["username"])
        assert a.post(url+"users/"+actor["id"]+"/actions/suspend").status_code==403
        target=find(who["username"])
        path=url+"users/"+target["id"]
        assert b.post(path+"/actions/reset").status_code==403
        assert a.post(path+"/limits",json=dict(uploads=0,analyses=0)).is_success
        def upload():
            return b.post(docs+"upload",files={"file":("private.pdf",pdf())})
        assert upload().status_code==429
        assert a.post(path+"/limits",json=dict(uploads=-1,analyses=1)).status_code==422
        assert a.post(path+"/limits",json=dict(uploads=1,analyses=0)).is_success
        key=upload().json()["document_id"]
        assert a.get(docs+key+"/preview").status_code==404
        assert b.post(docs+"analyze",headers={"X-Gemini-Consent":"yes"},json={"document_id":key}).status_code==429
        assert upload().status_code==429
        assert find(who["username"])["uploads_used"]==1
        overview=a.get(url+"overview?days=7").json()
        assert len(overview["history"])==7 and overview["history"][-1]["uploads"]>=1
        assert "private.pdf" not in str(overview) and email not in str(overview)
        assert a.post(path+"/actions/reset").is_success
        assert upload().is_success
        assert a.post(path+"/actions/inherit").is_success
        assert not find(who["username"])["custom"]
        for action in ("logout","suspend"):
            assert a.post(path+"/actions/"+action).is_success
            assert b.get(account+"me").status_code==401
            if action=="suspend":
                assert b.post(account+"login",json=who).status_code==403
                assert a.post(path+"/actions/reactivate").is_success
            assert b.post(account+"login",json=who).is_success
        assert a.get(url+"overview").json()["events"]
        set_role(db,root["username"],email,False)
        assert a.get(url+"users").status_code==401


def test_shared_limits(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as a,TestClient(create_app(cfg)) as b:
        root,email=signup(a)
        signup(b)
        db=a.app.state.documents
        set_role(db,root["username"],email,True)
        a.post(account+"login",json=root)
        original=a.get(url+"overview").json()["limits"]
        try:
            assert a.post(url+"limits",json=dict(uploads=12,analyses=7,site_limit=0)).is_success
            assert b.get(account+"me").json()["usage"]["uploads"]["limit"]==12
            key=b.post(docs+"upload",files={"file":("notice.pdf",pdf())}).json()["document_id"]
            assert b.post(docs+"analyze",headers={"X-Gemini-Consent":"yes"},json={"document_id":key}).status_code==429
            assert b.get(account+"me").json()["usage"]["analyses"]["used"]==0
        finally:
            assert a.post(url+"limits/inherit").is_success
            assert a.get(url+"overview").json()["limits"]==original
