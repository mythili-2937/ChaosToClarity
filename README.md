# ChaosToClarity — Guest edition
No public registration, login, email or trusted-device approval. Guest cookies isolate temporary documents. Admin monitoring requires a separate secret key, entered on /admin.html. Existing database internals and legacy modules are retained for compatibility; account routes are not mounted. Use a fresh database for this edition.

## Windows / VS Code
Create `.venv` with `python -m venv .venv`, activate it, install `python -m pip install -r backend/requirements.txt`, copy `.env.example` to `.env`, configure Gemini and generate separate ADMIN_KEY and AUDIT_KEY using `python -c "import secrets; print(secrets.token_hex(32))"` twice. Press F5. Open http://127.0.0.1:8000/ and /admin.html for administration.

## Deployment
Use render.yaml and a fresh persistent PostgreSQL database. Set PUBLIC_ORIGIN to the exact HTTPS URL, DATABASE_URL, GEMINI_API_KEY, GEMINI_MODEL, ADMIN_KEY and AUDIT_KEY. No SMTP or MFA credentials needed. Keep secrets private. Audit integrity cannot detect whole-database rollback without external checkpoints. Guest identifiers and documents expire; audit records persist. Review retention, backups, quota and privacy before public release. Full runtime tests and cloud deployment have not been verified in the build environment. Run `python -m pytest -q` locally; legacy account-specific tests are archived separately and are not evidence of guest coverage.
