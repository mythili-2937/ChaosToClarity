# Tool and library disclosure

OpenAI Codex generated the C1 scaffolding, original SVG, documentation and tests from user requirements and ran local checks. No Gemini calls or uploaded document processing took place.

Runtime and tests use FastAPI, Uvicorn, Pydantic, python-dotenv, python-multipart, pytest and httpx. Browser resources include Lucide, Google Fonts (Inter and Space Grotesk) and FastAPI's Swagger UI. Chromium and Playwright were used for development checks only.

## Additional disclosures

| Date | Contributor | Tool or library and version | Purpose | Files affected | Review and changes |
|---|---|---|---|---|---|
OpenAI Codex also implemented B1 configuration, application startup, tests and packaging.
B2 uses PyMuPDF (AGPL or commercial licence) and python-docx (MIT). Review licensing before distribution or deployment. Codex implemented extraction, session storage, upload controls and tests.
B3 and B4 were implemented with Codex. Runtime analysis uses the Google Gen AI Python SDK and the configured Gemini model only after consent. Eligibility is evaluated locally. Tests use simulated responses.
B5 and B6 used Codex for extraction heuristics, action generation, tests and OpenAPI documentation. These steps run locally without extra model calls.
F1 and F2 used Codex for markup, styles, JavaScript, original SVG artwork and Chromium checks. Inter, Space Grotesk and Lucide are now bundled locally with licenses.
F3 and F4 used Codex for dynamic profile fields, dashboard UI and browser testing with simulated analysis. No real applicant information was used.
F5 and F6 used Codex for viewer navigation, action export, a source-text preview option, CSS and Playwright checks with synthetic sources. Playwright is an optional development dependency.
C2 and C3 used Codex for public settings, session recovery, integration fixes and synthetic end-to-end checks. The browser suite intercepts SDK transport in the test process only.

The advanced edition used OpenAI Codex to extend the existing project, prepare fictional sample notices and reviewed demonstration rules, and create tests and documentation. Demo data is bundled locally and explicitly labelled. Tesseract performs English OCR. ReportLab creates PDFs using bundled Inter fonts. Gemini is configured on the server and receives extracted user text only after consent. The simulator, risk heuristics, eligibility engine and reporting do not call Gemini. Automated Gemini tests use mocks. No live model performance or accuracy claims are made.
