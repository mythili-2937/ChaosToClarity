# HTTP contracts

Base path /api/v1. Use same-origin requests. In development Swagger is available at /docs and machine-readable schemas at /openapi.json. Account authentication is required for document and decision routes. [Download the OpenAPI specification](openapi.json) for client tooling.

| Method and path | Input | Intended success |
|---|---|---|
| GET /admin/overview | days, 1–90 | Aggregate trends, site usage, member counts, defaults and recent changes |
| GET /admin/users | search and page | Username matches, role, status and daily quotas |
| POST /admin/limits | uploads, analyses, site_limit | Set shared daily defaults |
| POST /admin/limits/inherit | none | Restore deployment settings |
| POST /admin/users/{uid}/limits | uploads, analyses | Set individual daily quotas |
| POST /admin/users/{uid}/actions/{action} | suspend, reactivate, logout, inherit or reset | Apply audited action |
| POST /account/request-verification | email | 202, queue registration link |
| POST /account/register | username, password, token | Verify address, create account and session |
| POST /account/request-link | signed-in legacy member, email | 202, request recovery address verification |
| POST /account/verify-email | signed-in member, token, current password in password | Attach verified address |
| POST /account/forgot-password | email | 202, generic response |
| POST /account/reset-password | token, new password in password | Replace password and revoke all sessions |
| POST /account/login | username and password | Sign in and rotate local session |
| POST /account/logout | none | Revoke current session |
| GET /account/me | session cookie | Username, quota counters, UTC reset and active document metadata |
| DELETE /account/me | password | Delete account, sessions and documents |
| GET /health | none | {"status":"ok","service":"ChaosToClarity","version":"0.1.0"} |
| POST /documents/demo/{name} | scholarship, welfare or internship | Account-owned ReviewSnapshot with pre-analysed sample |
| POST /reports/decision | ReportRequest | Private PDF attachment |
| GET /config | none | Public upload size, lifetime, text limit and analysis configuration flag |
| GET /documents/{document_id} | owner session and path ID | File metadata, cached analysis or null, remaining seconds and analyzing flag |
| POST /documents/upload | multipart/form-data field file | UploadResponse; DOCX page_count may be null |
| POST /documents/analyze | DocumentRef | Analysis |
| POST /eligibility/evaluate | ProfileRequest | Evaluation |
| POST /action-plan/generate | ProfileRequest | ActionPlan |
| GET /documents/{document_id}/preview | owner session and path ID | original document bytes |
| DELETE /documents/{document_id} | owner session and path ID | remove document and analysis, JSON with document_id and status deleted |

JSON bodies use the same keys in JavaScript and Python. The profile object maps dynamic field names to JSON values. Unspecified list item types remain flexible pending module design. PDF evidence uses one-based page_number and DOCX uses one-based paragraph_number. Supply exactly one. Every requirement needs an evidence ID. Verification confirms a quotation occurs at that location, not that its interpretation is correct.

## Error envelope

```json
{"error":{"code":"NOT_FOUND","message":"Resource not found.","details":null}}
```

Responses include 200 success, 400 invalid request, 403 access denied, 404 missing document, 413 oversized upload, 415 unsupported type, 422 validation failure, 500 internal error, 409 analysis required or in progress and 503 AI unavailable.

## B2 document lifecycle

POST /documents/upload uses multipart field file and returns UploadResponse after authentication. Login and registration set the HttpOnly SameSite Strict ctc_account cookie. Send this cookie on preview and deletion. PDF preview is inline and DOCX is an attachment. Missing and expired IDs return 404, another owner also gets 404. A successful DELETE returns 200. Character counts sum cleaned source lengths without inserted separators.

The default file limit is 10 MiB plus 64 KiB multipart overhead. DOCX archives are limited to 2,000 entries and 50 MiB uncompressed. Extraction is bounded to 500 PDF pages, 100,000 paragraphs and five million raw characters. Oversize requests return 413. Unsupported formats return 415. Invalid, locked and textless documents return 400. Missing fields return 422. At capacity the server returns 503.

## B3 and B4

Use the account session cookie for both POST operations. For /documents/analyze send {"document_id":"doc_id_from_upload"} with the additional X-Gemini-Consent header set to yes after permission. A missing consent header returns 403. Successful output is cached until deletion or expiry.

For /eligibility/evaluate send {"document_id":"doc_id_from_upload","profile":{"score":8}} replacing score with a returned question field. Supply JSON numbers, booleans, text or YYYY-MM-DD dates. Scalar answers assume the question's unit. Explicit quantities can use {"value":8,"unit":"points"}. Unknown fields cannot change server rules. Absent analysis returns 409. Unverified quotes and uncertain conditions require manual verification.

## Conditions and actions

After analysis, POST /api/v1/action-plan/generate with the same JSON as evaluation and the same session cookie. No second Gemini request is needed. The server recomputes eligibility for every request. Client-supplied results cannot override stored requirements.

The returned actions contain status, priority, a nullable ISO deadline and evidence_ids. Join those IDs to the evidence array in the analysis response. For PDF use the preview URL with #page=N. For DOCX download the original and find the quoted paragraph, counting empty and table paragraphs. An unverified reference has no displayed quote and requires manual review. A null date_value leaves the original wording available for checking.

### Local request sequence

Start the server first. This Python example sends the extracted contents of a synthetic file to Google only if you enter yes. Replace sample.pdf with your public test file. Use a configured Gemini key.

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/", timeout=90) as client:
    with open("sample.pdf", "rb") as file:
        upload = client.post("documents/upload", files={"file": file}).raise_for_status().json()
    ref = {"document_id": upload["document_id"]}
    try:
        if input("Send extracted text to Gemini? ") == "yes":
            analysis = client.post("documents/analyze", json=ref,
                                   headers={"X-Gemini-Consent": "yes"}).raise_for_status().json()
            print(analysis["profile_questions"])
            payload = {**ref, "profile": {}}  # Missing answers prompt verification.
            for path in ("eligibility/evaluate", "action-plan/generate"):
                print(client.post(path, json=payload).raise_for_status().json())
    finally:
        client.delete("documents/" + ref["document_id"]).raise_for_status()
```

## Shared JSON fields

### ActionItem

| Field | Type | Required |
|---|---|---|
| id | string | yes |
| title | string | yes |
| description | string | yes |
| priority | high / medium / low | yes |
| deadline | date or null | no |
| status | pending / completed | no |
| evidence_ids | array of string | yes |

### ActionPlan

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |
| warnings | array of string | no |
| actions | array of ActionItem | yes |
| required_documents | array of Finding | yes |
| deadlines | array of Deadline | yes |

### Analysis

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |
| warnings | array of string | no |
| document_type | string | yes |
| title | string | yes |
| summary | string | yes |
| requirements | array of Requirement | yes |
| hidden_conditions | array of Finding | yes |
| deadlines | array of Deadline | yes |
| required_documents | array of Finding | yes |
| profile_questions | array of ProfileQuestion | yes |
| evidence | array of Evidence | yes |

### Deadline

| Field | Type | Required |
|---|---|---|
| text | string | yes |
| evidence_ids | array of string | yes |
| date_value | date or null | no |

### Deletion

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |
| status | deleted | yes |

### DocumentRef

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |

### EligibilityResult

| Field | Type | Required |
|---|---|---|
| requirement_id | string | yes |
| status | satisfied / not_satisfied / needs_verification | yes |
| user_value | JsonValue | yes |
| expected_value | JsonValue | yes |
| explanation | string | yes |
| evidence_ids | array of string | yes |

### ErrorDetail

| Field | Type | Required |
|---|---|---|
| code | string | yes |
| message | string | yes |
| details | JsonValue | no |

### ErrorResponse

| Field | Type | Required |
|---|---|---|
| error | ErrorDetail | yes |

### Evaluation

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |
| warnings | array of string | no |
| overall_status | meets_extracted_requirements / eligibility_gap_detected / needs_verification | yes |
| total_requirements | integer | yes |
| satisfied | integer | yes |
| not_satisfied | integer | yes |
| needs_verification | integer | yes |
| results | array of EligibilityResult | yes |

### Evidence

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |
| id | string | yes |
| page_number | integer or null | no |
| paragraph_number | integer or null | no |
| original_text | string | yes |
| verified | boolean | no |

### Finding

| Field | Type | Required |
|---|---|---|
| text | string | yes |
| evidence_ids | array of string | yes |

### Health

| Field | Type | Required |
|---|---|---|
| status | ok | no |
| service | string | yes |
| version | string | no |

### ProfileQuestion

| Field | Type | Required |
|---|---|---|
| id | string | yes |
| field | string | yes |
| label | string | yes |
| input_type | text / number / select / boolean / date | yes |
| required | boolean | yes |
| options | array of JsonValue | no |
| validation | object | no |

### ProfileRequest

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |
| profile | object | yes |

### Requirement

| Field | Type | Required |
|---|---|---|
| id | string | yes |
| field | string | yes |
| description | string | yes |
| operator | gte / lte / gt / lt / eq / neq / in / not_in / exists / manual_review | yes |
| expected_value | JsonValue | yes |
| unit | string or null | no |
| mandatory | boolean | yes |
| evidence_ids | array of string | yes |

### UploadResponse

| Field | Type | Required |
|---|---|---|
| document_id | string | yes |
| warnings | array of string | no |
| filename | string | yes |
| file_type | pdf / docx | yes |
| page_count | integer or null | yes |
| character_count | integer | yes |
| status | extracted | yes |

## F5 · Source text preview

GET /api/v1/documents/{document_id}/preview retains the binary response by default. Append ?source=1 for the first PDF page or DOCX paragraph. The JSON response contains number, total, kind (page or paragraph) and text. Positions start at one and include blank sources. The same owner cookie is required. A nonpositive position returns 422, a missing position beyond the document returns 404 and a different session returns 403. Source responses use private, no-store.

## C2 · Session recovery

GET /api/v1/config returns max_upload_size_mb, document_ttl_minutes, analysis_character_limit and analysis_configured. The boolean indicates both fields are present. It does not validate the credentials, model or quota. The endpoint returns no secrets.

GET /api/v1/documents/{document_id} returns a private, uncached ReviewSnapshot with file, analysis, remaining_seconds and analyzing. It never triggers inference, refreshes the expiry deadline or stores profile answers. Missing, expired and deleted records return 404. An invalid owner cookie returns 403. The session cookie path is /api/v1.

## Advanced edition

- POST /api/v1/documents/demo/scholarship creates a account-owned record from a bundled PDF and its validated rules. Substitute welfare or internship. No request body. Unknown names return 404. Keep the session cookie and use file.document_id with existing operations. Both file.demo and analysis.demo are true. Demo access never sends data to Gemini.
- POST /api/v1/reports/decision accepts {"document_id":"doc_id_from_upload","profile":{"cgpa":6,"income":150000},"completed":["action0","doc0"]}. The optional completion keys use zero-based positions in the original plan. Send the actual profile. Only rule-linked answers are printed. Each report answer is limited to 512 characters, with at most 100 fields. The response is an application/pdf attachment with private, no-store caching. The file is generated in memory. No owner access returns 403, an expired record returns 404, missing analysis returns 409 and invalid input returns 422.
- POST /api/v1/eligibility/evaluate also handles hypothetical comparisons. The browser sends an isolated, temporary profile. This endpoint never invokes Gemini. Strict comparisons require crossing a boundary even when the numeric distance is zero.
- UploadResponse adds quality (readable, review OCR or partial), ocr_pages, incomplete_pages and demo. Pages are one-based. OCR_UNAVAILABLE and NO_TEXT are HTTP 400 failures when no usable text remains.
- Analysis adds analysis_date, incomplete, demo and risks. Each risk contains category, severity, explanation, next_action and evidence_ids. Resolve IDs through evidence. Empty IDs or unverified evidence indicate a missing citation. Never infer missing quotations.
- HTTP 429 RATE_LIMIT or BUSY includes Retry-After seconds. Provider failures return HTTP 503 and one of AI_CONFIG, AI_KEY, AI_MODEL, AI_QUOTA, AI_TIMEOUT, AI_TEMPORARY, AI_RESPONSE or AI_REQUEST. Retry later for transient errors. Check credentials and provider permissions privately.

See [email lifecycle](EMAIL.md) for expiry and throttling. Link requests return accepted and local_preview. Invalid or consumed tokens return 400.

Admin endpoints require an active admin session. Unauthenticated requests return 401. Ordinary accounts receive 403. Account responses include is_admin. See [admin guide](ADMIN.md).

## Account security

- POST /account/login accepts username and password. HTTP 401 SECOND_FACTOR means resubmit both with code. No session is issued until both checks pass. INVALID_CODE rejects used or incorrect codes.
- GET /account/security returns enabled, remaining, sessions and events for the signed-in user. GET /account/me includes two_factor and admin_requires_2fa.
- POST /account/security/setup requires password. Use the private secret or QR data URL in the response to pair an app. POST /account/security/enable requires password and code. Save the returned codes immediately.
- POST /account/security/regenerate and /account/security/disable require password and code. POST /account/security/password takes password, new_password and code when enabled. DELETE /account/me also requires code when enabled.
- POST /account/security/sessions/{device_id} revokes another session belonging to the caller. Use others for all other sessions.
- GET /admin/overview includes aggregate security counts. Production admin routes return HTTP 403 ADMIN_MFA until enrolled.

Never log security request bodies or responses. See [security guide](SECURITY.md).

## Login protection under /api/v1

POST /account/login returns HTTP 429 with error.code LOGIN_LOCKED and Retry-After in seconds during a temporary lock. GET /account/security adds locked_until (Unix seconds or null), alerts_enabled (verified address) and local_preview (local mail mode). The events array includes unusual login reasons. POST /admin/users/{uid}/actions/unlock clears the target member’s login guard under existing admin permissions. It does not reactivate a suspended member.

## Device and session endpoints under /api/v1/account/security

All requests require an active session. GET the base path for trusted browser records, session last_seen, effective expiry, trusted status, idle seconds and limit. Browser and session times use Unix seconds.

- POST /trust takes password and optional code (required with 2FA), sets an HttpOnly browser cookie and returns an empty codes array. At ten active approvals, forget a browser first.
- POST /devices/{ref} removes an owned approval and its linked remote sessions. Returns revoked true or HTTP 404 for unknown or unowned references.
- GET /audit?page=1&search=browser returns events and a more flag. Each event has stamp in Unix milliseconds, kind, device and network. Search only event names. Use pages of 50, newest first. Avoid personal data in search terms.

## GET /api/v1/admin/security

Requires a current administrator session and production 2FA. Returns no-store JSON with stamp in Unix milliseconds, denied (password or factor failures), unusual, locks, current exhausted mail failures and up to 25 recent events (stamp, source, kind). Counts cover 15 minutes except mail failures. Set verify=true to return integrity with valid, checked, retained and stamp. Otherwise integrity is null. On mismatch checked and retained describe only the verified prefix. Monitoring requests do not extend the idle timeout.
