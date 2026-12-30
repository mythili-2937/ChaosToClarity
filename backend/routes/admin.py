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


@router.get("/security")
def monitor(request: Request, verify: bool=False):
    """Live counts and minimized event feed. Optional full chain verification."""
    from time import time
    from ..services import integrity
    db=request.app.state.documents
    now=int(time())
    with db.transaction() as q:
        q("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ" if db.url else "BEGIN")
        admin.authorize(q,request.state.owner)
        since=(now-900)*1000
        counts=dict(q("SELECT kind,count(*) FROM security_events WHERE stamp>=? GROUP BY kind",since).fetchall())
        rows=q("""SELECT stamp,kind,'Account' FROM security_events WHERE stamp>=?
                  UNION ALL SELECT stamp,action,'Admin' FROM admin_events WHERE stamp>=?
                  ORDER BY 1 DESC LIMIT 25""",since,since).fetchall()
        denied=counts.get("Sign-in denied",0)+counts.get("Failed second factor",0)
        unusual=sum(v for k,v in counts.items() if k.startswith("Unusual sign-in"))
        locks=counts.get("Temporary sign-in lock",0)
        failures=q("SELECT count(*) FROM alert_queue WHERE attempts>=5 AND due<=?",now).fetchone()[0]
        return dict(stamp=now*1000,denied=denied,locks=locks,unusual=unusual,failures=failures,
                    events=[dict(stamp=t,kind=k,source=s) for t,k,s in rows],
                    integrity=integrity.verify(q) if verify else None)
