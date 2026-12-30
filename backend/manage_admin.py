"""Grant or remove a verified account's role from a trusted terminal only."""
import argparse
from .config import load_settings
from .services.accounts import Database
from .services.admin import set_role


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["grant","revoke"])
    parser.add_argument("username")
    args=parser.parse_args()
    cfg=load_settings()
    cfg.UPLOAD_DIR.mkdir(mode=0o700, parents=True,exist_ok=True)
    db=Database(cfg)
    db.init()
    email=input("Verified email for this account: ").strip()
    try:
        set_role(db,args.username,email,args.action=="grant")
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("Role updated. Sign in again to continue.")


if __name__=="__main__":
    main()
