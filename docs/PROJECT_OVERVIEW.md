# ChaosToClarity

Code Solstice '26 at NSUT challenges teams to Decode the Boring. The first planned demonstration follows a student reading a scholarship notification. The student should be able to trace a condition to its original wording, understand what is missing and plan a next step. The intended scope also includes recruitment notices, schemes, insurance policies, agreements and circulars.

C1 provides the server, typed contracts, navigation and shared theme. The only live data displayed is server health. Later decisions will describe extracted requirements only. Official eligibility remains with the issuing authority.

## Project files

```text
ChaosToClarity/
.env.example
.gitignore
.vscode/launch.json
.vscode/tasks.json
README.md
backend/__init__.py
backend/config.py
backend/main.py
backend/requirements.txt
backend/routes/__init__.py
backend/routes/analysis.py
backend/routes/document.py
backend/routes/eligibility.py
backend/routes/health.py
backend/schemas/__init__.py
backend/schemas/analysis.py
backend/schemas/common.py
backend/schemas/document.py
backend/schemas/eligibility.py
backend/schemas/evidence.py
backend/schemas/profile.py
backend/services/__init__.py
backend/services/action_generator.py
backend/services/ai_analyzer.py
backend/services/condition_detector.py
backend/services/document_extractor.py
backend/services/document_store.py
backend/services/eligibility_engine.py
backend/services/evidence_validator.py
backend/services/requirement_extractor.py
backend/utils/__init__.py
backend/utils/file_validator.py
backend/utils/text_cleaner.py
docs/AI_DISCLOSURE.md
docs/API_DESIGN.md
docs/ARCHITECTURE.md
docs/CONTRIBUTIONS.md
docs/DEVELOPMENT_PLAN.md
docs/PROJECT_OVERVIEW.md
docs/TEST_RESULTS.md
docs/openapi.json
docs/UI_DESIGN_SYSTEM.md
frontend/assets/icons/.gitkeep
frontend/assets/images/.gitkeep
frontend/assets/logo/.gitkeep
frontend/css/components.css
frontend/css/dashboard.css
frontend/css/responsive.css
frontend/css/style.css
frontend/css/variables.css
frontend/dashboard.html
frontend/index.html
frontend/js/actions.js
frontend/js/api.js
frontend/js/config.js
frontend/js/dashboard.js
frontend/js/evidence.js
frontend/js/main.js
frontend/js/profile.js
frontend/js/state.js
frontend/js/upload.js
frontend/profile.html
frontend/upload.html
sample_documents/README.md
tests/__init__.py
tests/test_eligibility.py
tests/test_evidence.py
tests/test_extraction.py
tests/frontend_checks.py
tests/test_analysis.py
tests/test_integration.py
tests/test_api.py
tests/test_config.py
tests/test_health.py
```
