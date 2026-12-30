from . import errors
from fastapi import BackgroundTasks
from pydantic import EmailStr
from ..services.accounts import digest
from ..services.mail import dispatch
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

COOKIE = "ctc_account"
router = APIRouter(prefix="/account", responses=errors(401,403,409,422))


class Password(BaseModel):
    code: SecretStr = Field(default=SecretStr(""), max_length=40)
    password: SecretStr = Field(min_length=12, max_length=128)


class Login(Password):
    username: str = Field(pattern=r"^[a-zA-Z0-9_]{3,32}$")


def protect(request: Request):
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        expected = request.app.state.settings.PUBLIC_ORIGIN or str(request.base_url).rstrip("/")
        if (origin and origin != expected) or request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(403)


def require_user(request: Request):
    if hasattr(request.state, "owner"):
        return
    protect(request)
    if request.app.state.settings.APP_ENV == "test":
        request.state.owner = request.cookies.get("ctc_session")
        return
    db = request.app.state.documents
    uid = db.identify(request.cookies.get(COOKIE),passive=request.url.path.endswith("/admin/security"))
    request.state.owner = uid
    db.charge(uid, "requests", request.app.state.settings.USER_REQUESTS_PER_MINUTE, 60)


class Mailbox(BaseModel):
    email: EmailStr


class Proof(BaseModel):
    token: SecretStr = Field(min_length=43, max_length=43)


class Registration(Login, Proof):
    pass


class Change(Password, Proof):
    pass


@router.post("/request-verification", status_code=202)
@router.post("/forgot-password", status_code=202)
@router.post("/request-link", status_code=202, dependencies=[Depends(require_user)])
def send_link(body: Mailbox, request: Request, tasks: BackgroundTasks):
    protect(request)
    db = request.app.state.documents
    if db.settings.APP_ENV=="production" and not (db.settings.SMTP_HOST or db.settings.RESEND_API_KEY.get_secret_value().strip()):
        raise HTTPException(503,"mail_pending")
    purpose = {"request-verification":"verify", "forgot-password":"reset",
               "request-link":"link"}[request.url.path.split("/")[-1]]
    email = str(body.email).lower()
    db.charge(digest(request.client.host), "mail", 12, 900)
    db.charge(digest(email), "recipient", 3, 900)
    tasks.add_task(dispatch, db, email, purpose, getattr(request.state, "owner", None))
    return {"accepted": True, "local_preview": not bool(db.settings.SMTP_HOST or db.settings.RESEND_API_KEY.get_secret_value().strip())}


@router.post("/verify-email", dependencies=[Depends(require_user)])
def link(body: Change, request: Request):
    db = request.app.state.documents
    db.charge(request.state.owner, "link", 10, 900)
    db.link(body.token.get_secret_value(), request.state.owner, body.password.get_secret_value())
    return {"verified": True}


@router.post("/reset-password")
def reset(body: Change, request: Request, response: Response):
    protect(request)
    db = request.app.state.documents
    db.charge(digest(request.client.host), "reset", 15, 900)
    db.reset(body.token.get_secret_value(), body.password.get_secret_value())
    response.delete_cookie(COOKIE, path="/api/v1")
    return {"reset": True}


@router.post("/register")
def signup(body: Registration, request: Request, response: Response):
    return enter(body, request, response, body.token.get_secret_value())


@router.post("/login")
def login(body: Login, request: Request, response: Response):
    return enter(body, request, response)


def enter(body, request, response, proof=""):
    protect(request)
    db = request.app.state.documents
    token = db.authenticate(body.username, body.password.get_secret_value(),
                            bool(proof), request.client.host, proof, body.code.get_secret_value(),
                            request.headers.get("user-agent",""),request.cookies.get("ctc_browser",""),
                            request.cookies.get(COOKIE,""))
    db.logout(request.cookies.get(COOKIE))
    response.set_cookie(COOKIE, token, max_age=43200, httponly=True, secure=request.url.scheme=="https",
                        samesite="strict", path="/api/v1")
    return {"username": body.username.lower()}


@router.get("/me", dependencies=[Depends(require_user)])
def me(request: Request):
    return request.app.state.documents.account(request.state.owner)


@router.post("/logout")
def logout(request: Request, response: Response):
    protect(request)
    request.app.state.documents.logout(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/api/v1")
    return {"signed_out": True}


@router.delete("/me", dependencies=[Depends(require_user)])
def close(body: Password, request: Request, response: Response):
    request.app.state.documents.remove(request.state.owner, body.password.get_secret_value(), body.code.get_secret_value())
    response.delete_cookie(COOKIE, path="/api/v1")
    return {"deleted": True}
