"""Run with python -m tests.frontend_checks after installing Playwright and Chromium."""
from io import BytesIO
from pathlib import Path
import os
import json
import httpx
import socket
import tempfile
from threading import Thread
import time
from unittest.mock import patch

from docx import Document
import pymupdf
import uvicorn
from playwright.sync_api import sync_playwright, expect

from backend.config import Settings
from backend.main import create_app
from tests.test_analysis import draft

SIZES = [(320, 700), (390, 844), (768, 1024), (844, 390), (1024, 768), (1440, 960)]
TEXT = ["Scholarship notice\nMinimum score 7\nSubmit a transcript.",
        "Deadline 2030-08-01\nOnly if enrolled."]


def sample(kind):
    if kind == "pdf":
        with pymupdf.open() as doc:
            for text in TEXT:
                doc.new_page().insert_text((60, 80), text)
            return doc.tobytes()
    file = BytesIO()
    doc = Document()
    for text in TEXT:
        doc.add_paragraph(text)
    doc.save(file)
    return file.getvalue()


def simulate_http(client, request, **kwargs):
    # Browser traffic uses Chromium. Intercept the SDK at its HTTP transport only.
    assert request.url.path.endswith(":generateContent")
    payload = json.loads(request.content)
    assert "Minimum score 7" in str(payload["contents"])
    data = draft()
    data.update(title="Student scholarship", summary="Review the score, transcript and deadline.")
    return httpx.Response(200, request=request, json={"candidates": [{
        "content": {"role": "model", "parts": [{"text": json.dumps(data)}]},
        "finishReason": "STOP",
    }]})


def widths(page, name):
    for w, h in SIZES:
        page.set_viewport_size({"width": w, "height": h})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, w)
        assert page.evaluate("""[...document.querySelectorAll('dialog[open]')].every(
            d => d.scrollWidth <= d.clientWidth)"""), ("viewer", w)
    if os.getenv("CTC_SCREENSHOTS"):
        page.screenshot(path=str(Path(os.environ["CTC_SCREENSHOTS"]) / (name + ".png")), full_page=True)


def run(page, url, kind):
    page.goto(url)
    page.wait_for_selector('[data-state="ok"]')
    widths(page, "landing")
    page.get_by_text("Get started", exact=True).click()
    widths(page, "upload")
    expect(page.locator("#source")).to_be_enabled(timeout=15000)
    page.set_input_files("#source", {"name": "bad.txt", "mimeType": "text/plain", "buffer": b"bad"})
    expect(page.locator("#feedback")).to_contain_text("PDF")
    page.set_input_files("#source", {"name": "sample." + kind, "mimeType": "application/octet-stream",
                                     "buffer": sample(kind)})
    page.click("#send")
    expect(page.locator("#consent")).to_be_visible()
    page.reload()
    expect(page.locator("#feedback")).to_contain_text("sample." + kind)
    page.check("#consent input")
    page.click("#consent button")
    page.wait_for_url("**/profile.html")
    widths(page, "profile")
    page.fill("#review input[type=number]", "6")
    page.get_by_text("View my analysis →").click()
    page.wait_for_url("**/dashboard.html")
    expect(page.locator(".overview")).to_contain_text("Eligibility gap detected")
    widths(page, "dashboard")
    page.get_by_role("button", name="Evidence viewer").click()
    expect(page.locator("dialog mark")).to_have_text("Minimum score 7")
    widths(page, "viewer-" + kind)
    if kind == "docx":
        page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("button", name="Next", exact=True).click()
    expect(page.locator(".source-page")).to_contain_text("Deadline")
    page.get_by_text("Return to citation").click()
    expect(page.locator("dialog mark")).to_have_text("Minimum score 7")
    page.select_option("#citation", index=1)
    expect(page.locator("dialog mark")).to_contain_text("transcript")
    if kind == "pdf":
        page.get_by_text("Original layout").click()
        expect(page.locator("dialog iframe")).to_have_attribute("title", "Original PDF page 1")
        page.get_by_text("Highlighted text").click()
    else:
        expect(page.locator("dialog a")).to_contain_text("Download DOCX")
    page.keyboard.press("Escape")
    expect(page.locator("dialog")).to_have_count(0)
    page.locator("#blueprint summary").first.click()
    page.locator("#blueprint blockquote button").first.click()
    expect(page.locator("dialog mark")).to_be_visible()
    page.get_by_role("button", name="Close ×").click()
    page.locator("#blueprint input").first.check()
    page.locator("#blueprint").get_by_text("Done", exact=True).click()
    expect(page.locator("#blueprint .entry:visible")).to_have_count(1)
    with page.expect_download() as download:
        page.get_by_text("Download plan ↓").click()
    text = download.value.path().read_text(encoding="utf-8")
    assert "[x]" in text and "2030-08-01" in text and "transcript" in text
    assert page.evaluate("localStorage.length === 0 && sessionStorage.length === 1")
    assert page.evaluate("sessionStorage.getItem('ctc.active').startsWith('doc_')")
    page.reload()
    expect(page.locator("#review input[type=number]")).to_have_value("")
    page.get_by_text("View my analysis →").click()
    expect(page.locator(".overview")).to_contain_text("Needs verification")
    page.get_by_text("Edit answers").click()
    page.fill("#review input[type=number]", "8")
    page.get_by_text("View my analysis →").click()
    expect(page.locator(".overview")).to_contain_text("Extracted requirements met")
    expect(page.locator(".tick input:checked")).to_have_count(0)
    page.get_by_text("Manage document").click()
    page.click("#remove")
    expect(page.locator("#drop")).to_be_visible()
    assert page.evaluate("localStorage.length + sessionStorage.length") == 0
    print(kind, "passed")


def recovery(page, url, app):
    page.route("**/api/v1/config", lambda route: route.abort(), times=1)
    page.goto(url + "upload.html")
    page.get_by_text("Retry connection").click()
    expect(page.locator("#max-file")).to_have_text("1 MB")
    page.set_input_files("#source", {"name": "large.pdf", "mimeType": "application/pdf",
                                     "buffer": bytes(1024**2 + 1)})
    expect(page.locator("#feedback")).to_contain_text("1 MB")
    page.set_input_files("#source", {"name": "test.pdf", "mimeType": "application/pdf",
                                     "buffer": sample("pdf")})
    page.click("#send")
    page.check("#consent input")
    page.route("**/api/v1/documents/analyze", lambda route: route.fulfill(
        status=503, json={"error": {"message": "Temporarily unavailable"}}), times=1)
    page.click("#consent button")
    expect(page.locator("#feedback")).to_have_text("Temporarily unavailable")
    page.click("#consent button")
    page.wait_for_url("**/profile.html")
    page.fill("#review input[type=number]", "7")
    page.route("**/api/v1/action-plan/generate", lambda route: route.abort(), times=1)
    page.get_by_text("View my analysis →").click()
    expect(page.locator("#review [role=alert]")).to_contain_text("Connection lost")
    expect(page.locator("#review input[type=number]")).to_have_value("7")
    page.get_by_text("View my analysis →").click()
    expect(page.locator(".overview")).to_contain_text("Extracted requirements met")
    page.get_by_text("Edit answers").click()
    key = page.evaluate("sessionStorage.getItem('ctc.active')")
    with app.state.documents.transaction(True) as q:
        q("UPDATE documents SET expires=0 WHERE id=?",key)
    page.get_by_text("View my analysis →").click()
    expect(page.locator("#feedback")).to_contain_text("session ended")
    expect(page.locator("#drop")).to_be_visible()
    assert page.evaluate("sessionStorage.length") == 0
    print("recovery passed")


def local_only(page, url, app):
    app.state.settings = app.state.settings.model_copy(update={"GEMINI_MODEL": ""})
    page.goto(url + "upload.html")
    expect(page.locator("#drop")).to_be_visible()
    page.set_input_files("#source", {"name": "local.pdf", "mimeType": "application/pdf",
                                     "buffer": sample("pdf")})
    page.click("#send")
    expect(page.locator("#setup")).to_contain_text("GEMINI_API_KEY")
    expect(page.locator("#consent")).to_be_hidden()
    expect(page.locator("#feedback")).to_contain_text("characters extracted")
    page.click("#remove")
    expect(page.locator("#drop")).to_be_visible()
    print("local-only passed")


def demo_checks(page, url):
    for kind in ("scholarship", "welfare", "internship"):
        page.goto(url)
        page.get_by_role("button", name="Try Demo").click()
        page.locator(f'a[href$="demo-{kind}"]').click()
        page.wait_for_url("**/profile.html")
        expect(page.locator(".demo-flag")).to_contain_text("Pre-analysed")
        if kind == "scholarship":
            page.fill("#answer-Q_001", "6")
            page.fill("#answer-Q_002", "150000")
        page.get_by_text("View my analysis →").click()
        page.wait_for_url("**/dashboard.html")
        expect(page.locator(".severity").first).to_be_visible()
        if kind == "scholarship":
            widths(page, "demo")
            page.fill("#sim-Q_001", "9")
            expect(page.locator(".sim-summary")).to_contain_text("Simulated · meets extracted requirements")
            expect(page.locator(".overview")).to_contain_text("Eligibility gap detected")
        with page.expect_download() as download:
            page.get_by_text("Download Report", exact=True).click()
        with pymupdf.open(stream=download.value.path().read_bytes(), filetype="pdf") as pdf:
            text = " ".join(p.get_text() for p in pdf)
            assert "DEMO" in text
            if kind == "scholarship":
                assert "Your answer: 6" in text and "Your answer: 9" not in text
        if kind == "scholarship":
            page.get_by_text("Reset simulation").click()
            expect(page.locator("#sim-Q_001")).to_have_value("6")
        page.get_by_text("Manage document").click()
        page.click("#remove")
        expect(page.locator("#drop")).to_be_visible()
        print(kind, "offline demo passed")


def admin_checks(page, url, db):
    from backend.services.admin import set_role
    page.goto(url+"admin.html")
    expect(page.locator("#notice")).to_contain_text("administrator account")
    expect(page.locator("#panel")).to_be_hidden()
    token,_ = db.issue("sample@example.org","verify")
    db.authenticate("sample_user","temporary-sample-only",True,"browser",token)
    set_role(db,"browsercheck","browser@example.org",True)
    page.goto(url+"account.html")
    page.fill("#credentials input[name=username]", "browsercheck")
    page.fill("#credentials input[name=password]", "replacement-test-only")
    page.click("#submit")
    page.click("#admin-link")
    page.wait_for_selector("#members .member")
    expect(page.locator("#seal")).to_contain_text("Audit verified",timeout=15000)
    page.click("#pause")
    expect(page.locator("#pause")).to_contain_text("Resume")
    page.click("#pause")
    widths(page,"admin")
    page.select_option("#range","30")
    expect(page.locator("#days tr")).to_have_count(30)
    page.fill("#term","sample_user")
    page.click("#search button")
    expect(page.locator("#members .member")).to_have_count(1)
    page.get_by_role("button",name="Manage",exact=True).click()
    widths(page,"admin-edit")
    page.fill("#limits input[name=uploads]","4")
    page.click("#limits button")
    expect(page.locator("#members")).to_contain_text("0 / 4")
    page.on("dialog",lambda dialog:dialog.accept())
    page.click("#members button")
    page.get_by_role("button",name="Suspend",exact=True).click()
    expect(page.locator("#members")).to_contain_text("Suspended")
    page.click("#members button")
    page.get_by_role("button",name="Reactivate",exact=True).click()
    expect(page.locator("#members")).to_contain_text("Active")
    print("admin access, trends, quotas and status passed")


def security_checks(page, url):
    import pyotp
    page.goto(url+"account.html")
    page.click("#security-link")
    page.click("#trust")
    page.fill("#change input[name=password]", "replacement-test-only")
    page.click("#submit")
    expect(page.locator("#browsers")).to_contain_text("This browser")
    page.fill("#term","Browser")
    page.click("#filter button")
    expect(page.locator("#events")).to_contain_text("Browser trusted")
    page.click("#setup")
    page.fill("#change input[name=password]", "replacement-test-only")
    page.click("#submit")
    page.wait_for_selector("#seed")
    assert page.locator("#qr").evaluate("img=>img.complete && img.naturalWidth>0")
    secret=page.locator("#seed").text_content()
    page.fill("#change input[name=code]",pyotp.TOTP(secret).now())
    page.click("#submit")
    page.wait_for_selector("#codes code")
    assert page.locator("#codes code").count()==10
    recovery=page.locator("#codes code").first.text_content()
    page.click("#done")
    expect(page.locator("#factor")).to_have_text("Enabled")
    page.goto(url+"account.html")
    page.click("#logout")
    page.fill("#credentials input[name=username]", "browsercheck")
    page.fill("#credentials input[name=password]", "replacement-test-only")
    page.click("#submit")
    page.fill("#credentials input[name=code]",recovery)
    page.click("#submit")
    page.click("#security-link")
    expect(page.locator("#events")).to_contain_text("Recovery code")
    expect(page.locator("#description")).to_contain_text("9 recovery")
    widths(page,"security")
    expect(page.locator("#unusual")).to_contain_text("recovery code used")
    page.click("#reload")
    expect(page.locator("#delivery")).to_contain_text("Local mode")
    page.goto(url+"account.html")
    page.click("#logout")
    page.fill("#credentials input[name=username]", "browsercheck")
    page.fill("#credentials input[name=password]", "incorrect-test-password")
    for _ in range(5):
        with page.expect_response("**/api/v1/account/login"):
            page.click("#submit")
    expect(page.locator("#heading")).to_have_text("Sign-in paused")
    page.click("#forgot")
    expect(page.locator("#submit")).to_have_text("Send reset link")
    print("authenticator enrollment, recovery, unusual login and lockout passed")


def main():
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock, patch.object(
            httpx.Client, "send", simulate_http), sync_playwright() as playwright:
        sock.bind(("127.0.0.1", 0))
        app = create_app(Settings(APP_PORT=sock.getsockname()[1], USER_REQUESTS_PER_MINUTE=500, REQUESTS_PER_MINUTE=600, UPLOAD_DIR=Path(folder), MAX_UPLOAD_SIZE_MB=1, GEMINI_MODEL="test", GEMINI_API_KEY="dummy"))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            browser = playwright.chromium.launch(executable_path=os.getenv("CTC_CHROMIUM"))
            page = browser.new_page(reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_default_timeout(8000)
            page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/account.html")
            def follow(kind):
                inbox=Path(folder)/"mail-preview"
                for _ in range(150):
                    paths=list(inbox.glob(f"*-{kind}-*.txt"))
                    if paths and paths[0].stat().st_size:
                        break
                    time.sleep(.05)
                link=next(line for line in paths[0].read_text().splitlines() if line.startswith("http"))
                page.goto(link)
                page.wait_for_selector("#credentials input[name=confirm]:visible")
                assert "#" not in page.url

            page.click("#switch")
            page.fill("#credentials input[name=email]", "browser@example.org")
            page.click("#submit")
            expect(page.locator("#submit")).to_have_text("Resend link")
            follow("verify")
            page.fill("#credentials input[name=username]", "browsercheck")
            page.fill("#credentials input[name=password]", "temporary-test-only")
            page.fill("#credentials input[name=confirm]", "temporary-test-only")
            page.click("#submit")
            page.wait_for_selector("#logout")
            widths(page, "account")
            page.click("#logout")
            page.click("#forgot")
            page.fill("#credentials input[name=email]", "browser@example.org")
            page.click("#submit")
            expect(page.locator("#submit")).to_have_text("Resend link")
            follow("reset")
            page.fill("#credentials input[name=password]", "replacement-test-only")
            page.fill("#credentials input[name=confirm]", "replacement-test-only")
            page.click("#submit")
            expect(page.locator("#intro")).to_contain_text("Password updated")
            page.fill("#credentials input[name=username]", "browsercheck")
            page.fill("#credentials input[name=password]", "replacement-test-only")
            page.click("#submit")
            page.wait_for_selector("#logout")
            print("email verification and reset passed", flush=True)
            for kind in ("pdf", "docx"):
                run(page, f"http://127.0.0.1:{sock.getsockname()[1]}/", kind)
            recovery(page, f"http://127.0.0.1:{sock.getsockname()[1]}/", app)
            local_only(page, f"http://127.0.0.1:{sock.getsockname()[1]}/", app)
            demo_checks(page, f"http://127.0.0.1:{sock.getsockname()[1]}/")
            admin_checks(page, f"http://127.0.0.1:{sock.getsockname()[1]}/", app.state.documents)
            security_checks(page,f"http://127.0.0.1:{sock.getsockname()[1]}/")
            assert not errors, errors
            browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
