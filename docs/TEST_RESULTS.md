# C1 verification

Linux, Python 3.12.14. A fresh virtual environment installed backend/requirements.txt successfully. Uvicorn started on 127.0.0.1:8000 without a Gemini key.

- python -m pytest -q passed 13 tests. Health returned HTTP 200 and the expected JSON. Four HTML pages, /docs and /openapi.json returned 200. Six pending operations returned 501 with the standard error shape.
- Starlette emitted one deprecation warning about httpx with TestClient. Retest before upgrading the test stack.
- Headless Chromium via Playwright loaded all four shells at 375, 820 and 1366 CSS pixels. Each showed live health, the lime button colour, a single mobile column and two main columns on wider screens. Document widths matched viewport widths. Swagger rendered seven operations. The browser test allowed local certificate errors.
- The API reference was checked against generated OpenAPI models. The shells contain planned feature descriptions and no analysis results. The example credential is empty.

Windows VS Code F5, debugger breakpoints, physical devices, other browsers and full accessibility compliance remain unverified. Recheck locally with the README steps. Future services and deployment are outside this test scope.
