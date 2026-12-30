"""Read-only audit verification for scheduled jobs and deployment gates."""
import argparse
import json
from pathlib import Path

from .config import load_settings
from .services.accounts import Database
from .services.integrity import key, verify


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint",type=Path,help="Compare with a prior trusted JSON report")
    args=parser.parse_args()
    cfg=load_settings()
    db=Database(cfg)
    db.audit_key=key(cfg)
    with db.transaction() as q:
        q("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY" if db.url else "BEGIN")
        report=verify(q)
        if report["valid"]:
            report["tag"]=q("SELECT tag FROM audit_head WHERE singleton=1").fetchone()[0]
            if args.checkpoint:
                previous=json.loads(args.checkpoint.read_text(encoding="utf-8-sig"))
                n=previous["checked"]
                row=q("SELECT tag FROM audit_links WHERE seq=?",n).fetchone()
                report["valid"]=bool(previous["valid"] and ((n==0 and previous["tag"]=="") or
                                     (row and row[0]==previous["tag"])))
    print(json.dumps(report))
    if not report["valid"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
