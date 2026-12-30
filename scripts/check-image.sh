#!/bin/sh
set -eu
cid=$(docker run -d --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --cap-drop ALL \
 -e MFA_KEY="$(openssl rand -base64 32 | tr '/+' '_-')" -e PUBLIC_ORIGIN=https://team.example -e DATABASE_URL=sqlite:////tmp/ctc/test.db \
 -e SMTP_HOST=example.org -e SMTP_USER=test -e SMTP_PASSWORD=dummy -e SMTP_FROM=test@example.org -e GEMINI_API_KEY=dummy -e GEMINI_MODEL=gemini-3.5-flash-lite -e FORWARDED_ALLOW_IPS=127.0.0.1 ctc:prod)
trap 'docker rm -f "$cid" >/dev/null' EXIT
docker exec -i "$cid" python - <<'PY'
import os,time,httpx
assert os.getuid()!=0
c=httpx.Client(base_url="http://127.0.0.1:8000",headers={"Host":"team.example","X-Forwarded-Proto":"https","Origin":"https://team.example"})
for _ in range(60):
    time.sleep(.25)
    try:
        assert c.get('/api/v1/health').status_code==200
        break
    except httpx.ConnectError:pass
assert c.get("/api/v1/account/me").status_code==401
from backend.main import app
token,_=app.state.documents.issue("smoke@example.org","verify")
r=c.post("/api/v1/account/register",json={"token":token,"username":"smoke","password":"temporary-check-only"})
assert r.status_code==200
c.cookies.set("ctc_account",r.cookies["ctc_account"])
assert c.get('/').status_code==200
for route in ('upload','demo/scholarship'):
    kw={'files':{'file':('sample.pdf',open('sample_documents/scholarship.pdf','rb'))}} if route=='upload' else {}
    r=c.post('/api/v1/documents/'+route,**kw)
    print(route,r.status_code)
    assert r.status_code==200
import subprocess
subprocess.run(["python","-m","backend.verify_audit"],check=True,stdout=subprocess.DEVNULL)
print('PASS',os.getuid())
PY
