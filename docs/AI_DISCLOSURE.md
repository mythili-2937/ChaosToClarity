# Tool and library disclosure

OpenAI Codex generated the C1 scaffolding, original SVG, documentation and tests from user requirements and ran local checks. No Gemini calls or uploaded document processing took place.

Runtime and tests use FastAPI, Uvicorn, Pydantic, python-dotenv, python-multipart, pytest and httpx. Browser resources include Lucide, Google Fonts (Inter and Space Grotesk) and FastAPI's Swagger UI. Chromium and Playwright were used for development checks only.

## Additional disclosures

| Date | Contributor | Tool or library and version | Purpose | Files affected | Review and changes |
|---|---|---|---|---|---|
