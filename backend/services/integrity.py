"""Shared HMAC chain for account and administrative audit records."""
import hmac
import json
import secrets
from time import time

from fastapi import HTTPException

SOURCES = {"account": ("security_events","id"), "admin": ("admin_events","event_id")}
DDL = [
    """CREATE TABLE IF NOT EXISTS audit_links (
       seq BIGINT PRIMARY KEY, source TEXT NOT NULL, ref TEXT UNIQUE,
       commitment TEXT NOT NULL, tag TEXT NOT NULL, retired TEXT)""",
    """CREATE TABLE IF NOT EXISTS audit_head (
       singleton INTEGER PRIMARY KEY, total BIGINT NOT NULL, tag TEXT NOT NULL, proof TEXT NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS audit_version (version INTEGER PRIMARY KEY)"
]


def key(settings):
    value=settings.AUDIT_KEY.get_secret_value().strip()
    if value:
        if len(value)<32:
            raise ValueError("AUDIT_KEY needs at least 32 random characters")
        return value.encode()
    if settings.APP_ENV=="production":
        return hmac.digest(settings.MFA_KEY.get_secret_value().strip().encode(),
                           b"ChaosToClarity/audit/v1","sha256")
    path=settings.UPLOAD_DIR/".audit-key"
    if not path.exists():
        with path.open("xb") as out:
            path.chmod(0o600)
            out.write(secrets.token_bytes(32))
    value=path.read_bytes()
    if len(value)!=32:
        raise ValueError("Restore .audit-key")
    return value


def mac(q,*parts):
    data=json.dumps(parts,separators=(",",":"),ensure_ascii=True).encode()
    return hmac.digest(q.audit_key,data,"sha256").hex()


def initialize(q):
    if q("SELECT 1 FROM audit_version").fetchone():
        return
    if q("SELECT 1 FROM audit_head").fetchone() or q("SELECT 1 FROM audit_links LIMIT 1").fetchone():
        raise RuntimeError("Audit migration state missing")
    q("INSERT INTO audit_version VALUES (1)")
    q("INSERT INTO audit_head VALUES (1,0,'',?)",mac(q,"head",0,""))
    for source,(table,pk) in SOURCES.items():
        for row in q(f"SELECT * FROM {table} ORDER BY stamp,{pk}").fetchall():
            seal(q,source,row)


def seal(q,source,row):
    head=q("UPDATE audit_head SET total=total WHERE singleton=1 RETURNING total,tag,proof").fetchone()
    if not head or head[2]!=mac(q,"head",*head[:2]):
        raise HTTPException(503,"audit_integrity")
    seq=head[0]+1
    commitment=mac(q,"event",source,row)
    tag=mac(q,"link",seq,head[1],source,commitment)
    q("INSERT INTO audit_links VALUES (?,?,?,?,?,NULL)",seq,source,row[0],commitment,tag)
    q("UPDATE audit_head SET total=?,tag=?,proof=? WHERE singleton=1",seq,tag,mac(q,"head",seq,tag))


def expire(q,source,condition,value):
    table,pk=SOURCES[source]
    for row in q(f"SELECT * FROM {table} WHERE {condition}",value).fetchall():
        item=q("SELECT seq,commitment,tag FROM audit_links WHERE ref=? AND source=?",row[0],source).fetchone()
        if item and item[1]==mac(q,"event",source,row):
            q("UPDATE audit_links SET ref=NULL,retired=? WHERE seq=? AND ref=?",
              mac(q,"retired",*item),item[0],row[0])
        # A mismatched record stays detectable through its unretired link.
        q(f"DELETE FROM {table} WHERE {pk}=?",row[0])


def verify(q):
    head=q("SELECT total,tag,proof FROM audit_head WHERE singleton=1").fetchone()
    previous=""
    checked=live=0
    def result(ok):
        return dict(valid=ok,checked=checked,retained=live,stamp=int(time()*1000))
    if not head or head[2]!=mac(q,"head",*head[:2]):
        return result(False)
    for row in q("""SELECT l.seq,l.source,l.ref,l.commitment,l.tag,l.retired,s.*,a.*
                    FROM audit_links l LEFT JOIN security_events s ON l.ref=s.id
                    LEFT JOIN admin_events a ON l.ref=a.event_id ORDER BY l.seq"""):
        seq,source,ref,commitment,tag,retired=row[:6]
        if seq!=checked+1 or tag!=mac(q,"link",seq,previous,source,commitment):
            return result(False)
        if ref is None:
            if retired!=mac(q,"retired",seq,commitment,tag):
                return result(False)
        else:
            event=row[6:12] if source=="account" else row[12:]
            if retired is not None or event[0]!=ref or commitment!=mac(q,"event",source,event):
                return result(False)
            live+=1
        previous=tag
        checked+=1
    total=sum(q(f"SELECT count(*) FROM {table}").fetchone()[0] for table,_ in SOURCES.values())
    return result(head[:2]==(checked,previous) and total==live)
