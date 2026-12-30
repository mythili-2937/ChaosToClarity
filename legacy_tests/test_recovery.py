from concurrent.futures import ThreadPoolExecutor
import re
import pytest
from .test_accounts import TestClient, settings, account, user
from backend.main import create_app
from backend.services.accounts import derive, digest
from uuid import uuid4

def preview(c, kind):
    folder = c.app.state.settings.UPLOAD_DIR / "mail-preview"
    path = max(folder.glob(f"*-{kind}-*.txt"), key=lambda x:x.stat().st_mtime_ns)
    return re.search(r"#\w+=([\w-]+)",path.read_text()).group(1)


def test_reset(tmp_path):
    cfg=settings(tmp_path)
    values=user()
    mail={"email":values["username"]+"@example.org"}
    with TestClient(create_app(cfg)) as a, TestClient(create_app(cfg)) as b:
        assert a.post(account+"register",json=values).status_code==422
        assert a.post(account+"request-verification",json=mail).status_code==202
        token=preview(a,"verify")
        assert a.post(account+"reset-password",json=dict(values,token=token)).status_code==400
        assert a.post(account+"register",json=dict(values,token=token)).is_success
        assert a.post(account+"register",json=dict(values,token=token)).status_code==400
        assert b.post(account+"login",json=values).is_success
        unknown=a.post(account+"forgot-password",json={"email":uuid4().hex+"@example.org"})
        assert unknown.json()==a.post(account+"forgot-password",json=mail).json()
        old=preview(a,"reset")
        assert b.post(account+"forgot-password",json=mail).status_code==202
        token=preview(a,"reset")
        body={"token":token,"password":uuid4().hex}
        assert b.post(account+"reset-password",json=dict(body,token=old)).status_code==400
        with a.app.state.documents.transaction() as q:
            assert q("SELECT digest FROM mail_links WHERE email=?",mail["email"]).fetchone()[0]==digest(token)
        def use(c):
            return c.post(account+"reset-password",json=body).status_code
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(use,[a,b]))==[200,400]
        assert a.get(account+"me").status_code==b.get(account+"me").status_code==401
        assert a.post(account+"login",json=values).status_code==401
        assert b.post(account+"login",json=dict(values,password=body["password"])).is_success
        assert b.get(account+"me").json()["email"]==mail["email"]


def test_existing_account_and_expiry(tmp_path):
    values=user()
    mail={"email":values["username"]+"@example.org"}
    with TestClient(create_app(settings(tmp_path))) as c:
        db=c.app.state.documents
        salt=uuid4().hex
        with db.transaction(True) as q:
            q("INSERT INTO members VALUES (?,?,?,?)",uuid4().hex,values["username"],salt,derive(values["password"],salt))
        assert c.post(account+"login",json=values).is_success
        assert c.post(account+"request-link",json=mail).is_success
        body=dict(values,token=preview(c,"link"))
        assert c.post(account+"verify-email",json=dict(body,password=uuid4().hex)).status_code==403
        assert c.post(account+"verify-email",json=body).is_success
        assert c.post(account+"forgot-password",json=mail).is_success
        with db.transaction(True) as q:
            q("UPDATE mail_links SET expires=0 WHERE email=?",mail["email"])
        assert c.post(account+"reset-password",json=dict(values,token=preview(c,"reset"))).status_code==400
        assert c.post(account+"forgot-password",json=mail).is_success
        assert c.post(account+"forgot-password",json=mail).status_code==429


@pytest.mark.parametrize("port", [465,587])
def test_smtp_delivery(monkeypatch,tmp_path,port):
    from backend.services import mail
    from backend.config import Settings
    from unittest.mock import MagicMock
    mock=MagicMock()
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL" if port==465 else "SMTP",mock)
    cfg=Settings(UPLOAD_DIR=tmp_path, SMTP_HOST="smtp.example.org", SMTP_USER="sample",
                 SMTP_PASSWORD="secret-canary", SMTP_FROM="service@example.org", SMTP_PORT=port,
                 PUBLIC_ORIGIN="https://app.example.org")
    mail.deliver(cfg,"test@example.org","reset","sample-token","sample")
    session=mock.return_value
    assert session.starttls.called == (port==587)
    assert session.login.called
    msg=session.send_message.call_args.args[0]
    assert "https://app.example.org/account.html#reset=sample-token" in msg.get_content()
    assert "secret-canary" not in str(msg)+repr(cfg)
    assert not (tmp_path/"mail-preview").exists()


def test_mail_failure_is_private(tmp_path,monkeypatch,caplog):
    from backend.services import mail
    def fail(*args):
        raise RuntimeError("private-canary")
    monkeypatch.setattr(mail,"deliver",fail)
    with TestClient(create_app(settings(tmp_path))) as c:
        res=c.post(account+"request-verification",json={"email":uuid4().hex+"@example.org"})
        assert res.status_code==202 and "private-canary" not in caplog.text+res.text
        assert "delivery failed" in caplog.text
