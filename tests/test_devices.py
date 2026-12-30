from backend.main import create_app
from .test_security import settings, TestClient, account, signup, enroll, url


def test_trust_and_remote_removal(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        data,_=signup(a)
        assert a.post(url+"/trust",json={"password":"incorrect-password"}).status_code==403
        response=a.post(url+"/trust",json=data)
        assert response.is_success and "HttpOnly" in response.headers["set-cookie"]
        ref=a.get(url).json()["trusted"][0]["id"]
        a.post(account+"logout")
        assert a.post(account+"login",json=data).is_success
        assert a.get(url).json()["sessions"][0]["trusted"]
        signup(b)
        assert b.post(url+"/devices/"+ref).status_code==404
        assert not b.get(url+"/audit?search=browser").json()["events"]
        assert b.post(account+"login",json=data).is_success
        assert b.post(url+"/devices/"+ref).is_success
        assert a.get(url).status_code==401
        assert not b.get(url).json()["trusted"]
        audit=b.get(url+"/audit?search=browser")
        assert len(audit.json()["events"])==3
        assert a.cookies.get("ctc_browser") not in audit.text


def test_factor_required(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as a:
        data,_=signup(a)
        _,_,codes=enroll(a,data)
        assert a.post(url+"/trust",json=data).status_code==401
        assert a.post(url+"/trust",json=dict(data,code=codes[0])).is_success
        a.post(account+"logout")
        assert a.post(account+"login",json=data).status_code==401
        assert a.post(account+"login",json=dict(data,code=codes[1])).is_success
        assert a.post(url+"/password",json=dict(data,code=codes[2],new_password="another-secure-example")).is_success
        assert not a.get(url).json()["trusted"]


def test_idle_and_limit(tmp_path):
    cfg=settings(tmp_path).model_copy(update={"SESSION_LIMIT":1})
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        data,_=signup(a)
        assert b.post(account+"login",json=data).is_success
        assert a.get(url).status_code==401
        assert b.get(url+"/audit?search=limit").json()["events"]
        with b.app.state.documents.transaction(True) as q:
            q("UPDATE session_activity SET seen=0 WHERE sid IN (SELECT digest FROM sessions WHERE uid=(SELECT uid FROM members WHERE name=?))",data["username"].lower())
        assert b.get(url).status_code==401
