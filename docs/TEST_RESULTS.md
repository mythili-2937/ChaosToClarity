# C1 verification

Linux, Python 3.12.14. A fresh virtual environment installed backend/requirements.txt successfully. Uvicorn started on 127.0.0.1:8000 without a Gemini key.

- python -m pytest -q passed 13 tests. Health returned HTTP 200 and the expected JSON. Four HTML pages, /docs and /openapi.json returned 200. Six pending operations returned 501 with the standard error shape.
- Starlette emitted one deprecation warning about httpx with TestClient. Retest before upgrading the test stack.
- Headless Chromium via Playwright loaded all four shells at 375, 820 and 1366 CSS pixels. Each showed live health, the lime button colour, a single mobile column and two main columns on wider screens. Document widths matched viewport widths. Swagger rendered seven operations. The browser test allowed local certificate errors.
- The API reference was checked against generated OpenAPI models. The shells contain planned feature descriptions and no analysis results. The example credential is empty.

Windows VS Code F5, debugger breakpoints, physical devices, other browsers and full accessibility compliance remain unverified. Recheck locally with the README steps. Future services and deployment are outside this test scope.

## B1 verification

22 tests passed on Linux with the same TestClient deprecation warning. Added checks for configuration validation, environment precedence, startup directory creation, secret masking and private file isolation. From an extracted archive, installed dependencies into a fresh .venv using the task arguments and ran pytest and the launch configuration's Uvicorn command. All four pages, Swagger, OpenAPI and health returned 200 on port 8000. Shutdown completed. Windows F5 and debugger integration remain unverified.

## B2 verification

An extracted ZIP on Linux passed 32 pytest cases with one Starlette TestClient deprecation warning. The fresh virtual environment installed the dependency task requirements. The launch configuration's Uvicorn arguments served health, pages, Swagger and OpenAPI on port 8000. Windows F5 was not exercised.

Synthetic tests covered PDF page and DOCX paragraph references, table text, exact original bytes, cross-session denial, expiry, deletion, size limits, invalid names, type mismatch, encrypted PDFs and textless PDFs. Headless Chromium at 375 px with external resources blocked uploaded and deleted both formats, displaying 11 characters for the PDF with a blank second page and 17 for the DOCX. OCR and AI were not tested or implemented.

## B3 and B4 verification

An extracted archive on Linux passed 49 pytest tests with one existing Starlette TestClient warning. Tests covered consent, no-key startup, provider failure redaction, simulated SDK transport, caching, unmatched evidence, ambiguous rules, session access, all ten operators, units, mandatory precedence and recalculation. After waiting for readiness, Uvicorn with launch.json arguments returned 200 for all four pages, health, Swagger and OpenAPI on port 8000.

Chromium at 375 px ran a synthetic PDF through upload, consent, simulated analysis, two different score evaluations and deletion. No live Gemini service or Windows VS Code debugger was tested.

## B5 and B6 verification

Fresh Linux virtual environment in the extracted ZIP, Python 3.12. All 66 tests passed with one existing Starlette TestClient deprecation warning. The VS Code launch arguments started Uvicorn on 127.0.0.1:8000. All four pages, Swagger HTML, OpenAPI JSON and health returned 200.

Coverage includes matching citations with whitespace changes, wrong references, ambiguous dates, exception handling, checklist headings across DOCX paragraphs, priorities, profile recalculation, session ownership, deletion, malformed requests and all seven OpenAPI routes. The DOCX test initially exposed lost list context across paragraphs. It passed after the fix.

Chromium at 375 px used a synthetic PDF and simulated Gemini response. It checked eligibility twice, confirmed four actions for the lower score, checked the page-one PDF link, verified no horizontal overflow and deleted the document. Live Gemini, Windows VS Code F5 and debugger breakpoints were not exercised.

## F1 and F2 verification

Fresh installation in the extracted project on Linux passed 66 pytest tests with one existing Starlette TestClient deprecation warning. Uvicorn launched using the VS Code arguments on port 8000. Headless Chromium checked all four pages for horizontal overflow at 320, 375, 820 and 1366 px. Invalid type rejection, clearing a selection, dropping a synthetic DOCX, extracting it and deleting it passed. A synthetic PDF in the extracted project passed the browser workflow with simulated Gemini output, two eligibility checks, action items, a page link and deletion. Windows debugging, live Gemini calls and physical touch devices remain unverified.

## F3 and F4 verification

The extracted project installed in a fresh Linux virtual environment and passed 66 pytest cases with the existing Starlette TestClient warning. The Uvicorn launch arguments served all four pages, health, Swagger HTML and OpenAPI JSON on port 8000.

Chromium used a synthetic PDF and simulated Gemini response. Blank, low and passing scores produced the three expected outcomes. The test exercised source links, filtering, a checklist tick, history navigation, edited answers, checklist reset, deletion and empty localStorage and sessionStorage. Both active views fit 320, 375, 820 and 1366 pixel widths without horizontal overflow. A separate synthetic question schema exercised number bounds, zero, false, select, date, text and progress. Windows F5, physical devices and live Gemini were not tested.

## F5 and F6 verification

Linux, fresh extracted project. 68 backend tests passed with one existing Starlette TestClient warning. The configured Uvicorn launch command served port 8000, all four pages, health and API documentation. Verified session ownership, expiry through deletion, bounds and both source text types.

The packaged Playwright suite passed for synthetic PDF and DOCX documents using Chromium, simulated Gemini and reduced motion. It checked horizontal overflow in landing, upload, profile, dashboard and viewer at 320×700, 390×844, 768×1024, 844×390, 1024×768 and 1440×960. The DOCX interaction run used 390 px after opening the viewer. Checks included invalid type, highlighted text, neighbouring sources, reference selection, Escape, PDF iframe creation, DOCX download link, task filtering and export contents, recalculation, reset and deletion.

Windows VS Code debugging, physical touch devices, other browsers, rendering inside the native PDF plugin and live Gemini calls were not verified.

## C2 and C3 verification

Fresh Linux Python 3.12 installation from the extracted project. 71 pytest tests passed with one existing Starlette TestClient warning. The Uvicorn module and arguments read from launch.json served the four application routes, Swagger, OpenAPI and health on 127.0.0.1:8000.

All four Chromium scenarios passed from the extracted project. PDF and DOCX flows covered extraction, refresh, profile, source text navigation, filtered tasks, export, re-evaluation and deletion across six viewport sizes. Recovery covered failed configuration fetch, a 1 MiB custom limit, simulated analysis failure, interrupted action planning, retry with preserved input and expiry. Local-only mode displayed setup instructions and permitted extraction and deletion. The provider HTTP response was simulated while using the real Google Gen AI SDK.

No live Gemini request, Windows F5 debugger, physical devices or other browser engines were tested.
