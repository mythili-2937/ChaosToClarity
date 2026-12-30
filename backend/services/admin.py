"""Administrative state and aggregate metrics shared by SQLite and PostgreSQL."""
from time import time
from uuid import uuid4
from fastapi import HTTPException
from . import alerts

DDL = [
    """CREATE TABLE IF NOT EXISTS access_policy (
        uid TEXT PRIMARY KEY REFERENCES members ON DELETE CASCADE,
        administrator INTEGER NOT NULL DEFAULT 0, suspended INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS quota_policy (
        subject TEXT PRIMARY KEY, uploads INTEGER, analyses INTEGER, site_limit INTEGER)""",
    """CREATE TABLE IF NOT EXISTS daily_activity (
        day BIGINT NOT NULL, kind TEXT NOT NULL, total BIGINT NOT NULL, PRIMARY KEY(day,kind))""",
    """CREATE TABLE IF NOT EXISTS admin_events (
        event_id TEXT PRIMARY KEY, stamp BIGINT NOT NULL, actor TEXT NOT NULL,
        target TEXT NOT NULL, action TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS admin_stamp ON admin_events(stamp)",
]


def track(q, kind, now):
    q("""INSERT INTO daily_activity VALUES (?,?,1)
         ON CONFLICT(day,kind) DO UPDATE SET total=daily_activity.total+1""",
      now-now%86400, kind)


def event(q, actor, target, action):
    from .integrity import seal
    row=(uuid4().hex,int(time()*1000),actor,target,action)
    q("INSERT INTO admin_events VALUES (?,?,?,?,?)",*row)
    seal(q,"admin",row)


def admin(q, uid):
    return bool(q("SELECT uid FROM access_policy WHERE uid=? AND administrator=1 AND suspended=0",
                  uid).fetchone())


def authorize(q, uid):
    if not admin(q, uid):
        raise HTTPException(403)


def set_role(db, username, email, grant):
    with db.transaction(True) as q:
        row = q("""SELECT uid FROM members JOIN verified_email USING(uid)
                   WHERE name=? AND email=?""", username.lower(), email.lower()).fetchone()
        if not row:
            raise ValueError("No verified account matches that username and email.")
        uid = row[0]
        if not q("""INSERT INTO access_policy(uid,administrator) VALUES (?,?)
                    ON CONFLICT(uid) DO UPDATE SET administrator=excluded.administrator
                    WHERE access_policy.suspended=0""",uid,int(grant)).rowcount:
            raise ValueError("Reactivate the account before changing its role.")
        q("DELETE FROM sessions WHERE uid=?",uid)
        event(q,"operator",uid,"Granted admin" if grant else "Revoked admin")


def defaults(q, db):
    row = q("SELECT uploads,analyses,site_limit FROM quota_policy WHERE subject='site'").fetchone()
    return row or (*db.limits.values(), db.settings.SITE_DAILY_ANALYSES)


def limits(q, db, uid):
    base = defaults(q, db)
    row = q("SELECT uploads,analyses FROM quota_policy WHERE subject=?",uid).fetchone()
    return dict(zip(("uploads","analyses"),row or base[:2]))


def overview(db, actor, days):
    now = int(time())
    day = now-now%86400
    with db.transaction() as q:
        authorize(q, actor)
        totals = q("""SELECT count(*),coalesce(sum(suspended),0),count(verified_email.uid)
                      FROM members LEFT JOIN access_policy USING(uid) LEFT JOIN verified_email USING(uid)""").fetchone()
        online = q("SELECT count(DISTINCT uid) FROM sessions WHERE expires>?",now).fetchone()[0]
        files = q("SELECT count(*) FROM documents WHERE expires>?",now).fetchone()[0]
        rows = q("SELECT day,kind,total FROM daily_activity WHERE day>=?",day-(days-1)*86400).fetchall()
        history = {day-i*86400: dict(uploads=0,analyses=0,demos=0,signups=0) for i in reversed(range(days))}
        for date,kind,total in rows:
            if date in history:
                history[date][kind]=total
        audit = q("""SELECT e.stamp,a.name,t.name,e.action,e.actor,e.target FROM admin_events e
                     LEFT JOIN members a ON a.uid=e.actor LEFT JOIN members t ON t.uid=e.target
                     ORDER BY e.stamp DESC LIMIT 20""").fetchall()
        events = [dict(stamp=stamp,actor="Operator" if actor_id=="operator" else a or "Deleted user",
                       target="Site" if target_id=="site" else t or "Deleted user",action=action)
                  for stamp,a,t,action,actor_id,target_id in audit]
        used = q("SELECT used FROM usage_counts WHERE bucket=?",f"site:analyses:{day+86400}").fetchone()
        activity = dict(q("SELECT kind,count(*) FROM security_events WHERE stamp>=? GROUP BY kind",
                          (now-86400)*1000).fetchall())
        active_2fa=q("SELECT count(*) FROM factors WHERE enabled=1").fetchone()[0]
        safety=dict(enrolled=active_2fa, successful=sum(v for k,v in activity.items() if k.startswith("Signed in")),
                    denied=activity.get("Sign-in denied",0), failed_codes=activity.get("Failed second factor",0))
        safety.update(unusual=sum(v for k,v in activity.items() if k.startswith("Unusual sign-in")),
                      lockouts=activity.get("Temporary sign-in lock",0),
                      failed_alerts=q("SELECT count(*) FROM alert_queue WHERE attempts>=5 AND due<=?",now).fetchone()[0])
        return dict(security=safety,users=totals[0],suspended=totals[1],verified=totals[2],signed_in=online,
                    documents=files, site_used=used[0] if used else 0,events=events,
                    limits=dict(zip(("uploads","analyses","site_limit"),defaults(q,db))),
                    history=[dict(day=d,**counts) for d,counts in history.items()])


def members(db, actor, search, page):
    end=(int(time())//86400+1)*86400
    with db.transaction() as q:
        authorize(q,actor)
        base=defaults(q,db)
        rows=q("""SELECT m.uid,m.name,p.administrator,p.suspended,v.uid,
                  c.uploads,c.analyses,u.used,g.used FROM members m
                  LEFT JOIN access_policy p ON m.uid=p.uid
                  LEFT JOIN verified_email v ON v.uid=m.uid
                  LEFT JOIN quota_policy c ON c.subject=m.uid
                  LEFT JOIN usage_counts u ON u.bucket=m.uid || ?
                  LEFT JOIN usage_counts g ON g.bucket=m.uid || ?
                  WHERE m.name LIKE ? ESCAPE '!' ORDER BY m.name LIMIT 21 OFFSET ?""",
               f":uploads:{end}", f":analyses:{end}", "%"+search.lower().replace("_","!_")+"%", (page-1)*20).fetchall()
        subjects = [alerts.subject(row[1]) for row in rows]
        marks = ",".join("?" for _ in subjects)
        locks = dict(q(f"SELECT subject,locked_until FROM login_guard WHERE locked_until>? AND subject IN ({marks})",
                       int(time()), *subjects).fetchall()) if subjects else {}
        return dict(more=len(rows)>20, users=[
            dict(id=uid,username=name,locked_until=locks.get(alerts.subject(name)),admin=bool(role),suspended=bool(blocked),verified=bool(verified),
                 custom=up is not None,uploads=up if up is not None else base[0],
                 analyses=ai if ai is not None else base[1],uploads_used=u or 0,analyses_used=g or 0)
            for uid,name,role,blocked,verified,up,ai,u,g in rows[:20]])


def change(db,actor,target,action,values=None):
    with db.transaction(True) as q:
        authorize(q, actor)
        if target!="site":
            if not q("SELECT uid FROM members WHERE uid=?",target).fetchone():
                raise HTTPException(404)
            if target==actor or admin(q,target):
                raise HTTPException(403)
        if action in ("suspend","reactivate"):
            if not q("""INSERT INTO access_policy(uid,suspended) VALUES (?,?)
                        ON CONFLICT(uid) DO UPDATE SET suspended=excluded.suspended
                        WHERE access_policy.administrator=0""",target,int(action=="suspend")).rowcount:
                raise HTTPException(403)
        elif action=="unlock":
            from .security import log
            name=q("SELECT name FROM members WHERE uid=?",target).fetchone()[0]
            if not q("DELETE FROM login_guard WHERE subject=? AND locked_until>?",
                     alerts.subject(name),int(time())).rowcount:
                raise HTTPException(404)
            log(q,target,"Sign-in lock removed by administrator")
        elif action=="limits":
            q("""INSERT INTO quota_policy VALUES (?,?,?,?) ON CONFLICT(subject) DO UPDATE SET
                 uploads=excluded.uploads,analyses=excluded.analyses,site_limit=excluded.site_limit""",
              target,values.uploads,values.analyses,getattr(values,"site_limit",None))
            action=f"Daily limits · {values.uploads} uploads, {values.analyses} AI"
            if target=="site":
                action+=f", {values.site_limit} site AI"
        elif action=="inherit":
            q("DELETE FROM quota_policy WHERE subject=?",target)
        elif action=="reset":
            end=(int(time())//86400+1)*86400
            q("DELETE FROM usage_counts WHERE bucket IN (?,?)",f"{target}:uploads:{end}",f"{target}:analyses:{end}")
        elif action!="logout":
            raise HTTPException(422)
        if action in ("logout","suspend"):
            from .security import log
            q("DELETE FROM trusted_browsers WHERE uid=?",target)
            q("DELETE FROM sessions WHERE uid=?",target)
            log(q,target,"Administrator ended sessions · "+action)
        event(q,actor,target,action)
        return {"updated":True}
