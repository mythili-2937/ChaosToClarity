# ChaosToClarity · Security monitoring edition
From Information Overload to Informed Decisions.

Code Solstice '26 · NSUT · Decode the Boring

## One-time setup on Windows

1. Install Python 3.11+ and VS Code with Microsoft's Python and Python Debugger extensions.
2. Extract the archive. Use File → Open Folder to open ChaosToClarity directly. The Explorer should show .vscode and backend at the top level.
3. In Terminal → New Terminal run the following commands. Activation is optional.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

If the Python launcher is missing, replace py -3 with python. Check that your selected version is at least 3.11. After creating .venv you may replace the pip command with Terminal → Run Task → Install dependencies.

4. Press Ctrl+Shift+P → Python: Select Interpreter and select .venv/Scripts/python.exe.
5. Press F5 and choose ChaosToClarity • FastAPI. Open http://127.0.0.1:8000/ once Uvicorn starts. Try /docs or /api/v1/health. Set a breakpoint in backend/routes/health.py and refresh the home page. Stop with Shift+F5 before restarting.

For macOS/Linux use python3 -m venv .venv and .venv/bin/python in place of the Windows executable for pip, tests and interpreter selection.


## Account setup

Open **Account → Create an account** and request an email verification link. With SMTP_HOST blank, F5 writes the link to **uploads/mail-preview**. Open the newest verification file in VS Code and Ctrl+click its URL. Choose a username and a unique password with at least 12 characters. Save it in a password manager. Sign in on other devices using the same server. Account shows your daily allowance and all unexpired documents. Deleting your account requires your password and removes your documents and sessions.

Use **Forgot password?** to get a reset link. Existing users should sign in and select **Verify a recovery email**. Read [email setup and account migration](docs/EMAIL.md) before moving an existing database or enabling SMTP.

F5 defaults to SQLite in uploads/accounts.sqlite3. Keep that directory private. For multiple application servers, share a PostgreSQL database as described in [Production](docs/PRODUCTION.md). The previous team password is obsolete. Keep your Gemini model and API key in a private .env for live analysis.

## Two-factor authentication

Open **Account → Account security** to pair an authenticator, change your password, view login activity and revoke sessions. Save your ten recovery codes. See [security setup and recovery](docs/SECURITY.md). F5 creates uploads/.mfa-key locally when you enroll. Preserve it alongside the private database on upgrades. Production requires a shared MFA_KEY and enrolled administrators.

## Admin dashboard

Create a verified account first. In VS Code choose **Terminal → Run Task → Manage administrator access**, select **grant**, enter the username and confirm its verified email in the terminal. Sign in again and open **Account → Admin dashboard**. No default administrator is created. See [administrator guide](docs/ADMIN.md) for user management, shared daily limits, usage charts, audit retention and role revocation.

## Three-minute demonstration

After signing in, open http://127.0.0.1:8000/ and select **Try Demo**. The three fictional notices run without a Gemini key, Tesseract, an external database or external API calls. The PDFs are bundled in sample_documents. No uploaded file is substituted with a demo.

1. Select the scholarship. Enter 6 for CGPA and 150000 for annual household income. Open the analysis. Check the grade gap and source on page 1.
2. Choose What if? and try 9 as a hypothetical grade. The simulated result changes. The original result and personal report still use 6. Reset the comparison. Only provide truthful information in real applications.
3. Review the restriction, complete one action and download the A4 PDF. Downloads contain personal data. Store them privately.
4. Use Manage document → Delete document, then Home → Try Demo to switch. The welfare scheme has unresolved payment timing. The internship has an expired deadline.

## Advanced setup

For macOS or Linux with Python 3.11 or later, from the extracted project root run

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

ReportLab 4 is the new report dependency. The Google Gen AI SDK now requires 1.75 or later within 1.x. Keep GEMINI_MODEL in .env, initially gemini-3.5-flash-lite in the example. Model availability depends on the account. Only live analysis requires a key and explicit consent.

### Optional English PDF OCR

Windows PowerShell with WinGet

```powershell
winget install --id UB-Mannheim.TesseractOCR -e
tesseract --version
tesseract --list-langs
```

Restart VS Code after installation. If Tesseract is outside PATH, set TESSERACT_CMD=C:/Program Files/Tesseract-OCR/tesseract.exe in the project .env using the actual installation path. Confirm eng is installed. On Debian or Ubuntu install with the following command.

```bash
sudo apt-get update && sudo apt-get install -y tesseract-ocr tesseract-ocr-eng
```

Native text is preferred. Review OCR transcriptions against original pages, especially names, amounts and dates. Blank pages, OCR failures and partial extraction appear in warnings. If the whole document is unreadable, choose a better copy. Use local OCR only on trusted samples.

### Public server setup

See [the release guide](docs/PRODUCTION.md) for Docker, Render, credentials, limits and rollback. Keep APP_ENV=development for local F5. Production requires HTTPS, a shared PostgreSQL database and Gemini credentials.

## Terminal alternatives

From the project root on Windows run one command at a time.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Stop any other server using port 8000 before F5. If imports fail, rerun the install task in the extracted project. Use HTTP to open pages so the JavaScript modules and API share an origin.

Startup and local extraction require no key. To override settings copy .env.example to .env. Running python -m backend.main with the virtual environment uses APP_HOST and APP_PORT. F5 pins the requested local address. Keep uploads outside frontend.

## What's usable

The landing page and upload interface include local fonts and Lucide icons. Swagger assets and live Gemini analysis require internet access.

See [overview](docs/PROJECT_OVERVIEW.md), [API contracts](docs/API_DESIGN.md), [architecture](docs/ARCHITECTURE.md), [design](docs/UI_DESIGN_SYSTEM.md), [plan](docs/DEVELOPMENT_PLAN.md), [testing](docs/TEST_RESULTS.md), [contributions](docs/CONTRIBUTIONS.md) and [disclosures](docs/AI_DISCLOSURE.md).

## B1 configuration

Process environment variables take precedence over the project .env file, followed by defaults in backend/config.py. Restart after changes. Use a port from 1 through 65535 and positive integer limits for upload size and retention. Startup creates the configured uploads directory, so the extracted project should be writable. Use the default uploads folder to keep future files ignored by Git. 

## B2 · Try a document

After F5 open http://127.0.0.1:8000/upload.html and choose a public or synthetic PDF or DOCX. Drag one file into the drop zone or browse for it. Check its filename, type and size, then select Upload & extract. Check the character count and any warnings, open the original, then delete it. A DOCX downloads for viewing in a compatible editor. Swagger at /docs also supports upload, preview and deletion in the same browser.

Extracted text stays on the server for future analysis. The API returns metadata only. PyMuPDF reads selectable text by page. python-docx reads body and table paragraphs in document order. DOCX headers, footers and image text are outside this release. PDF scans use optional English OCR. Encrypted PDFs and files with no readable text are rejected. Layout and reading order can vary.

Documents are private to the signed-in account and expire after 60 minutes locally. Database cleanup runs every 30 seconds. Signing out revokes the current session while leaving files available until deletion or expiry. Local SQLite persists across F5 restarts. Multipart processing may use temporary system files.

## B3 and B4 · Analyse and check eligibility

1. Get a Gemini API key from https://aistudio.google.com/apikey. In the project root copy .env.example to .env once (PowerShell command below). Skip copying if you already have .env.

   ```powershell
   Copy-Item .env.example .env
   ```

2. Edit .env privately. Set GEMINI_API_KEY to your key and GEMINI_MODEL to an available model supporting structured JSON, for example gemini-3.5-flash-lite if offered in your account. Never commit .env. Restart with Shift+F5 then F5.
3. Go to http://127.0.0.1:8000/upload.html and extract a public or synthetic notice. Review permission and provider data terms before ticking consent. Analyse with Gemini sends extracted text to Google and can consume quota. Use only documents you can share.
4. Compare the generated summary and requirements with the original. Matching quotations establish text presence only. They do not guarantee the model interpreted a rule correctly or found every condition.
5. Answer the generated questions on the profile page. Use the displayed units. Leave unknown answers blank. Check eligibility as often as needed. Profile answers go to the local Python server only. A result is not an official determination.
6. Delete the document to clear its local analysis. This does not delete any data already processed by Google.

Analysis accepts up to 200,000 cleaned characters. Reupload to request fresh analysis. A 503 can indicate missing settings, unavailable model, quota, timeout or invalid model output. A 409 means analysis is pending or required. No synthetic results are substituted. Open the profile and dashboard through the upload flow to retain your active review.

## B5 and B6 · Evidence, actions and tests

On the dashboard, inspect the conditions, dates and document checklist. Follow a page link to open the original PDF or download the DOCX. Choose Edit answers and then View my analysis to recalculate the priority list from current answers. Checkbox progress lasts until you recheck, reload or delete the file.

English cue matching can miss unusual phrases, wrapped lines and conditions elsewhere in the document. Verify all requirements and dates with the issuer. Time zones and times of day are not interpreted. A confirmed text match does not validate a model's interpretation.

Use Terminal → Run Task → Run backend tests after installation. Tests use generated documents and simulated Gemini responses. No real key is needed. Open /docs for Swagger or import [the OpenAPI file](docs/openapi.json). See [API examples](docs/API_DESIGN.md) for a session-aware workflow.

## F1 and F2

Start at http://127.0.0.1:8000/ and select Get started. The file selector supports keyboard access and drag and drop. Use the × button to replace a selection before uploading. The browser reads the file limit from FastAPI. The default is 10 MiB. Transfer progress is followed by an indeterminate extraction phase. After extraction use Open original to check the file. Delete it to start over. Continue on the same page for optional Gemini analysis.

## F3 and F4 · Profile and dashboard

Start on the upload page. After Gemini analysis, the app opens /profile.html and generates questions from the returned schema. Follow Check source to see a quotation. Answer what you know, then choose View my analysis. Missing answers can leave requirements unresolved.

On /dashboard.html, filter the breakdown by Met, Gap or Check. Counts include optional criteria. Only mandatory rules decide the overall result. Check the document summary, conditions, deadlines, actions and supporting documents. Edit answers recalculates both results and clears the checklists on resubmission. Manage document lets you delete the original or return to the profile.

The review uses in-memory navigation. Reloading recovers the document and cached analysis in the same tab, while clearing answers, personalised results and checklist ticks. Neither browser storage nor URL parameters hold your answers. Clearing the page does not delete the server copy. Delete it explicitly or wait for expiry.

## F5 · Evidence viewer and action blueprint

From Your analysis, choose Evidence viewer or expand Check source below a rule and choose its page or paragraph. The viewer highlights the first matching span of verified text. Use Previous and Next for context, Return to citation to jump back, or choose a reference from the selector. A matching quote confirms the wording only. Close with Escape or Close.

Original layout uses the browser PDF viewer. If the browser downloads PDFs or cannot display them inline, choose Highlighted text or Open PDF. DOCX shows extracted paragraphs, including table text, and a download link for original formatting.

Action blueprint jumps to prioritised tasks. Filter by To do, Done or High priority. The supporting document checklist is independent. Download plan creates a UTF-8 text file with progress, deadlines and source references. Keep the exported copy private. Deleting the server document does not remove downloads.

## F6 · Optional browser tests

These tests are separate from the standard F5 setup. From the project root on Windows run

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m tests.frontend_checks
```

After installing Playwright and Chromium you can also select Terminal → Run Task → Run frontend checks. The test starts a temporary server on a free loopback port and simulates Gemini. No key or user documents are needed. CTC_CHROMIUM can point to an existing Chromium executable. Set CTC_SCREENSHOTS to an existing folder to capture synthetic fixtures. Use the backend test task separately.

## C2 and C3 · Integrated workflow

- Launch FastAPI with F5. For local extraction, choose a public PDF or DOCX. When Gemini is unconfigured the upload page explains how to enable it. Preview and deletion remain available.
- For live analysis, configure the key and model before uploading. Restarting preserves unexpired records when the same database is mounted. Confirm consent on the upload page, review the profile questions and select View my analysis.
- The browser stores only an opaque file identifier in tab session storage. The backend checks a separate HttpOnly session cookie on each document operation. A refresh can reopen the cached analysis without another Gemini call. Re-enter answers to regenerate results. If tab storage is disabled, keep the page open.
- If the connection fails during profile submission, retry without retyping the answers. If the file expires, upload it again. Use Manage document → Delete document before replacing it.
- The optional frontend checks above exercise the real local server and Gemini SDK with simulated provider HTTP responses. No live Gemini quota is used. Run both test tasks after changes to the API or screen flow.

### Verify Gemini after upgrading

Keep your existing private .env in the project root. Run
`python verify_gemini.py` with the project environment. This uses a new synthetic PDF,
requires explicit YES, and sends one live request with retries disabled. It never
selects a demo. No key is included in this archive.

Provider failures log only categorical diagnostics and payload byte count.
AI_SCHEMA and AI_SIZE identify provider rejection patterns. AI_REQUEST covers
unclassified rejections. AI_VALIDATION means local Draft validation failed after
a response. AI_BUILD indicates local processing failed. Share only these codes,
HTTP status and stage when troubleshooting.

The provider schema matches the pre-upgrade Draft exactly. The 100-rule limit
remains enforced locally. Input uses cleaned numbered sources with a 200,000
character limit and 2,000,000 byte serialized source limit.

In VS Code use Tasks → Run Task → Verify live Gemini with sample PDF. With consent it checks one synthetic upload, a verified minimum CGPA rule, risk output, two eligibility decisions and action plans. Your private .env must contain GEMINI_API_KEY and GEMINI_MODEL=gemini-3.5-flash-lite or set both as environment variables.

## Login protection

Open Account → Account security to review unusual activity and end unfamiliar sessions. Five failed attempts in ten minutes trigger a 15-minute sign-in lock. Verified accounts get security alerts. Default local development writes private previews to `uploads/mail-preview`. Configure SMTP for delivery. See [security settings and recovery](docs/SECURITY.md).

Before upgrading, stop the previous server and back up the database, private uploads and keys. Keep the same .env, database, upload directory and MFA encryption key. Never overwrite your private data with an empty installation. Start the new server to create the additional tables.

## Trusted devices and sessions

Under Account → Account security, choose **Trust this browser** on a private device. Review last activity, forget a browser, sign out remotely or search the 30-day security audit log and save a page as JSON. A trusted browser still requires normal authentication. Defaults are five sessions, one hour of inactivity and a 12-hour maximum lifetime. See [security guide](docs/SECURITY.md).

## Security monitoring

Register and verify a local account, then use the project terminal to grant administrator access.

```powershell
.\.venv\Scripts\python.exe -m backend.manage_admin grant YOUR_USERNAME
```

Enter its verified email when prompted. Sign in again and open /admin.html. The security monitor refreshes every five seconds while visible. Use **Verify audit log** for an immediate integrity check. Keep uploads/.audit-key private and backed up alongside your other private configuration. Read the [deployment checklist](docs/PRODUCTION.md) and [audit guide](docs/AUDIT.md) before upgrading a shared database.
