from fastapi.testclient import TestClient
from backend.main import create_app
from backend.config import Settings

def test_guest_and_admin(tmp_path):
    key='a'*40
    with TestClient(create_app(Settings(UPLOAD_DIR=tmp_path,ADMIN_KEY=key))) as c:
        assert c.get('/api/v1/admin/security').status_code==401
        assert c.get('/account.html').status_code==404
        assert c.post('/api/v1/documents/analyze',json={'document_id':'missing'}).status_code==404
        assert c.cookies.get('ctc_guest')
        headers={'Authorization':'Bearer '+key}
        assert c.get('/api/v1/admin/security',headers=headers).status_code==200
        assert c.get('/api/v1/admin/security/integrity',headers=headers).json()['valid']
