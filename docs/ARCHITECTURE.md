# Architecture

Uvicorn runs backend.main:app. FastAPI registers routers before mounting frontend at /. Absolute paths derive from backend/config.py. Browser ES modules call /api/v1 via js/api.js. State lives in page memory and clears on navigation. The public mount excludes backend configuration. Health and document operations are live.


## Planned processing and safeguards

1. Before accepting uploads, enforce 10 MB limits, verify extensions and actual content for PDF and DOCX, reject traversal and use random identifiers. Isolate temporary files outside the public tree, check session ownership on every operation and delete files and derived data on expiry (default 60 minutes). Add SQLite only if persistence becomes necessary.
2. Extract PDF pages with PyMuPDF and DOCX paragraphs with python-docx. OCR via Tesseract is optional. Track references from extraction onwards.
3. Inform users before sending content to Gemini via the backend Google Gen AI SDK. Treat document instructions as untrusted data, isolate them from system instructions, restrict tool access and validate structured JSON. Keep keys server-side. Check every quotation against extracted text. Never invent quotes, deadlines or required documents.
4. Generate questions from requirements without hardcoded profile fields. Keep sensitive data out of URLs, logs and localStorage. Render untrusted output with textContent. Avoid exposing request contents or stack traces in errors.
5. Recompute eligibility in Python using compatible units and types. Missing values, unsupported comparisons, unclear exceptions and unverified evidence require needs_verification. A confirmed mandatory failure takes precedence and yields eligibility_gap_detected. Otherwise unresolved or absent mandatory requirements yield needs_verification. Only a nonempty set of verified, satisfied mandatory rules yields meets_extracted_requirements. Optional failures alone cannot disqualify anyone.
6. Rank actions by verified conditions, gaps and actual deadlines. Link results to sources on the dashboard.

These processing and document protections are future work. B2 implements document handling as described below.

## B1 startup

create_app accepts validated Settings for isolated tests. Each instance keeps its immutable configuration on app.state.settings. The lifespan handler checks the landing page and prepares the private upload directory. The API stays at version 0.1.0. Exception handlers standardise validation, HTTP and internal error responses. The same-origin browser client needs no cross-origin permissions.
## B2 storage

The document router calls extraction in a worker thread. PyMuPDF operations share a lock. Database calls run in worker threads. An opaque cookie authenticates a server-side session. Every document query includes the authenticated member ID. Each source carries raw and cleaned text and a one-based PDF page or DOCX paragraph reference. Originals and sources expire together in the database. See README for limits.

## B3 and B4 implementation

A consent-gated request sends numbered text only through google-genai. The server validates the structured response, creates IDs, checks literal quotes at the specified source and generates typed questions. The prompt treats embedded instructions as data. This does not eliminate prompt injection or interpretation errors. The transactional store caches analysis alongside source text and rechecks access after inference. Each evaluation uses server-held rules and the current request's answers. Text equality ignores case and outer whitespace. Numeric and date ordering are supported. No unit conversions are attempted.

## B5 and B6

The evidence validator matches the supplied citation at the given source position, allowing whitespace differences and retaining the original span. The condition detector scans English source clauses for exceptions, required document cues and dates. It caps findings at 100 unique clauses of at most 2,000 characters. Exceptions overlapping a cited requirement trigger manual review. Other exceptions are flagged separately. Ambiguous dates keep the source text and no normalised date.

The local action generator checks the server-held rules against the supplied profile. High priority covers mandatory gaps, unresolved mandatory rules, exceptions, unclear dates and dates within seven days or already past by server calendar. Later dates and supporting documents receive medium priority. Optional issues receive low priority. Actions never assign a date to an unrelated document request.

The API uses typed OpenAPI responses, including a shared error envelope. Refresh docs/openapi.json from /openapi.json after contract changes.
F3 and F4 use the History API for in-memory profile and dashboard navigation. URLs contain only view names. Profile and checklist state stays in JavaScript memory. Changes invalidate prior results and submission requests eligibility and actions from the server together.

## C2 and C3 integration

The upload page reads public configuration before enabling file selection. The browser saves only the document ID in sessionStorage. On refresh it requests the owner-scoped snapshot. The dashboard intentionally falls back to the profile form because personalised data is memory-only. The server remains authoritative for ownership and expiry. Each evaluation requests eligibility and actions together. An interrupted request leaves the form editable. Local server restarts discard all records.

The browser tests run a separate loopback server with synthetic data and replace the Gemini SDK HTTP transport. They cover both successful and interrupted requests. This verifies client request construction and response handling but cannot establish live account availability or model accuracy.

## Advanced edition

Page extraction serialises PyMuPDF calls. Sparse pages with a large image, missing text or damaged glyphs trigger Tesseract using a grayscale PNG on stdin, English TSV on stdout and a 12-second timeout per page. The longest raster edge is bounded at 3200 pixels. The default OCR_PAGE_LIMIT is 20 attempts. Word confidence below 70 on average triggers a warning. This is a heuristic, not a measured accuracy guarantee. A known blank page is flagged. Uncertain or skipped content blocks a positive overall decision. Native pages with substantial images are flagged for review. Very long OCR jobs may exceed the five-minute browser transfer timeout or a hosting proxy timeout.

After source validation, the risk pass checks same-field mandatory numeric bounds, equality and disjoint membership lists in matching units. It flags explicit English alternatives, qualifications, restrictions, missing details and past dates. Conflicting and linked ambiguous criteria require review. It cannot infer all legal exceptions, cross-field dependencies, table relationships, time zones or equivalent units. Evidence confirms that words occur in a source, not their meaning. Findings are cached as of analysis time. Unverified text is never quoted as verified.

The what-if module uses an isolated answer map and ignores stale requests. The report uses only the submitted actual profile, recomputes the deterministic result and plan, and serialises ReportLab rendering with the bundled Inter fonts. Generated bytes never enter the document store. The browser initiates an explicit download and revokes the object URL. The report date follows the server calendar.

Admission control uses a rolling 60-second process-wide window. REQUESTS_PER_MINUTE defaults to 120 across all clients, MAX_CONCURRENT_REQUESTS to 6 and GEMINI_CONCURRENCY to 2 analysis requests. Health and static files are exempt. Account quotas additionally apply across processes. The SDK uses one attempt per call and a GEMINI_TIMEOUT_SECONDS default of 30. GEMINI_RETRIES defaults to 2 (maximum 3), with delays starting at 0.5 seconds and doubling for transport failures, timeouts and transient 5xx responses. Configuration, authentication, quota, model and malformed output errors stop immediately. The SDK's request timeout is not a whole-workflow deadline.

The owner check precedes analysis, cache access, previews and reporting. Concurrent analyses of the same record cannot both run. Repeated calls reuse only that record's analysis. Uploading the same bytes again creates a new record. PostgreSQL stores account quotas, sessions, document data and analysis leases across replicas. SQLite is the local fallback. F5 suppresses Uvicorn access logs. Provider errors use fixed public messages. Keep debug and HTTP tracing off and redact upstream access logs. Production runs a bounded child parser. A separate infrastructure sandbox is still recommended.
