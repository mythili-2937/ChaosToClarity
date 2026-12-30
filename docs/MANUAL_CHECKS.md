# Manual acceptance checklist

Use fictional documents. Avoid personal credentials in screenshots, terminal output and test fixtures.

- [ ] Extract the ZIP into a writable folder. Install dependencies and select .venv. Start with F5 and check /api/v1/health and /docs.
- [ ] Without .env, use Try Demo for all three samples. Confirm the demo label on profile, dashboard and report. Delete the active sample before switching.
- [ ] In the scholarship demo use 6 and 150000. Simulate 9. Compare the score gap, reset, and verify the downloaded PDF still lists 6.
- [ ] Inspect highlighted quotations, original PDF layout, next page and Escape. For DOCX compare paragraph numbers and download the original.
- [ ] Upload a searchable PDF, a scanned English PDF and a mixed file. Compare warnings and page numbers with the actual files. Test an empty page and a locked or oversized file.
- [ ] With Tesseract disabled, confirm partial warnings and rejection of fully unreadable scans. Restore configuration afterwards.
- [ ] Configure the intended Gemini model privately. Confirm explicit consent is required. With a permitted public file verify the live summary, thresholds and quoted text manually.
- [ ] Check ambiguous clauses, alternative routes, optional rules, inconsistent bounds and expired dates. Confirm uncertain rules are flagged.
- [ ] Compare all report pages to the actual dashboard. Inspect headers, page breaks, evidence, dates, actions and disclaimer. Keep or remove downloaded copies separately.
- [ ] Check keyboard navigation and narrow mobile screens. Inspect actual phone behaviour, PDF viewing and download prompts.
- [ ] In an independent browser session verify the original preview is denied. Delete or expire the record and confirm the link stops working.
- [ ] Before hosting, verify HTTPS, secrets, alerting, OCR availability, upload controls and one-worker settings.
