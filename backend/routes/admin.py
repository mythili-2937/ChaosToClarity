from typing import Literal
from fastapi import HTTPException, APIRouter, Depends, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from . import errors
from .account import require_user
from ..services import admin


def private(request: Request, response: Response):
    if request.app.state.settings.APP_ENV=="production":
        from ..services.security import enabled
        with request.app.state.documents.transaction() as q:
            if not enabled(q,request.state.owner):
                raise HTTPException(403,"admin_mfa")
    response.headers["Cache-Control"]="private, no-store"


router=APIRouter(prefix="/admin", dependencies=[Depends(require_user),Depends(private)],
                 responses=errors(401,403,404,422))


class Limits(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    uploads: int=Field(ge=0,le=100000)
    analyses: int=Field(ge=0,le=100000)


class Site(Limits):
    site_limit: int=Field(ge=0,le=1000000)


@router.get("/overview")
def overview(request: Request, days: int=Query(7,ge=1,le=90)):
    return admin.overview(request.app.state.documents,request.state.owner,days)


@router.get("/users")
def users(request: Request, search: str=Query("",pattern=r"^[a-zA-Z0-9_]{0,32}$"),
          page: int=Query(1,ge=1,le=100000)):
    return admin.members(request.app.state.documents,request.state.owner,search,page)


@router.post("/limits")
def defaults(request: Request, body: Site):
    return admin.change(request.app.state.documents,request.state.owner,"site","limits",body)


@router.post("/users/{uid}/limits")
def limits(request: Request, body: Limits, uid: str=Path(pattern="^[a-f0-9]{32}$")):
    return admin.change(request.app.state.documents,request.state.owner,uid,"limits",body)


@router.post("/users/{uid}/actions/{action}")
def update(request: Request, action: Literal["suspend","reactivate","logout","inherit","reset","unlock"],
           uid: str=Path(pattern="^[a-f0-9]{32}$")):
    return admin.change(request.app.state.documents,request.state.owner,uid,action)


@router.post("/limits/inherit")
def inherit(request: Request):
    return admin.change(request.app.state.documents,request.state.owner,"site","inherit")


@router.get('/security')
def security_monitor(request: Request, after: int=Query(0,ge=0), search: str=Query('',max_length=80)):
    from ..services import audit
    from time import time
    with request.app.state.documents.transaction() as q:
        admin.authorize(q, request.state.owner)
        rows=q('SELECT * FROM audit_chain WHERE seq>? AND LOWER(kind) LIKE ? ORDER BY seq DESC LIMIT 100',after,'%'+search.lower()+'%').fetchall()
        events=[dict(zip(('seq','stamp','actor','kind','target','device','network','prev','mac'),r), severity=audit.severity(r[3])) for r in rows]
        return dict(events=events, trusted=q('SELECT count(*) FROM trusted_browsers WHERE expires>?',int(time())).fetchone()[0], sessions=q('SELECT count(*) FROM sessions WHERE expires>?',int(time())).fetchone()[0], total=q('SELECT seq FROM audit_head WHERE id=1').fetchone()[0])


@router.get('/security/integrity')
def integrity(request: Request):
    from ..services import audit
    with request.app.state.documents.transaction(True) as q:
        admin.authorize(q,request.state.owner)
        q('UPDATE audit_head SET seq=seq WHERE id=1')
        return audit.verify(q)
