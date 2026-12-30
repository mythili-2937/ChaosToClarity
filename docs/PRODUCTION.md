# Deploying ChaosToClarity with individual accounts

## Local and shared data

Use Python 3.12 and the VS Code instructions in README for a local run. Blank DATABASE_URL creates uploads/accounts.sqlite3. This is persistent local data, so never share uploads or place it in the public frontend. The explicit sqlite:////tmp/ctc/test.db option in the container smoke test is for disposable testing only.

For production provision an empty, private PostgreSQL 16 database. Use the same DATABASE_URL on every replica. Choose a dedicated database user with privileges on the app schema, configure TLS with certificate verification and use the provider's encrypted disks, private network, connection limits and encrypted backups. A typical URL is postgresql://USER:PASSWORD@HOST:5432/DB?sslmode=verify-full with the appropriate trusted CA. Store the actual connection string in the provider secret manager. Tables and indexes are created on startup under an advisory lock. Reserve the database for this app. Local SQLite records are not imported. The prior session-only version has no persisted records to migrate.

Database tables contain user IDs, usernames, verified addresses, pending email addresses, one-time token digests, salted scrypt password verifiers, session token digests, counters, original document bytes, extracted text, metadata, and cached analysis. Profile answers are not saved. Limit database and backup access accordingly. Do not log SQL parameter values, headers, prompts or uploaded content. PostgreSQL storage is shared by application replicas. Users cannot browse other users' documents. Sessions expire after 12 hours. Deleting a member cascades to their documents and sessions. Previously created backups follow your configured retention schedule.

## Quotas and retention

| Setting | Default | Meaning |
|---|---:|---|
| DAILY_UPLOADS | 10 | Attempts entering extraction per account |
| DAILY_ANALYSES | 5 | New analysis reservations per account |
| SITE_DAILY_ANALYSES | 500 | New analyses across all accounts |
| USER_REQUESTS_PER_MINUTE | 60 | Authenticated API calls in a fixed minute |
| REQUESTS_PER_MINUTE | 120 | Rolling process-wide ceiling |
| DOCUMENT_TTL_MINUTES | 60 | Original and analysis lifetime from upload, 20 on Render |

Daily counters reset at 00:00 UTC. Demos have a separate 20 per day allowance. Cached analyses do not consume another analysis credit. Failed attempts count to bound abuse. An interrupted analysis lease expires after ten minutes. SDK retries are counted as one analysis, so configure provider billing alerts and hard limits independently. Deletion, logout and restart do not refund usage. Quota responses use HTTP 429 with Retry-After in seconds. Registration allows five attempts per client address per ten minutes, sign-in allows twenty. Set up additional ingress rate limiting and bot protection. The app does not verify real-world identity or enforce one account per person.

## Release process

1. Run the following checks in a clean Python environment with Linux Docker and Tesseract. Use only a throwaway separate database for TEST_DATABASE_URL. The smoke test runs without external networking and uses dummy credentials.

```sh
python -m pip install -r backend/requirements.txt -c backend/production.lock
python -m pytest -q
TEST_DATABASE_URL="$DISPOSABLE_POSTGRES_URL" python -m pytest tests/test_accounts.py tests/test_recovery.py tests/test_admin.py -q
docker build -t ctc:prod .
sh scripts/check-image.sh
```

2. Use render.yaml as a Render Blueprint after reviewing instance cost. It requests two web instances and requires an existing PostgreSQL database. Configure [SMTP and sender authentication](EMAIL.md). Set DATABASE_URL, GEMINI_API_KEY and PUBLIC_ORIGIN in service settings. Use the exact lowercase HTTPS origin without a trailing slash. The model stays gemini-3.5-flash-lite. Never expose the database to the browser. No local .env is included in Docker. A trusted build CA bundle can be mounted with --secret id=build_ca,src=/path/to/ca-bundle.crt.
3. Require TLS. Keep the service behind an ingress that overwrites forwarded headers, preserves Host and blocks direct access. The Blueprint trusts forwarded headers from all connecting addresses. Narrow FORWARDED_ALLOW_IPS to trusted proxy addresses where possible. Verify actual client addresses before relying on sign-up limits. Allow 11 MiB request bodies and enough time for OCR and inference. Disable sensitive request logging and caching. Keep one Uvicorn worker per container. Set memory and connection budgets after load testing. Start with at least 2 GB per instance.
4. Verify /api/v1/health, anonymous rejection on /api/v1/account/me, registration, secure cookies, logout, upload, review on a second replica and account deletion. Check a synthetic live analysis with consent. Liveness alone does not guarantee working database or Gemini connectivity. Monitor latency, memory, pool usage, cleanup failures, 429s and provider errors.
5. Test restore procedures before release. To roll back, drain traffic, restore the prior compatible image and validate against a database snapshot. Never expose a previous development build as a public fallback.

## Public launch gates

Verify delivery, bounce monitoring and reset flows before launch. Follow the [admin runbook](ADMIN.md) to assign verified operators. Set the same private MFA_KEY on every instance before startup. [Enroll administrator accounts](SECURITY.md) before opening the dashboard. Set a support policy for account loss. Review privacy notices, data erasure, backup retention, Gemini transfers, third-party licenses including PyMuPDF and legal requirements before accepting real personal documents. Security review and peak-load testing are outstanding. The Linux parser runs in a constrained child process with a filtered environment, 90 second timeout, 768 MiB address space, 60 second soft CPU limit and at most one production upload parsing per instance. It is not a fully isolated malware sandbox. Use an independent sandbox and file scanning for hostile public uploads. The 20,000-source and one-million-character production extraction limits, analysis cap and OCR bounds still apply.

## Security monitor rollout

1. Stop previous writers and snapshot the database and private configuration. Avoid overlapping old and new workers during the initial audit migration. Test a copy before upgrading. Allow time to seal existing records.
2. For a new deployment set AUDIT_KEY in the Render secret settings before starting. Generate a dedicated value locally with Python secrets.token_urlsafe(48). Keep this identical on both instances and separate from MFA_KEY. If omitted in production the service derives a domain-specific key from MFA_KEY. Local development instead creates uploads/.audit-key. Preserve the same key source for the life of the database.
3. Connect the project repository in Render, select the supplied Blueprint, set the private PostgreSQL connection, origin, SMTP, MFA, audit and Gemini secrets, and review the cost of two instances. Start deployment manually. Check /api/v1/health over HTTPS and confirm the public API docs are disabled.
4. Verify a real mailbox in staging, grant the first administrator from a private service shell using python -m backend.manage_admin grant USERNAME and enroll 2FA. Confirm a regular user is denied and review /admin.html from the admin account. Verify the chain and save an external checkpoint using [the recovery guide](AUDIT.md). Validate mail delivery and consented live Gemini analysis before public traffic.
5. Roll back with a matching database snapshot, application release and keys. Reconcile events after the snapshot before reopening writes. Do not point old writers at the sealed database.

## Free Render deployment

Use render-free.yaml on deploy/security-monitor for a fresh free database and a single web instance in Singapore. Back up data before the database expires. Preserve Render-generated MFA_SEED and AUDIT_KEY. The Render URL supplies PUBLIC_ORIGIN automatically. Never use fresh keys for an existing database.

Set GEMINI_API_KEY, RESEND_API_KEY (sending only) and SMTP_FROM (verified sender address) privately in the web service environment. Resend uses HTTPS and receives recipients and email contents including verification links. After configuration set ALLOW_PENDING_INTEGRATIONS=false and redeploy. Until configured, missing email credentials disable email requests, and missing Gemini credentials disable live analysis. The free deployment is for evaluation, with cold starts and limited resources.
