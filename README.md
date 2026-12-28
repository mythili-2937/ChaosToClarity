# ChaosToClarity · B2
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

## Terminal alternatives

From the project root on Windows run one command at a time.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Stop any other server using port 8000 before F5. If imports fail, rerun the install task in the extracted project. Use HTTP to open pages so the JavaScript modules and API share an origin.

No .env or Gemini key is required. To override settings copy .env.example to .env. Running python -m backend.main with the virtual environment uses APP_HOST and APP_PORT. F5 pins the requested local address. Keep uploads outside frontend.

## What's usable

Navigate the four page shells and check the live server status. Health, upload, preview and deletion are live. Fonts, Lucide icons and Swagger UI assets use external CDNs. Internet access is needed for those assets.

See [overview](docs/PROJECT_OVERVIEW.md), [API contracts](docs/API_DESIGN.md), [architecture](docs/ARCHITECTURE.md), [design](docs/UI_DESIGN_SYSTEM.md), [plan](docs/DEVELOPMENT_PLAN.md), [testing](docs/TEST_RESULTS.md), [contributions](docs/CONTRIBUTIONS.md) and [disclosures](docs/AI_DISCLOSURE.md).

## B1 configuration

Process environment variables take precedence over the project .env file, followed by defaults in backend/config.py. Restart after changes. Use a port from 1 through 65535 and positive integer limits for upload size and retention. Startup creates the configured uploads directory, so the extracted project should be writable. Use the default uploads folder to keep future files ignored by Git. 

## B2 · Try a document

After F5 open http://127.0.0.1:8000/upload.html and choose a public or synthetic PDF or DOCX. Select Extract text. Check the character count and any warnings, open the original, then delete it. A DOCX downloads for viewing in a compatible editor. Swagger at /docs also supports upload, preview and deletion in the same browser.

Extracted text stays on the server for future analysis. The API returns metadata only. PyMuPDF reads selectable text by page. python-docx reads body and table paragraphs in document order. Headers, footers, embedded images and OCR are outside this release. Encrypted PDFs and files with no readable text are rejected. Layout and reading order can vary.

Use one local server process. Up to 16 documents are held in memory for 60 minutes by default. Access expires immediately at the deadline and cleanup runs every 30 seconds. Restarting clears all records. Reloading the page clears its active document link. Multipart parsing may use temporary system files. The reserved uploads folder does not persist records. Use trusted local samples. Parser isolation and malware scanning are not provided. Gemini, eligibility and action planning remain disabled.
