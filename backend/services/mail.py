"""Transactional mail. Local previews stay outside the static site."""
import logging
import smtplib
import ssl
from tempfile import NamedTemporaryFile
from time import time

log = logging.getLogger(__name__)


def deliver(settings, recipient, purpose, token, username=None):
    from email.message import EmailMessage
    title = {"verify": "Complete your registration", "reset": "Reset your password",
             "link": "Confirm your recovery email"}[purpose]
    origin = settings.PUBLIC_ORIGIN or f"http://127.0.0.1:{settings.APP_PORT}"
    url = f"{origin}/account.html#{purpose}={token}"
    minutes = 15 if purpose == "reset" else 30
    note = f"Username: {username}\n" if username else ""
    if purpose == "link":
        note += "Only continue if this is your own account.\n"
    msg = EmailMessage()
    msg["Subject"] = "ChaosToClarity | " + title
    msg["From"] = settings.SMTP_FROM or "preview@localhost"
    msg["To"] = recipient
    msg.set_content(f"{title}\n{note}\n{url}\n\nThis single-use link expires in {minutes} minutes. "
                    "If you did not request this, ignore this email. Never share the link.\n")
    send(settings, msg, purpose)


def send(settings, msg, purpose):
    key=settings.RESEND_API_KEY.get_secret_value().strip()
    if key:
        import httpx
        response=httpx.post("https://api.resend.com/emails",
            headers={"Authorization":"Bearer "+key},
            json={"from":str(msg["From"]),"to":[str(msg["To"])],
                  "subject":str(msg["Subject"]),"text":msg.get_content()},timeout=12)
        response.raise_for_status()
        return
    if not settings.SMTP_HOST:
        if settings.APP_ENV != "development":
            raise RuntimeError("SMTP required")
        folder = settings.UPLOAD_DIR / "mail-preview"
        folder.mkdir(mode=0o700, exist_ok=True)
        with NamedTemporaryFile(dir=folder, prefix=f"{int(time())}-{purpose}-", suffix=".txt",
                                delete=False, mode="w", encoding="utf-8") as f:
            f.write(msg.get_content())
        return
    tls = ssl.create_default_context()
    if settings.SMTP_PORT == 465:
        client = smtplib.SMTP_SSL(settings.SMTP_HOST, 465, timeout=12, context=tls)
    else:
        client = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12)
    with client:
        if settings.SMTP_PORT != 465:
            client.starttls(context=tls)
        client.login(settings.SMTP_USER, settings.SMTP_PASSWORD.get_secret_value())
        client.send_message(msg)


def dispatch(db, email, purpose, uid):
    try:
        result = db.issue(email, purpose, uid)
        if result:
            deliver(db.settings, email, purpose, *result)
    except Exception:
        log.error("Account email delivery failed. Check mail service and database availability.")
