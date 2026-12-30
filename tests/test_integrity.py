import pytest
from backend.services import integrity,security,admin
from backend.services.accounts import Database
from backend.main import create_app
from backend.config import Settings
from .test_admin import signup,settings,TestClient,account,url


def test_admin_monitor(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as c:
        path=url+"security?verify=true"
        assert c.get(path).status_code==401
        data,email=signup(c)
        assert c.get(path).status_code==403
        db=c.app.state.documents
        admin.set_role(db,data["username"],email,True)
        assert c.post(account+"login",json=data).is_success
        result=c.get(path)
        assert result.json()["integrity"]["valid"]
        assert "no-store" in result.headers["cache-control"]
        assert data["username"] not in result.text and email not in result.text
        assert {"Admin","Account"}=={e["source"] for e in result.json()["events"]}


@pytest.mark.parametrize("sql",[
    "UPDATE security_events SET kind='Edited'",
    "DELETE FROM security_events",
    "UPDATE admin_events SET action='Edited'",
    "DELETE FROM audit_links WHERE seq=2",
    "UPDATE audit_head SET total=0",
    "UPDATE audit_links SET retired='fake',ref=NULL",
    "INSERT INTO admin_events VALUES ('fake',0,'a','b','c')"
])
def test_detect(tmp_path,sql):
    db=Database(Settings(UPLOAD_DIR=tmp_path))
    db.init()
    with db.transaction(True) as q:
        security.log(q,None,"Test")
        admin.event(q,"operator","site","test")
        assert integrity.verify(q)["valid"]
        q(sql)
        assert not integrity.verify(q)["valid"]


def test_upgrade_and_expiry(tmp_path):
    from backend.config import Settings
    db=Database(Settings(UPLOAD_DIR=tmp_path))
    db.init()
    with db.transaction(True) as q:
        q("DELETE FROM audit_version")
        q("DELETE FROM audit_head")
        q("INSERT INTO admin_events VALUES ('old',0,'operator','site','test')")
    db.init()
    with db.transaction() as q:
        report=integrity.verify(q)
        assert report["valid"] and report["checked"]==1 and report["retained"]==0
