import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from backend.services import ai_analyzer as ai
from backend.config import Settings
from .test_analysis import draft


@pytest.mark.parametrize("status,body,reason", [
    (400, "responseJsonSchema too many states", "AI_SCHEMA"),
    (400, "input token limit", "AI_SIZE"),
    (400, "API_KEY_INVALID", "AI_KEY"),
    (200, "malformed", "AI_VALIDATION"),
])
def test_sdk_contract_and_redaction(monkeypatch, caplog, status, body, reason):
    sent = []
    def send(self, request, **kwargs):
        sent.append(json.loads(request.content)["generationConfig"])
        error = {"error": {"code": status, "status": "INVALID_ARGUMENT",
                           "message": body + " secret-canary"}}
        ok = {"candidates": [{"content": {"parts": [{"text": "secret-canary"}]}}]}
        return httpx.Response(status, request=request, json=ok if status == 200 else error)

    monkeypatch.setattr(httpx.Client, "send", send)
    settings = Settings(GEMINI_API_KEY="key-canary", GEMINI_MODEL="gemini-3.5-flash-lite")
    with pytest.raises(ai.ProviderFailure) as failure:
        ai.generate(settings, "document-canary")
    assert failure.value.code == reason and len(sent) == 1
    assert reason in caplog.text and "canary" not in caplog.text
    config = sent[0]
    assert config["temperature"] == 0 and config["responseMimeType"] == "application/json"
    schema = config["responseJsonSchema"]
    assert "maxItems" not in json.dumps(schema)
    assert set(schema["properties"]) == {"title", "document_type", "summary", "requirements"}


def test_local_limit():
    d = draft()
    d["requirements"] *= 101
    with pytest.raises(ai.ValidationError):
        ai.Draft(**d)


def test_ocr_payload(monkeypatch):
    source = SimpleNamespace(original_text="  text\x00 ", text="text", method="ocr")
    record = SimpleNamespace(info=SimpleNamespace(character_count=4),
                             sources=[SimpleNamespace(text=""), source])
    def inspect(settings, payload):
        assert json.loads(payload) == [{"source_number": 2, "text": "text"}]
        raise ai.ProviderFailure("AI_CONFIG")
    monkeypatch.setattr(ai, "generate", inspect)
    with pytest.raises(ai.ProviderFailure):
        ai.analyze(None, record)
    record.sources = [SimpleNamespace(text="xx")] * 100000
    record.info.character_count = 200000
    with pytest.raises(HTTPException) as exc:
        ai.analyze(None, record)
    assert exc.value.status_code == 413


def test_verification_workflow(monkeypatch, capsys):
    import verify_gemini
    monkeypatch.setattr(verify_gemini, "load_settings", lambda: Settings(
        GEMINI_API_KEY="dummy", GEMINI_MODEL="test"))
    monkeypatch.setattr("builtins.input", lambda _: "YES")
    calls = []

    def synthetic(settings, payload):
        calls.append(settings.GEMINI_RETRIES)
        rule = draft()
        rule["requirements"][0].update(field="cgpa", values=["7.5"], unit="",
                                       quote="minimum CGPA of 7.5")
        return ai.Draft(**rule)

    monkeypatch.setattr(ai, "once", synthetic)
    verify_gemini.main()
    assert calls == [0]
    assert "PASS:" in capsys.readouterr().out
