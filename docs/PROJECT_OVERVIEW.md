# ChaosToClarity · Advanced edition

Code Solstice '26 · NSUT · Decode the Boring

Other AI tools help people read documents. ChaosToClarity helps people make informed decisions from documents.

Start with Try Demo to explore a fictional scholarship, welfare programme or internship. The normal upload path uses local extraction and optional, consent-based Gemini analysis. The dashboard connects requirements, evidence, deadlines, warnings and actions. A hypothetical comparison never overwrites the actual assessment. Download a private A4 report for later review. Only the issuing organisation can confirm eligibility.

See [setup](../README.md), [API](API_DESIGN.md), [changes](CHANGES.md) and [manual checks](MANUAL_CHECKS.md).

## Included files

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
backend/services/demos.py
backend/services/document_extractor.py
backend/services/document_store.py
backend/services/eligibility_engine.py
backend/services/evidence_validator.py
backend/services/ocr.py
backend/services/protection.py
backend/services/report.py
backend/services/requirement_extractor.py
backend/services/risks.py
backend/utils/__init__.py
backend/utils/file_validator.py
backend/utils/text_cleaner.py
docs/AI_DISCLOSURE.md
docs/API_DESIGN.md
docs/ARCHITECTURE.md
docs/CHANGES.md
docs/CONTRIBUTIONS.md
docs/DEVELOPMENT_PLAN.md
docs/MANUAL_CHECKS.md
docs/PROJECT_OVERVIEW.md
docs/TEST_RESULTS.md
docs/UI_DESIGN_SYSTEM.md
docs/openapi.json
frontend/assets/fonts/face0.ttf
frontend/assets/fonts/face1.ttf
frontend/assets/fonts/face2.ttf
frontend/assets/fonts/face3.ttf
frontend/assets/fonts/fonts.css
frontend/assets/fonts/inter-LICENSE.txt
frontend/assets/fonts/spacegrotesk-LICENSE.txt
frontend/assets/icons/.gitkeep
frontend/assets/icons/LICENSE
frontend/assets/icons/lucide.min.js
frontend/assets/images/.gitkeep
frontend/assets/images/review.svg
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
frontend/js/simulator.js
frontend/js/state.js
frontend/js/upload.js
frontend/profile.html
frontend/upload.html
sample_documents/README.md
sample_documents/internship.pdf
sample_documents/scholarship.pdf
sample_documents/welfare.pdf
tests/__init__.py
tests/frontend_checks.py
tests/test_advanced.py
tests/test_analysis.py
tests/test_api.py
tests/test_config.py
tests/test_eligibility.py
tests/test_evidence.py
tests/test_extraction.py
tests/test_health.py
tests/test_integration.py

```
