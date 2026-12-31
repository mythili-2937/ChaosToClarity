# ChaosToClarity

**From Information Overload to Informed Decisions.**

A document-analysis and eligibility-review application with account
security, evidence-linked analysis, action planning, and optional
Gemini-powered interpretation.
**Live Project Link :** https://clarity-security-monitor-2840.onrender.com

> **Code Solstice '26 · NSUT · Decode the Boring**

------------------------------------------------------------------------

## Table of Contents

-   [Overview](#overview)
-   [Key Capabilities](#key-capabilities)
-   [Requirements](#requirements)
-   [Installation and Local Setup](#installation-and-local-setup)
-   [Configuration](#configuration)
-   [Account Setup](#account-setup)
-   [Two-Factor Authentication](#two-factor-authentication)
-   [Administrator Access](#administrator-access)
-   [Using the Application](#using-the-application)
    -   [Try the Demo](#try-the-demo)
    -   [Upload and Extract a Document](#upload-and-extract-a-document)
    -   [Analyse a Document and Check
        Eligibility](#analyse-a-document-and-check-eligibility)
    -   [Review Evidence and Build an Action
        Plan](#review-evidence-and-build-an-action-plan)
-   [Security and Data Handling](#security-and-data-handling)
-   [Optional PDF OCR](#optional-pdf-ocr)
-   [Testing](#testing)
-   [Running from the Terminal](#running-from-the-terminal)
-   [Troubleshooting](#troubleshooting)
-   [Production Deployment](#production-deployment)
-   [Project Documentation](#project-documentation)
-   [Important Limitations and
    Disclosures](#important-limitations-and-disclosures)

------------------------------------------------------------------------

## Overview

ChaosToClarity helps users turn lengthy notices and documents into
structured information that is easier to review. Users can upload PDF or
DOCX files, extract their text, optionally analyse the extracted content
with Google Gemini, answer generated profile questions, review
eligibility conditions, inspect supporting evidence, and create a
prioritised action plan.

The application supports local document extraction without an AI key.
Live Gemini analysis is optional and requires a configured API key and
explicit user consent.

## Key Capabilities

-   **Document upload and extraction:** Upload PDF and DOCX documents
    and inspect extracted text and warnings.
-   **Optional AI analysis:** Use Google Gemini to summarise a notice
    and identify requirements and conditions.
-   **Eligibility review:** Answer generated questions and compare
    personal answers with extracted requirements.
-   **Evidence viewer:** Navigate from a rule to its supporting source
    text and page or paragraph.
-   **Action blueprint:** Review prioritised tasks, deadlines, progress,
    and supporting-document checklists.
-   **Demo mode:** Explore the workflow using bundled fictional notices
    without external API calls.
-   **Accounts and security:** Email verification, password reset,
    two-factor authentication, session management, trusted browsers, and
    security audit logs.
-   **Administrator dashboard:** Manage users and review usage and audit
    information.

------------------------------------------------------------------------

## Requirements

-   Python **3.11 or later**
-   Visual Studio Code (recommended)
-   Microsoft's **Python** and **Python Debugger** VS Code extensions
-   Internet access for Swagger assets and live Gemini analysis
-   Optional: Tesseract OCR for scanned English PDFs

The setup instructions below use Windows PowerShell. macOS and Linux
alternatives are included.

## Installation and Local Setup

### 1. Open the project

1.  Install Python 3.11+ and VS Code.
2.  Extract the project archive.
3.  In VS Code, select **File → Open Folder** and open the
    `ChaosToClarity` project folder.
4.  Confirm that `.vscode` and `backend` are visible at the project
    root.

### 2. Create a virtual environment and install dependencies

Open **Terminal → New Terminal** in VS Code and run:

``` powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

If the Python launcher (`py`) is unavailable, use `python` instead.
Confirm that the selected Python version is 3.11 or later.

Activation is optional. You can also use **Terminal → Run Task → Install
dependencies** after creating the environment.

### 3. Select the Python interpreter

1.  Press `Ctrl+Shift+P`.
2.  Select **Python: Select Interpreter**.
3.  Choose `.venv/Scripts/python.exe`.

### 4. Start the application

1.  Press `F5`.
2.  Select **ChaosToClarity • FastAPI**.
3.  Wait for Uvicorn to start.
4.  Open <http://127.0.0.1:8000/>.

Useful endpoints:

-   Home: `http://127.0.0.1:8000/`
-   Upload page: `http://127.0.0.1:8000/upload.html`
-   API documentation: `http://127.0.0.1:8000/docs`
-   Health check: `http://127.0.0.1:8000/api/v1/health`

To verify debugging, set a breakpoint in `backend/routes/health.py` and
refresh the home page. Stop the server with `Shift+F5` before restarting
it.

### macOS and Linux

From the project root:

``` bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use `.venv/bin/python` for tests and other Python commands.

------------------------------------------------------------------------

## Configuration

### Environment variables

To customise settings, copy `.env.example` to `.env` once:

``` powershell
Copy-Item .env.example .env
```

Edit `.env` in the project root. Keep it private and never commit it to
Git.

Configuration precedence:

1.  Process environment variables
2.  Values in the project `.env` file
3.  Defaults in `backend/config.py`

Restart the application after changing configuration.

The application creates the configured uploads directory at startup, so
the project directory must be writable. Keep uploaded files outside the
frontend directory. Using the default `uploads` folder helps ensure
runtime files remain ignored by Git.

### Gemini configuration

Only live AI analysis requires Gemini credentials.

1.  Get an API key from [Google AI
    Studio](https://aistudio.google.com/apikey).
2.  Set `GEMINI_API_KEY` in `.env`.
3.  Set `GEMINI_MODEL` to a model available to your account that
    supports structured JSON output. The example configuration uses
    `gemini-3.5-flash-lite`; model availability depends on the account.
4.  Restart the application.

Example:

``` dotenv
GEMINI_API_KEY=your_private_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Do not share or commit your API key. Review provider data terms and
obtain consent before sending document text to Google.

### Local database

The default F5 configuration uses SQLite at:

``` text
uploads/accounts.sqlite3
```

Keep this directory private. For multiple application servers, use a
shared PostgreSQL database as described in the production guide.

------------------------------------------------------------------------

## Account Setup

1.  Open **Account → Create an account**.
2.  Enter your details and request an email verification link.
3.  If `SMTP_HOST` is blank, the application writes the verification
    link to `uploads/mail-preview`.
4.  Open the newest verification file in VS Code and `Ctrl`+click the
    link.
5.  Choose a username and a unique password containing at least 12
    characters.
6.  Store the password securely in a password manager.

With the same server, you can sign in from other devices. The Account
page displays your daily allowance and unexpired documents.

Use **Forgot password?** to request a password-reset link. Existing
users can sign in and select **Verify a recovery email**.

Deleting an account requires the account password and removes its
documents and sessions.

Before moving an existing database or enabling SMTP, read [Email setup
and account migration](docs/EMAIL.md).

------------------------------------------------------------------------

## Two-Factor Authentication

Open **Account → Account security** to:

-   Pair an authenticator app.
-   Change your password.
-   Review login activity.
-   Revoke sessions.
-   Save and use your recovery codes.

**Save all ten recovery codes securely.**

When MFA is enrolled locally, the application creates:

``` text
uploads/.mfa-key
```

Preserve this key with the private database when upgrading. Production
deployments require a shared `MFA_KEY` and enrolled administrators. See
[Security setup and recovery](docs/SECURITY.md).

------------------------------------------------------------------------

## Administrator Access

No default administrator account is created.

1.  Create and verify a normal account.
2.  In VS Code, open **Terminal → Run Task → Manage administrator
    access**.
3.  Select `grant`.
4.  Enter the account username.
5.  Confirm the verified email when prompted.
6.  Sign in again and open **Account → Admin dashboard**.

Alternatively, on Windows run:

``` powershell
.\.venv\Scripts\python.exe -m backend.manage_admin grant YOUR_USERNAME
```

The administrator guide covers user management, shared daily limits,
usage charts, audit retention, and role revocation:
[docs/ADMIN.md](docs/ADMIN.md).

------------------------------------------------------------------------

## Using the Application

### Try the Demo

The demo is a quick way to explore the main workflow.

1.  Sign in and open the home page.
2.  Select **Try Demo**.
3.  Choose one of the three fictional notices bundled in
    `sample_documents`.

The demo works without a Gemini API key, Tesseract, an external
database, or external API calls. Demo PDFs are bundled with the project.
Uploaded files are not replaced with demo content.

Suggested demonstration:

1.  Select the scholarship notice. Enter `6` for CGPA and `150000` for
    annual household income. Open the analysis and inspect the grade gap
    and source on page 1.
2.  Select **What if?** and enter `9` as a hypothetical grade. The
    simulated result changes, while the original result and personal
    report continue to use `6`. Reset the comparison.
3.  Review the restriction, complete an action, and download the A4 PDF.
4.  Delete the document using **Manage document → Delete document**,
    then return to **Home → Try Demo** to switch notices.
5.  Review the welfare scheme's unresolved payment timing and the
    internship notice's expired deadline.

Use truthful information when completing real applications.

### Upload and Extract a Document

1.  Open `http://127.0.0.1:8000/upload.html`.
2.  Select a public or synthetic PDF or DOCX file.
3.  Drag one file into the drop zone or browse for it.
4.  Check the filename, file type, and size.
5.  Select **Upload & extract**.
6.  Review the extracted character count and any warnings.
7.  Select **Open original** to inspect the source document.
8.  Delete the document when finished if it is no longer needed.

The file selector supports keyboard access and drag and drop. Use the
`×` control to replace a selected file before uploading. The default
upload limit is 10 MiB; the browser reads the configured limit from
FastAPI.

The Swagger interface at `/docs` also supports upload, preview, and
deletion.

#### Extraction behaviour

-   PyMuPDF extracts selectable PDF text page by page.
-   `python-docx` extracts DOCX body and table paragraphs in document
    order.
-   DOCX headers, footers, and text embedded in images are outside this
    release.
-   Scanned PDFs can use optional English OCR.
-   Encrypted PDFs and files with no readable text are rejected.
-   Reading order and layout can vary.
-   Blank pages, OCR failures, and partial extraction are reported
    through warnings.

Extracted text remains on the server for later analysis. The API returns
metadata only.

### Analyse a Document and Check Eligibility

Live analysis requires Gemini configuration and explicit consent.

1.  Configure `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`.
2.  Restart the application.
3.  Upload and extract a public or synthetic notice.
4.  Review the permission and provider data terms.
5.  Select the consent option before starting Gemini analysis.
6.  Compare the generated summary and requirements with the original
    document.
7.  Review the generated questions on the profile page.
8.  Answer questions using the displayed units. Leave unknown answers
    blank.
9.  Select **Check eligibility** or **View my analysis** to review the
    result.

Analysis accepts up to **200,000 cleaned characters**. Re-upload the
document to request a fresh analysis.

Important:

-   A matching quotation establishes that text is present; it does not
    prove that the model interpreted the rule correctly or found every
    condition.
-   A generated result is not an official eligibility determination.
-   Profile answers are sent to the local Python server only.
-   Deleting the document clears its local analysis, but it cannot
    delete data already processed by Google.

### Review Evidence and Build an Action Plan

On the dashboard:

-   Filter the breakdown by **Met**, **Gap**, or **Check**.
-   Review the document summary, conditions, dates, deadlines, actions,
    and supporting-document checklist.
-   Select a page or paragraph link to inspect the original source.
-   Select **Edit answers**, then **View my analysis**, to recalculate
    the priority list using updated answers.

Counts include optional criteria, but only mandatory rules determine the
overall result. Missing answers can leave requirements unresolved.

#### Evidence viewer

From **Your analysis**, open **Evidence viewer**, or expand **Check
source** under a rule and select its page or paragraph.

The viewer highlights the first matching span of verified text. Use:

-   **Previous** and **Next** to inspect context.
-   **Return to citation** to go back to the relevant rule.
-   The reference selector to choose another source.
-   `Escape` or **Close** to exit.

The original PDF uses the browser's PDF viewer. If the browser downloads
PDFs or cannot display them inline, use **Highlighted text** or **Open
PDF**. DOCX files show extracted paragraphs, including table text, and
provide a download link to the original file.

#### Action blueprint

The action blueprint presents prioritised tasks. Filter by **To do**,
**Done**, or **High priority**.

The supporting-document checklist is independent of the action list.
**Download plan** exports a UTF-8 text file containing progress,
deadlines, and source references. Keep the exported file private.

Deleting the server-side document does not remove files already
downloaded.

------------------------------------------------------------------------

## Security and Data Handling

-   Documents are private to the signed-in account.
-   Locally stored documents expire after **60 minutes**.
-   Database cleanup runs every **30 seconds**.
-   Signing out revokes the current session but leaves files available
    until deletion or expiry.
-   The local SQLite database persists across F5 restarts.
-   Multipart processing may use temporary system files.
-   The browser stores only an opaque file identifier in tab session
    storage.
-   The backend checks a separate HttpOnly session cookie for document
    operations.
-   Reloading in the same tab can reopen cached analysis without another
    Gemini request. Answers, personalised results, and checklist ticks
    are cleared on reload.
-   Browser storage and URL parameters do not contain profile answers.
-   Clearing the page does not delete the server-side document. Delete
    it explicitly or wait for expiry.

### Login protection and trusted devices

Five failed sign-in attempts within ten minutes trigger a 15-minute
sign-in lock. Verified accounts receive security alerts.

Under **Account → Account security**, users can:

-   Review unusual activity and end unfamiliar sessions.
-   Choose **Trust this browser** on a private device.
-   Review last activity and forget a trusted browser.
-   Sign out remotely.
-   Search the 30-day security audit log.
-   Save an audit-log page as JSON.

A trusted browser still requires normal authentication.

Default session limits are:

-   Maximum sessions: 5
-   Inactivity timeout: 1 hour
-   Maximum session lifetime: 12 hours

Local development writes private email previews to
`uploads/mail-preview` when SMTP is not configured. Configure SMTP for
actual email delivery.

See [Security guide](docs/SECURITY.md) and [Audit guide](docs/AUDIT.md).

### Security monitoring

After registering and verifying an account, grant administrator access
as described above and open `/admin.html`.

The security monitor refreshes every five seconds while visible. Select
**Verify audit log** to run an immediate integrity check.

Keep `uploads/.audit-key` private and backed up with the other private
configuration. Read the [deployment checklist](docs/PRODUCTION.md) and
[audit guide](docs/AUDIT.md) before upgrading a shared database.

------------------------------------------------------------------------

## Optional PDF OCR

Native PDF text extraction is preferred. OCR is optional and intended
for scanned English PDFs.

### Windows

Install Tesseract using WinGet:

``` powershell
winget install --id UB-Mannheim.TesseractOCR -e
tesseract --version
tesseract --list-langs
```

Restart VS Code after installation and confirm that the `eng` language
is installed.

If Tesseract is not on `PATH`, set `TESSERACT_CMD` in `.env` using the
actual installation path. For example:

``` dotenv
TESSERACT_CMD=C:/Program Files/Tesseract-OCR/tesseract.exe
```

### Debian or Ubuntu

``` bash
sudo apt-get update && sudo apt-get install -y tesseract-ocr tesseract-ocr-eng
```

Review OCR output against the original pages, especially names, amounts,
and dates. If the entire document is unreadable, use a better copy. Use
local OCR only on trusted samples.

------------------------------------------------------------------------

## Testing

### Backend tests

After installing dependencies, run:

``` powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Or select **Terminal → Run Task → Run backend tests** in VS Code.

The tests use generated documents and simulated Gemini responses. A real
Gemini API key is not required.

### Optional frontend checks

Frontend checks require Playwright and Chromium. They are separate from
the standard setup.

``` powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m tests.frontend_checks
```

Alternatively, select **Terminal → Run Task → Run frontend checks**.

The test starts a temporary server on a free loopback port and simulates
Gemini. No API key or user documents are needed.

Optional environment variables:

-   `CTC_CHROMIUM`: path to an existing Chromium executable.
-   `CTC_SCREENSHOTS`: path to an existing folder where synthetic test
    screenshots can be saved.

Run both backend and frontend test tasks after changes to the API or
screen flow.

### Verify Gemini after upgrading

To verify a live Gemini integration, keep the existing private `.env`
file and run:

``` bash
python verify_gemini.py
```

This command creates a new synthetic PDF, requires explicit `YES`, and
sends one live request with retries disabled. It never selects a demo
and does not include an API key in the project archive.

In VS Code, you can also select **Tasks → Run Task → Verify live Gemini
with sample PDF**.

The private `.env` must contain `GEMINI_API_KEY` and a supported
`GEMINI_MODEL`. This verification uses a live request and may consume
provider quota.

------------------------------------------------------------------------

## Running from the Terminal

On Windows, run one command at a time from the project root.

Run tests:

``` powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Start the server:

``` powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Stop any other server using port `8000` before starting the application
with F5.

If imports fail, rerun the dependency installation task. Open the
application over HTTP so the JavaScript modules and API share the same
origin.

Startup and local document extraction do not require an API key. Running
`python -m backend.main` with the virtual environment uses `APP_HOST`
and `APP_PORT`. The VS Code F5 configuration pins the requested local
address.

------------------------------------------------------------------------

## Troubleshooting

  -----------------------------------------------------------------------
  Issue                               What to check
  ----------------------------------- -----------------------------------
  Python launcher is missing          Use `python` instead of `py -3`,
                                      and verify Python is 3.11 or later.

  Imports fail                        Re-run dependency installation from
                                      the extracted project root.

  Port 8000 is already in use         Stop the other server before
                                      launching with F5.

  Verification email is not delivered With blank `SMTP_HOST`, check the
                                      newest file in
                                      `uploads/mail-preview`; configure
                                      SMTP for delivery.

  Gemini analysis is unavailable      Check the API key, model name,
                                      provider availability, quota,
                                      network connection, and consent.

  A document cannot be extracted      Check whether it is encrypted,
                                      contains readable text, or needs
                                      OCR. Review extraction warnings.

  OCR is not working                  Confirm Tesseract is installed,
                                      `eng` is available, and
                                      `TESSERACT_CMD` points to the
                                      actual executable if needed.

  Analysis returns HTTP 503           This can indicate missing settings,
                                      an unavailable model, quota,
                                      timeout, or invalid model output.

  Analysis returns HTTP 409           Analysis may be pending or a
                                      required step may not have been
                                      completed.

  A document has expired              Upload it again. Local documents
                                      expire after 60 minutes.

  Profile submission loses connection Retry without retyping the answers.

  Refresh does not restore the        Keep the same tab open and ensure
  workflow                            tab session storage is enabled.
  -----------------------------------------------------------------------

For provider troubleshooting, share only the diagnostic code, HTTP
status, and processing stage. Do not share document text, API keys, or
private payloads.

Provider diagnostic codes:

-   `AI_SCHEMA` and `AI_SIZE`: provider rejection patterns.
-   `AI_REQUEST`: unclassified provider rejection.
-   `AI_VALIDATION`: local Draft validation failed after a response.
-   `AI_BUILD`: local processing failed.

The provider schema matches the pre-upgrade Draft. The 100-rule limit
remains enforced locally. Input uses cleaned numbered sources with a
200,000-character limit and a 2,000,000-byte serialized source limit.

------------------------------------------------------------------------

## Production Deployment

For public deployment, follow [docs/PRODUCTION.md](docs/PRODUCTION.md).

Production requires:

-   HTTPS
-   A shared PostgreSQL database
-   Gemini credentials for live analysis
-   A shared `MFA_KEY`
-   Enrolled administrators
-   Private, backed-up database, upload, and security-key storage

Keep `APP_ENV=development` for local F5 use. Before upgrading:

1.  Stop the previous server.
2.  Back up the database, private uploads, `.env`, and keys.
3.  Preserve the same database, upload directory, and MFA encryption
    key.
4.  Do not overwrite private data with an empty installation.
5.  Start the new server so it can create additional tables.

See the release guide for Docker, Render, credentials, limits, and
rollback procedures.

------------------------------------------------------------------------

## Project Documentation

Additional documentation is available in the `docs/` directory:

  ----------------------------------------------------------------------------
  Document                                 Description
  ---------------------------------------- -----------------------------------
  [Project                                 Project purpose and overview
  overview](docs/PROJECT_OVERVIEW.md)      

  [API design](docs/API_DESIGN.md)         API contracts and workflow examples

  [Architecture](docs/ARCHITECTURE.md)     Application architecture

  [UI design                               Interface design and components
  system](docs/UI_DESIGN_SYSTEM.md)        

  [Development                             Development plan
  plan](docs/DEVELOPMENT_PLAN.md)          

  [Test results](docs/TEST_RESULTS.md)     Testing information

  [Contributions](docs/CONTRIBUTIONS.md)   Contribution guidance

  [AI disclosure](docs/AI_DISCLOSURE.md)   AI-related disclosures

  [Email setup](docs/EMAIL.md)             Email configuration and account
                                           migration

  [Security](docs/SECURITY.md)             Account security and recovery

  [Administrator guide](docs/ADMIN.md)     Administrator operations

  [Audit guide](docs/AUDIT.md)             Audit log information

  [Production guide](docs/PRODUCTION.md)   Deployment and release guidance

  [OpenAPI                                 API specification
  specification](docs/openapi.json)        
  ----------------------------------------------------------------------------

------------------------------------------------------------------------

## Important Limitations and Disclosures

-   Live Gemini analysis sends extracted document text to Google after
    the user provides consent. Review provider terms and only submit
    documents you are permitted to share.
-   AI-generated summaries and interpretations may be incomplete or
    incorrect. Always verify requirements, quotations, dates, amounts,
    and conditions against the original notice and the issuing
    organisation.
-   A text match confirms wording, not the correctness of an AI
    interpretation.
-   English cue matching can miss unusual phrases, wrapped lines, or
    conditions elsewhere in a document.
-   Times of day and time zones are not interpreted.
-   A generated eligibility result is not an official decision.
-   OCR can make mistakes. Check extracted text against the original,
    especially names, dates, and amounts.
-   Downloaded reports and action plans may contain personal
    information. Store them privately.
-   Deleting a local document cannot remove information already
    processed by an external AI provider.

------------------------------------------------------------------------

**ChaosToClarity --- From Information Overload to Informed Decisions.**
