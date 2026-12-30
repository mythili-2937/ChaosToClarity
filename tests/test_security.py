from pydantic import SecretStr
from concurrent.futures import ThreadPoolExecutor
import pyotp
from cryptography.fernet import Fernet
from backend.main import create_app
from backend.services import security
from .test_accounts import settings, TestClient, account
from .test_admin import signup

url=account+"security"


def enroll(c, data):
    pwd={"password":data["password"]}
    setup=c.post(url+"/setup",json=pwd)
    assert setup.is_success and setup.json()["qr"].startswith("data:image/png;base64,")
    assert "no-store" in setup.headers["cache-control"]
    key=setup.json()["secret"]
    code=pyotp.TOTP(key).now()
    r=c.post(url+"/enable",json=dict(pwd,code=code))
    assert r.status_code==200 and len(r.json()["codes"])==10
    return key,code,r.json()["codes"]


def test_factor(tmp_path,monkeypatch):
    cfg=settings(tmp_path).model_copy(update={"MFA_KEY":SecretStr(Fernet.generate_key().decode())})
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        data,email=signup(a)
        assert b.post(account+"login",json=data).is_success
        key,code,codes=enroll(a,data)
        assert b.get(url).status_code==401
        assert b.post(account+"login",json=data).json()["error"]["code"]=="SECOND_FACTOR"
        assert b.post(account+"login",json=dict(data,code=code)).status_code==401
        assert b.post(account+"login",json=dict(data,code="invalid")).status_code==401
        assert b.get(account+"me").status_code==401
        future=security.time()+30
        monkeypatch.setattr(security,"time",lambda: future)
        fresh=pyotp.TOTP(key).at(future)
        assert b.post(account+"login",json=dict(data,code=fresh)).is_success
        assert a.post(account+"login",json=dict(data,code=fresh)).status_code==401
        state=a.get(url).json()
        assert len(state["sessions"])==2 and state["remaining"]==10
        assert "Failed second factor" in str(state)
        assert key not in str(state) and codes[0] not in str(state)
        with a.app.state.documents.transaction() as q:
            assert not q("SELECT uid FROM factors WHERE seed=?",key).fetchone()
        other=next(s for s in state["sessions"] if not s["current"])
        assert a.post(url+"/sessions/"+other["id"]).is_success
        assert b.get(url).status_code==401
        token,_=a.app.state.documents.issue(email,"reset")
        assert b.post(account+"reset-password",json=dict(token=token,password="another-test-password")).is_success
        data["password"]="another-test-password"
        assert b.post(account+"login",json=data).status_code==401
        def use(c):
            return c.post(account+"login",json=dict(data,code=codes[0])).status_code
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(use,[a,b]))==[200,401]


def test_recovery_and_password(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        data,_=signup(a)
        key,code,codes=enroll(a,data)
        assert a.post(url+"/disable",json=data).status_code==401
        rotated=a.post(url+"/regenerate",json=dict(data,code=codes[1])).json()["codes"]
        assert b.post(account+"login",json=dict(data,code=codes[0])).status_code==401
        assert b.post(account+"login",json=dict(data,code=rotated[0])).is_success
        assert b.get(url).json()["remaining"]==9
        assert a.post(url+"/password",json=dict(data,code=rotated[1],new_password="new-secure-test-password")).is_success
        assert b.get(url).status_code==401
        assert a.post(url+"/disable",json=dict(data,code=rotated[2])).status_code==403
        data["password"]="new-secure-test-password"
        assert a.post(url+"/disable",json=dict(data,code=rotated[2])).is_success
        assert b.post(account+"login",json=data).is_success
        assert not b.get(url).json()["enabled"]


def test_device_isolation(tmp_path):
    cfg=settings(tmp_path)
    with TestClient(create_app(cfg)) as a,TestClient(create_app(cfg)) as b:
        data,_=signup(a)
        signup(b)
        assert b.post(url+"/sessions/"+a.get(url).json()["sessions"][0]["id"]).status_code==404
        assert a.post(url+"/setup",json={"password":"incorrect-password"}).status_code==403
        assert a.post(url+"/setup",json=data).is_success
        with a.app.state.documents.transaction(True) as q:
            q("UPDATE factors SET expires=0 WHERE enabled=0 AND uid=(SELECT uid FROM members WHERE name=?)",data["username"])
        assert a.post(url+"/enable",json=dict(data,code="123456")).status_code==409
        assert not a.get(url).json()["enabled"]
