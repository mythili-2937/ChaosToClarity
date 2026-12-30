"""Explicit opt-in, one synthetic PDF, one live request, no document logging."""
from tempfile import TemporaryDirectory
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient
from backend.config import load_settings
from backend.main import create_app
from backend.services.protection import ProviderFailure


def main():
    settings = load_settings()
    if not settings.GEMINI_API_KEY.get_secret_value().strip() or not settings.GEMINI_MODEL.strip():
        raise SystemExit("Set GEMINI_MODEL and GEMINI_API_KEY in your private .env first.")
    notice = "Synthetic scholarship notice. Applicants must have a minimum CGPA of 7.5."
    print("Test PDF: fictional scholarship with one minimum CGPA rule.")
    if input("Send this synthetic text to Google Gemini once? API charges may apply. Type YES: ") != "YES":
        raise SystemExit("Cancelled. No request sent.")
    with TemporaryDirectory() as root, pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 70), notice)
        settings = settings.model_copy(update={"APP_ENV": "test", "UPLOAD_DIR": Path(root), "GEMINI_RETRIES": 0})
        with TestClient(create_app(settings), raise_server_exceptions=False) as client:
            base = "/api/v1/documents/"
            upload = client.post(base + "upload", files={"file": ("check.pdf", pdf.tobytes())})
            if not upload.is_success:
                raise SystemExit("Local upload failed.")
            print("Sample PDF uploaded and extracted.")
            response = client.post(base + "analyze", headers={"X-Gemini-Consent": "yes"},
                                   json={"document_id": upload.json()["document_id"]})
            if not response.is_success:
                code = response.json().get("error", {}).get("code")
                raise SystemExit(code if code in ProviderFailure.messages else "Analysis failed.")
            result = response.json()
            verified = {e["id"] for e in result["evidence"] if e["verified"]}
            rules = [r for r in result["requirements"] if r["operator"] == "gte"
                     and r["expected_value"] == 7.5 and verified.intersection(r["evidence_ids"])]
            if result["demo"] or len(rules) != 1 or not isinstance(result["risks"], list):
                raise SystemExit("Expected one verified minimum CGPA rule from live analysis.")
            print("Analysis and evidence verified. Risk count", len(result["risks"]))
            for value, expected in [(6, "eligibility_gap_detected"),
                                    (7.5, "meets_extracted_requirements")]:
                body = {"document_id": result["document_id"], "profile": {rules[0]["field"]: value}}
                decision = client.post("/api/v1/eligibility/evaluate", json=body)
                if not decision.is_success or decision.json()["overall_status"] != expected:
                    raise SystemExit("Unexpected eligibility result.")
                plan = client.post("/api/v1/action-plan/generate", json=body)
                if not plan.is_success or not isinstance(plan.json()["actions"], list):
                    raise SystemExit("Action plan failed.")
            print("PASS: analysis, evidence, eligibility boundary and action plans.")


if __name__ == "__main__":
    main()
