from backend.config import load_settings
from backend.services.mail import deliver
import httpx

def test_render_env(tmp_path,monkeypatch):
    for name in ("MFA_KEY","PUBLIC_ORIGIN","GEMINI_API_KEY","SMTP_HOST"):
        monkeypatch.delenv(name,raising=False)
    for name,value in dict(APP_ENV="production",ALLOW_PENDING_INTEGRATIONS="true",
            DATABASE_URL="postgresql://example",RENDER_EXTERNAL_URL="https://test.onrender.com",
            MFA_SEED="x"*48).items():
        monkeypatch.setenv(name,value)
    cfg=load_settings(tmp_path/"missing")
    assert cfg.PUBLIC_ORIGIN=="https://test.onrender.com"
    assert cfg.MFA_KEY.get_secret_value()==load_settings(tmp_path/"missing").MFA_KEY.get_secret_value()
    monkeypatch.setenv("RESEND_API_KEY","synthetic")
    monkeypatch.setenv("SMTP_FROM","sender@example.org")
    def send(url,headers,json,timeout):
        assert url=="https://api.resend.com/emails" and headers["Authorization"]=="Bearer synthetic"
        assert json["to"]==["sample@example.org"] and "#verify=example" in json["text"]
        return httpx.Response(200,request=httpx.Request("POST",url))
    monkeypatch.setattr(httpx,"post",send)
    deliver(load_settings(tmp_path/"missing"),"sample@example.org","verify","example")
