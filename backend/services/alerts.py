"""Shared login guard and transactional security mail queue."""
import asyncio
from datetime import datetime, timezone
from email.message import EmailMessage
import hashlib
import json
import logging
from time import time
from uuid import uuid4

from fastapi import HTTPException
from . import mail

logger = logging.getLogger(__name__)
DDL = [
    """CREATE TABLE IF NOT EXISTS login_guard (
       subject TEXT PRIMARY KEY, failures TEXT NOT NULL, locked_until BIGINT NOT NULL,
       updated BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS alert_queue (
       id TEXT PRIMARY KEY, uid TEXT NOT NULL REFERENCES members ON DELETE CASCADE,
       reason TEXT NOT NULL, device TEXT NOT NULL, network TEXT NOT NULL,
       created BIGINT NOT NULL, due BIGINT NOT NULL, attempts INTEGER NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS alert_due ON alert_queue(due)",
    "CREATE INDEX IF NOT EXISTS guard_age ON login_guard(updated)",
]

NOTICE = {"2FA enabled", "2FA disabled", "Recovery codes replaced", "Password changed",
          "Password reset · all sessions ended", "Browser trusted", "Temporary sign-in lock", "Sign-in lock removed by administrator"}


def subject(name):
    return hashlib.sha256(name.lower().encode()).hexdigest()


def enqueue(q, uid, reason, context):
    if not q("SELECT 1 FROM verified_email WHERE uid=?",uid).fetchone():
        return
    now=int(time())
    q("INSERT INTO alert_queue VALUES (?,?,?,?,?,?,?,0)",uuid4().hex,uid,reason,*context,now,now)


def current(q, name, settings):
    # Serialize decisions on this username, including unknown names, across replicas.
    key=subject(name)
    now=int(time())
    events,until=q("""INSERT INTO login_guard VALUES (?,'[]',0,?)
        ON CONFLICT(subject) DO UPDATE SET updated=login_guard.updated
        RETURNING failures,locked_until""",key,now).fetchone()
    if until>now:
        raise locked(until-now)
    if until:
        return []
    return [stamp for stamp in json.loads(events) if stamp>now-settings.LOGIN_WINDOW_SECONDS]


def locked(seconds):
    return HTTPException(429,"login_locked",headers={"Retry-After":str(seconds)})


def failure(q, name, uid, context, previous, settings, reason):
    from .security import log
    now=int(time())
    previous.append(now)
    delay=settings.LOGIN_LOCK_SECONDS if len(previous)>=settings.LOGIN_FAILURE_LIMIT else 0
    q("UPDATE login_guard SET failures=?,locked_until=?,updated=? WHERE subject=?",
      json.dumps(previous),now+delay if delay else 0,now,subject(name))
    if uid:
        log(q,uid,reason,context)
        if delay:
            log(q,uid,"Temporary sign-in lock",context)
    else:
        from . import audit
        audit.append(q, "unknown", reason, context=context)
        if delay:
            audit.append(q, "unknown", "Temporary sign-in lock", context=context)
    return delay


def clear(q,name):
    q("DELETE FROM login_guard WHERE subject=?",subject(name))


def inspect_login(q, uid, context, method, failures):
    from .security import log
    rows=q("""SELECT device,network FROM security_events WHERE uid=? AND stamp>=?
            AND (kind='Registered' OR kind LIKE ?) ORDER BY stamp DESC LIMIT 100""",uid,(int(time())-30*86400)*1000,"Signed in%").fetchall()
    reasons=[]
    device,network=context
    if rows and context not in rows:
        if device not in {r[0] for r in rows} and device!="Other browser · Unknown OS":
            reasons.append("unfamiliar browser or operating system")
        if network not in {r[1] for r in rows} and network!="Unknown network":
            reasons.append("unfamiliar network")
        if not reasons and "Unknown" not in device and network!="Unknown network":
            reasons.append("new browser and network combination")
    if len(failures)>=3:
        reasons.append("recent failed attempts")
    if method=="Recovery code":
        reasons.append("recovery code used")
    if reasons:
        log(q,uid,"Unusual sign-in · "+", ".join(reasons),context)


def deliver(settings, email, reason, device, network, created):
    stamp=datetime.fromtimestamp(created, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    origin=settings.PUBLIC_ORIGIN or f"http://127.0.0.1:{settings.APP_PORT}"
    msg=EmailMessage()
    msg["Subject"]="ChaosToClarity | Account security alert"
    msg["From"]=settings.SMTP_FROM or "preview@localhost"
    msg["To"]=email
    note=""
    if reason=="Temporary sign-in lock":
        note=(f"Repeated failures paused new sign-ins for {settings.LOGIN_LOCK_SECONDS} seconds. "
              "Wait or use Forgot password to regain access. Existing sessions are still active.")
    elif reason.startswith("Unusual sign-in"):
        note="This sign-in succeeded. A new browser, VPN or network change can trigger a warning."
    details=" · ".join(item for item in (device,network) if item)
    msg.set_content(f"{reason}\n{stamp}\n{details}\n\n{note}\n\n"
                    "If this was you, no action is needed. Otherwise, open ChaosToClarity directly, "
                    "change your password, review two-factor authentication and end unfamiliar sessions. "
                    "Never send passwords or codes in a reply.\n\n"
                    f"Account security: {origin}/security.html\n")
    mail.send(settings,msg,"alert")


def send_next(db):
    now=int(time())
    with db.transaction(True) as q:
        row=q("""SELECT a.id,v.email,a.reason,a.device,a.network,a.created,a.attempts
                 FROM alert_queue a JOIN verified_email v ON v.uid=a.uid
                 WHERE a.due<=? AND a.attempts<5 ORDER BY a.created LIMIT 1""",now).fetchone()
        if not row:
            return False
        key,email,reason,device,network,created,attempts=row
        if not q("""UPDATE alert_queue SET attempts=attempts+1,due=?
                    WHERE id=? AND attempts=? AND due<=?""",now+180,key,attempts,now).rowcount:
            return False
    try:
        deliver(db.settings,email,reason,device,network,created)
    except Exception:
        logger.error("Security email delivery failed on attempt %d of 5",attempts+1)
        with db.transaction(True) as q:
            q("UPDATE alert_queue SET due=? WHERE id=? AND attempts=?",
              int(time())+30*2**attempts,key,attempts+1)
    else:
        with db.transaction(True) as q:
            q("DELETE FROM alert_queue WHERE id=?",key)
    return True


async def worker(db):
    while True:
        try:
            if await asyncio.to_thread(send_next,db):
                continue
        except Exception:
            logger.error("Security alert queue unavailable")
        await asyncio.sleep(3)
