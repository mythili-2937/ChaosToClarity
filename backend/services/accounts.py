"""Transactional account, quota and document storage. SQLite locally, PostgreSQL on Render."""
import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from time import time, monotonic
from uuid import uuid4

from fastapi import HTTPException
from pydantic import TypeAdapter

from . import admin, security, alerts, integrity
from .document_store import DocumentStore, Record
from ..schemas.document import Source, UploadResponse
from ..schemas.analysis import Analysis

sources = TypeAdapter(list[Source])
ddl = [
    "CREATE TABLE IF NOT EXISTS members (uid TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, salt TEXT NOT NULL, verifier TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS verified_email (uid TEXT PRIMARY KEY REFERENCES members ON DELETE CASCADE, email TEXT UNIQUE NOT NULL)",
    """CREATE TABLE IF NOT EXISTS mail_links (
        digest TEXT PRIMARY KEY, email TEXT NOT NULL, purpose TEXT NOT NULL,
        uid TEXT REFERENCES members ON DELETE CASCADE, expires BIGINT NOT NULL,
        UNIQUE(email,purpose))""",
    "CREATE INDEX IF NOT EXISTS mail_expiry ON mail_links(expires)",
    "CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, uid TEXT NOT NULL REFERENCES members ON DELETE CASCADE, expires BIGINT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS usage_counts (bucket TEXT PRIMARY KEY, used INTEGER NOT NULL, until_ts BIGINT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS documents (
        id TEXT PRIMARY KEY, uid TEXT NOT NULL REFERENCES members ON DELETE CASCADE,
        expires BIGINT NOT NULL, info TEXT NOT NULL, original BYTEA NOT NULL, parts TEXT NOT NULL,
        analysis TEXT, lease TEXT, lease_end BIGINT DEFAULT 0 NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS docs_owner ON documents(uid,expires)",
    "CREATE INDEX IF NOT EXISTS docs_expiry ON documents(expires)",
    "CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires)",
    "CREATE INDEX IF NOT EXISTS counts_expiry ON usage_counts(until_ts)",
]


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15,
                          r=8, p=3, maxmem=64*1024**2).hex()


class Database:
    def __init__(self, settings):
        self.settings = settings
        self.url = settings.DATABASE_URL.get_secret_value()
        self.path = settings.UPLOAD_DIR / "accounts.sqlite3"
        if self.url.startswith("sqlite:///"):
            from pathlib import Path
            self.path = Path(self.url[10:]).resolve()
            if not self.path.is_relative_to(settings.UPLOAD_DIR):
                raise ValueError("SQLite database must be inside UPLOAD_DIR")
            self.url = ""
        self.limits = {"uploads": settings.DAILY_UPLOADS, "analyses": settings.DAILY_ANALYSES}
        self.ttl = settings.DOCUMENT_TTL_MINUTES * 60

    @contextmanager
    def transaction(self, write=False):
        if self.url:
            import psycopg
            con = psycopg.connect(self.url, connect_timeout=5, options="-c statement_timeout=10000")
        else:
            con = sqlite3.connect(self.path, timeout=10)
            con.execute("PRAGMA foreign_keys=ON")
        try:
            if write and not self.url:
                con.execute("BEGIN IMMEDIATE")

            def execute(sql, *params):
                return con.execute(sql.replace("?", "%s") if self.url else sql, params)
            execute.audit_key=getattr(self,"audit_key",None)
            yield execute
            con.commit()
        finally:
            con.close()

    def init(self):
        with self.transaction(True) as q:
            if self.url:
                q("SELECT pg_advisory_xact_lock(7260451)")
            self.audit_key=q.audit_key=integrity.key(self.settings)
            for sql in ddl + admin.DDL + security.DDL + alerts.DDL + integrity.DDL:
                q(sql)
            integrity.initialize(q)
        self.purge()

    def purge(self):
        now = int(time())
        with self.transaction(True) as q:
            q("DELETE FROM login_guard WHERE updated<? AND locked_until<=?",now-86400,now)
            q("DELETE FROM alert_queue WHERE created<?",now-86400)
            q("DELETE FROM factors WHERE enabled=0 AND expires<=?",now)
            integrity.expire(q,"account","stamp<?",(now-30*86400)*1000)
            q("DELETE FROM daily_activity WHERE day<?", now-now%86400-89*86400)
            integrity.expire(q,"admin","stamp<?", (now-90*86400)*1000)
            q("DELETE FROM mail_links WHERE expires<=?", now)
            q("DELETE FROM trusted_browsers WHERE expires<=?",now)
            q("DELETE FROM sessions WHERE expires<=? OR digest IN (SELECT sid FROM session_activity WHERE seen<=?)",
              now,now-self.settings.SESSION_IDLE_SECONDS)
            q("DELETE FROM documents WHERE expires<=?", now)
            q("DELETE FROM usage_counts WHERE until_ts<=?", now)

        if self.settings.APP_ENV == "development":
            for path in (self.settings.UPLOAD_DIR / "mail-preview").glob("*.txt"):
                if path.stat().st_mtime + (900 if "-reset-" in path.name else 1800) <= now:
                    path.unlink(missing_ok=True)

    def count(self, q, user, kind, limit, window=86400):
        now = int(time())
        if kind in self.limits:
            limit = admin.defaults(q,self)[2] if user=="site" else admin.limits(q,self,user)[kind]
        if limit == 0:
            raise HTTPException(429,"quota",headers={"Retry-After":str(window-now%window)})
        reset = now - now % window + window
        row = q("""INSERT INTO usage_counts(bucket, used, until_ts) VALUES (?,1,?)
                   ON CONFLICT(bucket) DO UPDATE SET used=usage_counts.used+1
                   WHERE usage_counts.used<? RETURNING used""",
                f"{user}:{kind}:{reset}", reset, limit).fetchone()
        if not row:
            raise HTTPException(429, "quota", headers={"Retry-After": str(reset-now)})

        if user!="site" and kind in ("uploads","analyses","demos"):
            admin.track(q,kind,now)

    def charge(self, user, kind, limit=None, window=86400):
        with self.transaction(True) as q:
            self.count(q, user, kind, limit or self.limits[kind], window)

    def issue(self, email, purpose, owner=None):
        token = secrets.token_urlsafe(32)
        with self.transaction(True) as q:
            existing = q("SELECT uid FROM verified_email WHERE email=?", email).fetchone()
            if purpose == "reset":
                if not existing:
                    return
                owner = existing[0]
            elif existing:
                return
            username = None
            if owner:
                if purpose == "link" and q("SELECT uid FROM verified_email WHERE uid=?", owner).fetchone():
                    return
                username = q("SELECT name FROM members WHERE uid=?", owner).fetchone()[0]
            q("""INSERT INTO mail_links(digest,email,purpose,uid,expires) VALUES(?,?,?,?,?)
                 ON CONFLICT(email,purpose) DO UPDATE SET digest=excluded.digest,
                 uid=excluded.uid,expires=excluded.expires""",
              digest(token), email, purpose, owner, int(time())+(900 if purpose=="reset" else 1800))
        return token, username

    def consume(self, q, token, purpose):
        row = q("""DELETE FROM mail_links WHERE digest=? AND purpose=? AND expires>?
                   RETURNING email,uid""", digest(token), purpose, int(time())).fetchone()
        if not row:
            raise HTTPException(400, "invalid_link")
        return row

    def bind(self, q, uid, email):
        if not q("INSERT INTO verified_email VALUES (?,?) ON CONFLICT DO NOTHING", uid, email).rowcount:
            raise HTTPException(400, "invalid_link")

    def link(self, token, uid, password):
        with self.transaction() as q:
            row = q("SELECT salt,verifier FROM members WHERE uid=?",uid).fetchone()
        if not row or not secrets.compare_digest(derive(password,row[0]),row[1]):
            raise HTTPException(403)
        with self.transaction(True) as q:
            email, owner = self.consume(q, token, "link")
            if uid != owner:
                raise HTTPException(403)
            self.bind(q, uid, email)

    def reset(self, token, password):
        with self.transaction() as q:
            if not q("SELECT uid FROM mail_links WHERE digest=? AND purpose='reset' AND expires>?",
                     digest(token), int(time())).fetchone():
                raise HTTPException(400, "invalid_link")
        salt = secrets.token_hex(16)
        verifier = derive(password, salt)
        with self.transaction(True) as q:
            email, uid = self.consume(q, token, "reset")
            if not q("UPDATE members SET salt=?,verifier=? WHERE uid=?",
                     salt, verifier, uid).rowcount:
                raise HTTPException(400, "invalid_link")
            q("DELETE FROM trusted_browsers WHERE uid=?",uid)
            q("DELETE FROM sessions WHERE uid=?", uid)

            name=q("SELECT name FROM members WHERE uid=?",uid).fetchone()[0]
            alerts.clear(q,name)
            security.clear_pending(q,uid)
            security.log(q,uid,"Password reset · all sessions ended")

    def authenticate(self, name, password, register, address, proof="", code="", agent="", browser="", previous=""):
        context=security.describe(address,agent)
        self.charge(digest(address), "signup" if register else "signin", 5 if register else 20, 600)
        name = name.lower()
        if not register:
            self.charge(digest(name),"account-signin",15,600)
        with self.transaction() as q:
            row = q("SELECT uid,salt,verifier FROM members WHERE name=?", name).fetchone()
        salt = secrets.token_hex(16) if register or not row else row[1]
        verifier = derive(password, salt)
        token = secrets.token_urlsafe(32)
        error = None
        with self.transaction(True) as q:
            if register:
                email, _ = self.consume(q, proof, "verify")
                uid = uuid4().hex
                if not q("INSERT INTO members VALUES (?,?,?,?) ON CONFLICT(name) DO NOTHING",
                         uid, name, salt, verifier).rowcount:
                    raise HTTPException(409, "unavailable")
                self.bind(q, uid, email)
                admin.track(q,"signups",int(time()))
                method="Password"
            else:
                uid = row[0] if row else None
                # Serialize with password changes, then the shared username guard.
                if uid and not q("UPDATE members SET name=name WHERE uid=? AND verifier=?",uid,row[2]).rowcount:
                    raise HTTPException(401)
                failures=alerts.current(q,name,self.settings)
                if not row or not secrets.compare_digest(verifier,row[2]):
                    error=HTTPException(401)
                elif q("SELECT uid FROM access_policy WHERE uid=? AND suspended=1",uid).fetchone():
                    raise HTTPException(403)
                else:
                    try:
                        method=security.validate(q,self,uid,code)
                    except HTTPException as exc:
                        if exc.detail!="bad_code":
                            raise
                        error=exc
                if error:
                    reason="Failed second factor" if error.detail=="bad_code" else "Sign-in denied"
                    delay=alerts.failure(q,name,uid,context,failures,self.settings,reason)
                    if delay:
                        error=alerts.locked(delay)
                else:
                    alerts.inspect_login(q,uid,context,method,failures)
            if not error:
                alerts.clear(q,name)
                q("INSERT INTO sessions VALUES (?,?,?)", digest(token), uid, int(time())+43200)
                q("INSERT INTO devices VALUES (?,?,?,?,?)",digest(token),uuid4().hex,int(time()),*context)
                now=int(time())
                trusted=q("""UPDATE trusted_browsers SET seen=? WHERE marker=? AND uid=? AND expires>?
                             AND device=? RETURNING ref""",now,digest(browser),uid,now,context[0]).fetchone()
                q("INSERT INTO session_activity VALUES (?,?,?)",digest(token),now,trusted[0] if trusted else None)
                if trusted:
                    security.log(q,uid,"Trusted browser recognized",context)
                if previous and q("DELETE FROM sessions WHERE digest=? AND uid=?",digest(previous),uid).rowcount:
                    security.log(q,uid,"Session replaced",context)
                old=q("""SELECT s.digest FROM sessions s LEFT JOIN session_activity a ON s.digest=a.sid
                         WHERE s.uid=? AND s.digest<>? AND s.expires>? AND (a.seen IS NULL OR a.seen>?)
                         ORDER BY COALESCE(a.seen,0) DESC,s.digest""",
                      uid,digest(token),now,now-self.settings.SESSION_IDLE_SECONDS).fetchall()
                for (stale,) in old[self.settings.SESSION_LIMIT-1:]:
                    q("DELETE FROM sessions WHERE digest=?",stale)
                    security.log(q,uid,"Session ended · session limit",context)
                security.log(q,uid,"Registered" if register else "Signed in · "+method,context)
        # Commit the failed attempt before returning an error to the caller.
        if error:
            raise error
        return token

    def identify(self, token, passive=False):
        sid=digest(token or "")
        now=int(time())
        with self.transaction(True) as q:
            row = q("SELECT uid FROM sessions WHERE digest=? AND expires>? AND uid NOT IN (SELECT uid FROM access_policy WHERE suspended=1)",
                    sid, now).fetchone()
            if row and passive:
                if not q("SELECT 1 FROM session_activity WHERE sid=? AND seen>?",sid,now-self.settings.SESSION_IDLE_SECONDS).fetchone():
                    raise HTTPException(401)
            elif row:
                if not q("""INSERT INTO session_activity (sid,seen)
                            SELECT digest,? FROM sessions WHERE digest=?
                            ON CONFLICT(sid) DO UPDATE SET seen=excluded.seen
                            WHERE session_activity.seen>?""",now,sid,now-self.settings.SESSION_IDLE_SECONDS).rowcount:
                    q("DELETE FROM sessions WHERE digest=?",sid)
                    security.log(q,row[0],"Session expired · inactivity")
                    row=None
        if not row:
            raise HTTPException(401)
        return row[0]

    def account(self, uid):
        now = int(time())
        reset = now - now % 86400 + 86400
        with self.transaction() as q:
            name = q("SELECT name,email FROM members LEFT JOIN verified_email USING(uid) WHERE uid=?", uid).fetchone()
            if not name:
                raise HTTPException(401)
            usage = {}
            role = admin.admin(q,uid)
            mfa = security.enabled(q,uid)
            for kind, limit in admin.limits(q,self,uid).items():
                row = q("SELECT used FROM usage_counts WHERE bucket=?", f"{uid}:{kind}:{reset}").fetchone()
                usage[kind] = {"limit": limit, "used": row[0] if row else 0}
            docs = q("SELECT info,expires FROM documents WHERE uid=? AND expires>? ORDER BY expires DESC",
                     uid, now).fetchall()
        return dict(two_factor=mfa, admin_requires_2fa=role and self.settings.APP_ENV=="production", is_admin=role, username=name[0], email=name[1], usage=usage, reset=reset,
                    documents=[dict(file=json.loads(info), expires=end) for info,end in docs])

    def logout(self, token):
        with self.transaction(True) as q:
            row=q("DELETE FROM sessions WHERE digest=? RETURNING uid", digest(token or "")).fetchone()
            if row:
                security.log(q,row[0],"Signed out")

    def remove(self, uid, password, code=""):
        self.charge(uid,"security",10,600)
        with self.transaction() as q:
            row = q("SELECT salt, verifier FROM members WHERE uid=?", uid).fetchone()
        if not row or not secrets.compare_digest(derive(password, row[0]), row[1]):
            raise HTTPException(403)
        with self.transaction(True) as q:
            if not q("UPDATE members SET name=name WHERE uid=? AND verifier=?",uid,row[1]).rowcount:
                raise HTTPException(401)
            security.validate(q,self,uid,code)
            alerts.clear(q,q("SELECT name FROM members WHERE uid=?",uid).fetchone()[0])
            q("DELETE FROM quota_policy WHERE subject=?", uid)
            integrity.expire(q,"account","uid=?",uid)
            q("DELETE FROM members WHERE uid=?", uid)
            q("DELETE FROM usage_counts WHERE bucket LIKE ?", uid+":%")

    def save(self, uid, name, data, kind, parts, warnings, draft=None):
        info, _ = DocumentStore(1).save(None, name, data, kind, parts, warnings)
        end = int(time()) + self.ttl
        analysis = None
        if draft:
            from .requirement_extractor import build
            info.demo = True
            analysis = build(Record(uid, monotonic()+self.ttl, info, data, parts), draft).model_dump_json()
        with self.transaction(True) as q:
            q("INSERT INTO documents(id,uid,expires,info,original,parts,analysis) VALUES(?,?,?,?,?,?,?)",
              info.document_id, uid, end, info.model_dump_json(), data,
              sources.dump_json(parts).decode(), analysis)
        return info, uid

    def get(self, key, uid):
        with self.transaction() as q:
            row = q("""SELECT expires,info,original,parts,analysis,lease_end FROM documents
                       WHERE id=? AND uid=? AND expires>?""", key, uid, int(time())).fetchone()
        if not row:
            raise HTTPException(404)
        end, info, data, parts, result, lease = row
        return Record(uid, monotonic()+end-time(), UploadResponse.model_validate_json(info),
                      bytes(data), sources.validate_json(parts),
                      Analysis.model_validate_json(result) if result else None, lease > time())

    def reserve(self, key, uid):
        lease = uuid4().hex
        now = int(time())
        with self.transaction(True) as q:
            if not q("""UPDATE documents SET lease=?,lease_end=? WHERE id=? AND uid=?
                        AND expires>? AND analysis IS NULL AND lease_end<=?""",
                     lease, now+600, key, uid, now, now).rowcount:
                raise HTTPException(409)
            self.count(q, uid, "analyses", self.limits["analyses"])
            self.count(q, "site", "analyses", self.settings.SITE_DAILY_ANALYSES)
        return lease

    def finish(self, key, uid, lease, result):
        with self.transaction(True) as q:
            changed = q("""UPDATE documents SET analysis=?,lease=NULL,lease_end=0
                           WHERE id=? AND uid=? AND lease=? AND expires>?""",
                        result.model_dump_json() if result else None, key, uid, lease, int(time()))
            if result and not changed.rowcount:
                raise HTTPException(404)

    def delete(self, key, uid):
        with self.transaction(True) as q:
            if not q("DELETE FROM documents WHERE id=? AND uid=?", key, uid).rowcount:
                raise HTTPException(404)
