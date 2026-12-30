"""Account security. No raw IPs, request headers, session tokens or OTPs in activity."""
import base64
import hashlib
import ipaddress
import os
import secrets
from io import BytesIO
from time import time
from uuid import uuid4

from . import alerts
import pyotp
import qrcode
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

DDL = [
    """CREATE TABLE IF NOT EXISTS trusted_browsers (
        ref TEXT PRIMARY KEY, uid TEXT NOT NULL REFERENCES members ON DELETE CASCADE,
        marker TEXT UNIQUE NOT NULL, device TEXT NOT NULL, created BIGINT NOT NULL,
        seen BIGINT NOT NULL, expires BIGINT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS browser_owner ON trusted_browsers(uid)",
    """CREATE TABLE IF NOT EXISTS session_activity (
        sid TEXT PRIMARY KEY REFERENCES sessions ON DELETE CASCADE,
        seen BIGINT NOT NULL, browser TEXT REFERENCES trusted_browsers ON DELETE SET NULL)""",
    """CREATE TABLE IF NOT EXISTS factors (
        uid TEXT PRIMARY KEY REFERENCES members ON DELETE CASCADE, seed TEXT NOT NULL,
        enabled INTEGER NOT NULL, expires BIGINT NOT NULL, step BIGINT NOT NULL, owner TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS backup_codes (
        uid TEXT REFERENCES members ON DELETE CASCADE, digest TEXT PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS devices (
        sid TEXT PRIMARY KEY REFERENCES sessions ON DELETE CASCADE, device_id TEXT UNIQUE NOT NULL,
        started BIGINT NOT NULL, device TEXT NOT NULL, network TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS security_events (
        id TEXT PRIMARY KEY, uid TEXT REFERENCES members ON DELETE CASCADE, stamp BIGINT NOT NULL,
        kind TEXT NOT NULL, device TEXT NOT NULL, network TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS event_user ON security_events(uid,stamp)",
    "CREATE INDEX IF NOT EXISTS event_time ON security_events(stamp)",
    "CREATE INDEX IF NOT EXISTS ctc_sessions_uid ON sessions(uid)",
]


def cipher(settings):
    value = settings.MFA_KEY.get_secret_value().strip()
    if value:
        return Fernet(value.encode())
    if settings.APP_ENV == "production":
        raise RuntimeError("Configure MFA_KEY")
    path = settings.UPLOAD_DIR / ".mfa-key"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, "wb") as out:
            out.write(Fernet.generate_key())
    return Fernet(path.read_bytes())


def describe(address, agent):
    try:
        ip = ipaddress.ip_address(address)
        network = str(ipaddress.ip_network((ip, 24 if ip.version == 4 else 48), strict=False))
    except ValueError:
        network = "Unknown network"
    browser = next((name for key, name in [("Edg/", "Edge"), ("Firefox/", "Firefox"),
        ("Chrome/", "Chrome"), ("Safari/", "Safari")] if key in agent), "Other browser")
    os_name = next((key for key in ["Android","iPhone","iPad","Windows","Mac OS","Linux"]
                    if key in agent), "Unknown OS")
    return browser+" · "+os_name, network


def log(q, uid, kind, context=("", "")):
    from .integrity import seal
    row=(uuid4().hex,uid,int(time()*1000),kind,*context)
    q("INSERT INTO security_events VALUES (?,?,?,?,?,?)",*row)
    seal(q,"account",row)


    if kind in alerts.NOTICE or kind.startswith("Unusual sign-in"):
        alerts.enqueue(q,uid,kind,context)


def enabled(q, uid):
    return bool(q("SELECT 1 FROM factors WHERE uid=? AND enabled=1", uid).fetchone())


def clear_pending(q, uid):
    q("DELETE FROM factors WHERE uid=? AND enabled=0",uid)


def checked_step(db, uid, seed, code):
    try:
        decoded = cipher(db.settings).decrypt(seed.encode()).decode()
    except InvalidToken:
        raise HTTPException(503, "mfa_key") from None
    owner, secret = decoded.split(":",1)
    if owner != uid:
        raise HTTPException(503, "mfa_key")
    otp = pyotp.TOTP(secret)
    step = int(time())//30
    for candidate in (step,step-1,step+1):
        if secrets.compare_digest(otp.at(candidate*30),code):
            return candidate
    raise HTTPException(401,"bad_code")


def backup_hash(uid, code):
    return hashlib.sha256((uid+":"+code).encode()).hexdigest()


def validate(q, db, uid, code):
    row = q("SELECT seed FROM factors WHERE uid=? AND enabled=1",uid).fetchone()
    if not row:
        return "Password"
    if not code:
        raise HTTPException(401,"second_factor")
    code = code.replace("-","").strip().upper()
    if len(code)==6 and code.isascii() and code.isdigit():
        step = checked_step(db, uid, row[0], code)
        if q("UPDATE factors SET step=? WHERE uid=? AND enabled=1 AND step<?",
             step,uid,step).rowcount:
            return "Authenticator"
    elif len(code)==24 and q("DELETE FROM backup_codes WHERE uid=? AND digest=?",
                              uid,backup_hash(uid,code)).rowcount:
        return "Recovery code"
    raise HTTPException(401,"bad_code")


def rotate(q, uid):
    q("DELETE FROM backup_codes WHERE uid=?",uid)
    codes = [secrets.token_hex(12).upper() for _ in range(10)]
    for code in codes:
        q("INSERT INTO backup_codes VALUES (?,?)",uid,backup_hash(uid,code))
    return ["-".join(code[i:i+6] for i in range(0,24,6)) for code in codes]


def status(db, uid, sid, marker=""):
    now=int(time())
    with db.transaction() as q:
        sessions=q("""SELECT s.digest,s.expires,d.device_id,d.started,d.device,d.network,a.seen,b.ref
                     FROM sessions s LEFT JOIN devices d ON d.sid=s.digest
                     LEFT JOIN session_activity a ON a.sid=s.digest
                     LEFT JOIN trusted_browsers b ON b.ref=a.browser AND b.expires>?
                     WHERE s.uid=? AND s.expires>? AND (a.seen IS NULL OR a.seen>?)
                     ORDER BY a.seen DESC""",now,uid,now,now-db.settings.SESSION_IDLE_SECONDS).fetchall()
        browsers=q("""SELECT ref,device,created,seen,expires,marker FROM trusted_browsers
                      WHERE uid=? AND expires>? ORDER BY seen DESC""",uid,now).fetchall()
        events=q("""SELECT stamp,kind,device,network FROM security_events
                   WHERE uid=? AND stamp>? ORDER BY stamp DESC LIMIT 50""",uid,(now-30*86400)*1000).fetchall()
        member=q("SELECT name FROM members WHERE uid=?",uid).fetchone()
        lock=q("SELECT locked_until FROM login_guard WHERE subject=? AND locked_until>?",
               alerts.subject(member[0]),now).fetchone() if member else None
        subscribed=bool(q("SELECT 1 FROM verified_email WHERE uid=?",uid).fetchone())
        return dict(locked_until=lock[0] if lock else None,alerts_enabled=subscribed,
                    local_preview=not bool(db.settings.SMTP_HOST or db.settings.RESEND_API_KEY.get_secret_value().strip()),enabled=enabled(q,uid),
                    remaining=q("SELECT count(*) FROM backup_codes WHERE uid=?",uid).fetchone()[0],
                    trusted=[dict(id=r,device=d,created=c,seen=t,expires=e,current=m==marker)
                             for r,d,c,t,e,m in browsers],
                    limit=db.settings.SESSION_LIMIT,idle=db.settings.SESSION_IDLE_SECONDS,
                    sessions=[dict(current=key==sid,last_seen=seen,trusted=bool(browser),
                                   expires=min(end,seen+db.settings.SESSION_IDLE_SECONDS) if seen else end,id=ref,started=start,device=device,network=net)
                              for key,end,ref,start,device,net,seen,browser in sessions],
                    events=[dict(stamp=t,kind=k,device=d,network=n) for t,k,d,n in events])


def edit(db, uid, sid, action, password, code, new_password, context):
    from .accounts import derive
    from .admin import admin
    db.charge(uid,"security",10,600)
    with db.transaction() as q:
        row=q("SELECT name,salt,verifier FROM members WHERE uid=?",uid).fetchone()
    if not row or not secrets.compare_digest(derive(password,row[1]),row[2]):
        raise HTTPException(403)
    if action=="password":
        if not new_password or password==new_password:
            raise HTTPException(422)
        salt=secrets.token_hex(16)
        verifier=derive(new_password,salt)
    with db.transaction(True) as q:
        if not q("UPDATE members SET name=name WHERE uid=? AND verifier=?",uid,row[2]).rowcount:
            raise HTTPException(401)
        if not q("SELECT 1 FROM sessions WHERE digest=? AND uid=? AND expires>?",sid,uid,int(time())).fetchone():
            raise HTTPException(401)
        active=enabled(q,uid)
        if action=="setup":
            if active:
                raise HTTPException(409,"security")
            secret=pyotp.random_base32()
            encrypted=cipher(db.settings).encrypt((uid+":"+secret).encode()).decode()
            clear_pending(q,uid)
            q("INSERT INTO factors VALUES (?,?,0,?,-1,?)",uid,encrypted,int(time())+600,sid)
            uri=pyotp.TOTP(secret).provisioning_uri(name=row[0],issuer_name="ChaosToClarity")
            image=BytesIO()
            qrcode.make(uri,box_size=5).save(image,format="PNG")
            return dict(secret=secret,qr="data:image/png;base64,"+base64.b64encode(image.getvalue()).decode())
        if action=="enable":
            pending=q("SELECT seed FROM factors WHERE uid=? AND owner=? AND enabled=0 AND expires>?",
                      uid,sid,int(time())).fetchone()
            if not pending:
                raise HTTPException(409,"security")
            if len(code)!=6 or not code.isascii() or not code.isdigit():
                raise HTTPException(401,"bad_code")
            step=checked_step(db,uid,pending[0],code)
            q("UPDATE factors SET enabled=1,step=?,expires=0,owner='' WHERE uid=?",step,uid)
        else:
            if action not in ("password","trust") and not active:
                raise HTTPException(409,"security")
            validate(q,db,uid,code)
        if action=="trust":
            from .accounts import digest
            now=int(time())
            token=secrets.token_urlsafe(32)
            ref=uuid4().hex
            if q("SELECT count(*) FROM trusted_browsers WHERE uid=? AND expires>?",uid,now).fetchone()[0]>=10:
                raise HTTPException(409,"security")
            q("INSERT INTO trusted_browsers VALUES (?,?,?,?,?,?,?)",
              ref,uid,digest(token),context[0],now,now,now+2592000)
            q("UPDATE session_activity SET browser=? WHERE sid=?",ref,sid)
            log(q,uid,"Browser trusted",context)
            return token
        if action=="disable":
            if db.settings.APP_ENV=="production" and admin(q,uid):
                raise HTTPException(403)
            q("DELETE FROM factors WHERE uid=?",uid)
            q("DELETE FROM backup_codes WHERE uid=?",uid)
        if action=="password":
            q("UPDATE members SET salt=?, verifier=? WHERE uid=?",salt,verifier,uid)
            q("DELETE FROM mail_links WHERE uid=?",uid)
            clear_pending(q,uid)
            alerts.clear(q,row[0])
        q("DELETE FROM trusted_browsers WHERE uid=?",uid)
        codes=rotate(q,uid) if action in ("enable","regenerate") else []
        q("DELETE FROM sessions WHERE uid=? AND digest<>?",uid,sid)
        log(q,uid,{"enable":"2FA enabled","disable":"2FA disabled","regenerate":"Recovery codes replaced",
                   "password":"Password changed"}[action],context)
        return dict(codes=codes)
