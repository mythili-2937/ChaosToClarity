# HTTP contracts

Base path /api/v1. Use same-origin requests. Swagger is available at /docs and machine-readable schemas at /openapi.json. Only health returns a live success response. All six other operations currently return 501, including requests without bodies. Their success shapes below are reserved.

| Method and path | Input | Intended success |
|---|---|---|
| GET /health | none | {"status":"ok","service":"ChaosToClarity","version":"0.1.0"} |
| POST /documents/upload | multipart/form-data field file | UploadResponse; DOCX page_count may be null |
| POST /documents/analyze | DocumentRef | Analysis |
| POST /eligibility/evaluate | ProfileRequest | Evaluation |
| POST /action-plan/generate | ProfileRequest | ActionPlan |
| GET /documents/{document_id}/preview | owner session and path ID | original document bytes |
| DELETE /documents/{document_id} | owner session and path ID | remove document and analysis, body unspecified |

JSON bodies use the same keys in JavaScript and Python. The profile object maps dynamic field names to JSON values. Unspecified list item types remain flexible pending module design. PDF evidence uses one-based page_number and DOCX uses one-based paragraph_number. Supply exactly one. Every requirement needs an evidence ID. Evidence authenticity is checked in a later module.

## Error envelope

```json
{"error":{"code":"NOT_IMPLEMENTED","message":"Document deletion is unavailable in C1.","details":null}}
```

Planned status vocabulary includes 200 success, 400 invalid request, 403 access denied, 404 missing document, 413 oversized upload, 415 unsupported type, 422 validation failure, 500 internal error, 501 unimplemented and 503 AI unavailable.

## Shared JSON field reference

Types come from the C1 models. JsonValue means any JSON value. Dates use YYYY-MM-DD.

### ActionItem 

| JSON key | Type | Required |
|---|---|---|
| id | string | yes |
| title | string | yes |
| description | string | yes |
| priority | high / medium / low | yes |
| deadline | date or null | no |
| status | pending / completed | no |
| evidence_ids | array of string | yes |

### ActionPlan 

| JSON key | Type | Required |
|---|---|---|
| document_id | string | yes |
| warnings | array of string | no |
| actions | array of ActionItem | yes |
| required_documents | array of JsonValue | yes |
| deadlines | array of JsonValue | yes |

### Analysis 

| JSON key | Type | Required |
|---|---|---|
| document_id | string | yes |
| warnings | array of string | no |
| document_type | string | yes |
| title | string | yes |
| summary | string | yes |
| requirements | array of Requirement | yes |
| hidden_conditions | array of JsonValue | yes |
| deadlines | array of JsonValue | yes |
| required_documents | array of JsonValue | yes |
| profile_questions | array of ProfileQuestion | yes |
| evidence | array of Evidence | yes |

### DocumentRef 

| JSON key | Type | Required |
|---|---|---|
| document_id | string | yes |

### EligibilityResult 

| JSON key | Type | Required |
|---|---|---|
| requirement_id | string | yes |
| status | satisfied / not_satisfied / needs_verification | yes |
| user_value | JsonValue | yes |
| expected_value | JsonValue | yes |
| explanation | string | yes |
| evidence_ids | array of string | yes |

### ErrorDetail 

| JSON key | Type | Required |
|---|---|---|
| code | string | yes |
| message | string | yes |
| details | JsonValue | no |

### ErrorResponse 

| JSON key | Type | Required |
|---|---|---|
| error | ErrorDetail | yes |

### Evaluation 

| JSON key | Type | Required |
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

| JSON key | Type | Required |
|---|---|---|
| document_id | string | yes |
| id | string | yes |
| page_number | integer or null | no |
| paragraph_number | integer or null | no |
| original_text | string | yes |
| verified | boolean | no |

### Health 

| JSON key | Type | Required |
|---|---|---|
| status | string | no |
| service | string | yes |
| version | string | no |

### ProfileQuestion 

| JSON key | Type | Required |
|---|---|---|
| id | string | yes |
| field | string | yes |
| label | string | yes |
| input_type | text / number / select / boolean / date | yes |
| required | boolean | yes |
| options | array of JsonValue | no |
| validation | object | no |

### ProfileRequest 

| JSON key | Type | Required |
|---|---|---|
| document_id | string | yes |
| profile | object | yes |

### Requirement 

| JSON key | Type | Required |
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

| JSON key | Type | Required |
|---|---|---|
| document_id | string | yes |
| warnings | array of string | no |
| filename | string | yes |
| file_type | pdf / docx | yes |
| page_count | integer or null | yes |
| character_count | integer | yes |
| status | string | yes |
