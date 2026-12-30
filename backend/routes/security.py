from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field, SecretStr
from . import errors
from .account import COOKIE, Password, require_user
from ..services import security
from ..services.accounts import digest


def private(response: Response):
    response.headers["Cache-Control"]="private, no-store"


router=APIRouter(prefix="/account/security",dependencies=[Depends(require_user),Depends(private)],
                 responses=errors(401,403,404,409,422,503))


class Update(Password):
    new_password: SecretStr | None=Field(default=None,min_length=12,max_length=128)


def identity(request):
    return request.app.state.documents,request.state.owner,digest(request.cookies[COOKIE])


@router.get("")
def details(request: Request):
    return security.status(*identity(request),digest(request.cookies.get("ctc_browser","")))


@router.post("/sessions/{device_id}")
def revoke(request: Request,device_id: str):
    db,uid,sid=identity(request)
    with db.transaction(True) as q:
        if device_id=="others":
            q("DELETE FROM sessions WHERE uid=? AND digest<>?",uid,sid)
        elif not q("""DELETE FROM sessions WHERE uid=? AND digest<>? AND digest IN
                      (SELECT sid FROM devices WHERE device_id=?)""",uid,sid,device_id).rowcount:
            raise HTTPException(404)
        security.log(q,uid,"Other sessions ended" if device_id=="others" else "Session revoked",
                     security.describe(request.client.host,request.headers.get("user-agent","")))
    return {"revoked":True}



@router.post("/trust")
def trust(request: Request,response: Response,body: Password):
    token=security.edit(*identity(request),"trust",body.password.get_secret_value(),
                        body.code.get_secret_value(),None,
                        security.describe(request.client.host,request.headers.get("user-agent","")))
    response.set_cookie("ctc_browser",token,max_age=2592000,httponly=True,
                        secure=request.url.scheme=="https",samesite="strict",path="/api/v1")
    return {"codes":[]}


@router.post("/devices/{ref}")
def forget(request: Request,response: Response,ref: str):
    db,uid,sid=identity(request)
    with db.transaction(True) as q:
        row=q("SELECT marker FROM trusted_browsers WHERE ref=? AND uid=?",ref,uid).fetchone()
        if not row:
            raise HTTPException(404)
        q("""DELETE FROM sessions WHERE uid=? AND digest<>? AND digest IN
             (SELECT sid FROM session_activity WHERE browser=?)""",uid,sid,ref)
        q("DELETE FROM trusted_browsers WHERE ref=? AND uid=?",ref,uid)
        security.log(q,uid,"Browser forgotten · linked remote sessions ended",
                     security.describe(request.client.host,request.headers.get("user-agent","")))
        if row[0]==digest(request.cookies.get("ctc_browser","")):
            response.delete_cookie("ctc_browser",path="/api/v1")
    return {"revoked":True}


@router.get("/audit")
def audit(request: Request,page: int=1,search: str=""):
    from time import time
    db,uid,_=identity(request)
    if not 1<=page<=100000 or len(search)>80:
        raise HTTPException(422)
    with db.transaction() as q:
        rows=q("""SELECT stamp,kind,device,network FROM security_events
                  WHERE uid=? AND stamp>? AND LOWER(kind) LIKE ?
                  ORDER BY stamp DESC,id DESC LIMIT 51 OFFSET ?""",
               uid,(int(time())-2592000)*1000,"%"+search.lower()+"%",(page-1)*50).fetchall()
    return dict(more=len(rows)>50,events=[dict(stamp=t,kind=k,device=d,network=n)
                                         for t,k,d,n in rows[:50]])


@router.post("/{action}")
def modify(action: Literal["setup","enable","regenerate","disable","password"], body: Update, request: Request):
    return security.edit(*identity(request),action,body.password.get_secret_value(),
                         body.code.get_secret_value(),body.new_password.get_secret_value() if body.new_password else None,
                         security.describe(request.client.host,request.headers.get("user-agent","")))
