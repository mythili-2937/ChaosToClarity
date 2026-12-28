# HTTP contracts

Base path /api/v1. Use same-origin requests. Swagger is available at /docs and machine-readable schemas at /openapi.json. All nine operations are active. [Download the OpenAPI specification](openapi.json) for client tooling.

| Method and path | Input | Intended success |
|---|---|---|
| GET /health | none | {"status":"ok","service":"ChaosToClarity","version":"0.1.0"} |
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

POST /documents/upload uses multipart field file and returns UploadResponse with an HttpOnly SameSite Strict ctc_session cookie. Send the same cookie on preview and deletion. PDF preview is inline and DOCX is an attachment. Missing and expired IDs return 404, another owner gets 403. A successful DELETE returns 200. Character counts sum cleaned source lengths without inserted separators.

The default file limit is 10 MiB plus 64 KiB multipart overhead. DOCX archives are limited to 2,000 entries and 50 MiB uncompressed. Extraction is bounded to 500 PDF pages, 100,000 paragraphs and five million raw characters. Oversize requests return 413. Unsupported formats return 415. Invalid, locked and textless documents return 400. Missing fields return 422. At capacity the server returns 503.

## B3 and B4

Use the upload session cookie for both POST operations. For /documents/analyze send {"document_id":"doc_id_from_upload"} with the additional X-Gemini-Consent header set to yes after permission. A missing consent header returns 403. Successful output is cached until deletion or expiry.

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
