import hashlib, secrets, re
from time import time
from fastapi import Request, HTTPException, APIRouter, Depends
from .account import protect
from ..services import audit

COOKIE='ctc_guest'

def require_guest(request: Request):
    if hasattr(request.state,'owner'): return
    protect(request)
    if request.app.state.settings.APP_ENV=='test':
        request.state.owner=request.cookies.get('ctc_session'); return
    db=request.app.state.documents
    token=request.cookies.get(COOKIE,'')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):
        token=secrets.token_urlsafe(32)
        request.state.guest_cookie=token
    uid=hashlib.sha256(token.encode()).hexdigest()[:32]
    ip=hashlib.sha256((request.client.host if request.client else 'unknown').encode()).hexdigest()
    db.charge(ip,'guest_network',request.app.state.settings.USER_REQUESTS_PER_MINUTE,60)
    with db.transaction(True) as q:
        created=q('INSERT INTO members(uid,name,salt,verifier) VALUES(?,?,?,?) ON CONFLICT(uid) DO NOTHING',uid,'guest_'+uid,'','').rowcount
        q('INSERT INTO guest_expiry(uid,expires) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET expires=excluded.expires',uid,int(time())+db.ttl+60)
        if created: audit.append(q,uid,'Guest session started')
    request.state.owner=uid
    db.charge(uid,'requests',request.app.state.settings.USER_REQUESTS_PER_MINUTE,60)

class GuestCookie:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        async def output(message):
            token=scope.get('state',{}).get('guest_cookie')
            if token and message['type']=='http.response.start':
                from starlette.responses import Response
                r=Response(); r.set_cookie(COOKIE,token,httponly=True,samesite='strict',secure=scope['scheme']=='https',path='/api/v1')
                message['headers'].extend((k,v) for k,v in r.raw_headers if k==b'set-cookie')
            await send(message)
        await self.app(scope,receive,output)

def require_admin(request: Request):
    protect(request)
    db=request.app.state.documents
    expected=request.app.state.settings.ADMIN_KEY.get_secret_value()
    supplied=request.headers.get('authorization','')
    ip=hashlib.sha256((request.client.host if request.client else 'unknown').encode()).hexdigest()
    db.charge(ip,'admin_attempt',30,60)
    if not expected or not secrets.compare_digest(supplied.encode(),('Bearer '+expected).encode()):
        with db.transaction(True) as q: audit.append(q,'admin','Admin access denied')
        raise HTTPException(401)

router=APIRouter(prefix='/admin',dependencies=[Depends(require_admin)])
@router.get('/security')
def monitor(request:Request,search:str=''):
    with request.app.state.documents.transaction() as q:
        rows=q('SELECT * FROM audit_chain WHERE LOWER(kind) LIKE ? ORDER BY seq DESC LIMIT 100','%'+search[:80].lower()+'%').fetchall()
        return dict(events=[dict(zip(('seq','stamp','actor','kind','target','device','network','prev','mac'),r),severity=audit.severity(r[3])) for r in rows],sessions=q('SELECT count(*) FROM guest_expiry WHERE expires>?',int(time())).fetchone()[0],documents=q('SELECT count(*) FROM documents WHERE expires>?',int(time())).fetchone()[0],total=q('SELECT seq FROM audit_head WHERE id=1').fetchone()[0])
@router.get('/security/integrity')
def integrity(request:Request):
    with request.app.state.documents.transaction(True) as q:
        q('UPDATE audit_head SET seq=seq WHERE id=1')
        return audit.verify(q)
