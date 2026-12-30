"""Load validated settings without changing the process environment."""
import os
import re
from typing import Literal
from pydantic import model_validator
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, SecretStr, field_validator

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
API_PREFIX = "/api/v1"
VERSION = "0.1.0"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, validate_default=True, hide_input_in_errors=True)

    APP_NAME: str = "ChaosToClarity"
    APP_ENV: Literal["development", "test", "production"] = "development"
    PUBLIC_ORIGIN: str = ""
    AUDIT_KEY: SecretStr = Field(default="", exclude=True, repr=False)
    MFA_KEY: SecretStr = Field(default="", exclude=True, repr=False)
    ALLOW_PENDING_INTEGRATIONS: bool = False
    RESEND_API_KEY: SecretStr = Field(default="", exclude=True, repr=False)
    SMTP_HOST: str = ""
    SMTP_USER: str = ""
    SMTP_PASSWORD: SecretStr = Field(default="", exclude=True, repr=False)
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_FROM: str = ""
    SITE_DAILY_ANALYSES: PositiveInt = 500
    SESSION_IDLE_SECONDS: int = Field(default=3600, ge=300, le=43200)
    SESSION_LIMIT: int = Field(default=5, ge=1, le=50)
    LOGIN_FAILURE_LIMIT: int = Field(default=5, ge=3, le=15)
    LOGIN_WINDOW_SECONDS: int = Field(default=600, ge=60, le=3600)
    LOGIN_LOCK_SECONDS: int = Field(default=900, ge=60, le=86400)
    DAILY_UPLOADS: PositiveInt = 10
    DAILY_ANALYSES: PositiveInt = 5
    USER_REQUESTS_PER_MINUTE: PositiveInt = 60
    DATABASE_URL: SecretStr = Field(default="", exclude=True, repr=False)

    @model_validator(mode="after")
    def production_config(self):
        if self.APP_ENV == "production" or self.MFA_KEY.get_secret_value():
            from cryptography.fernet import Fernet
            try:
                Fernet(self.MFA_KEY.get_secret_value().strip().encode())
            except (ValueError,TypeError):
                raise ValueError("Set a valid Fernet MFA_KEY") from None
        if self.RESEND_API_KEY.get_secret_value().strip():
            if not self.SMTP_FROM.strip():
                raise ValueError("Configure a verified sender in SMTP_FROM")
        elif (self.APP_ENV == "production" and not self.ALLOW_PENDING_INTEGRATIONS) or self.SMTP_HOST:
            if not all([self.SMTP_HOST.strip(), self.SMTP_USER.strip(), self.SMTP_FROM.strip(),
                        self.SMTP_PASSWORD.get_secret_value()]):
                raise ValueError("Configure SMTP_HOST, SMTP_USER, SMTP_FROM and SMTP_PASSWORD")
        if self.APP_ENV == "production":
            if not re.fullmatch(r"https://[a-z0-9][a-z0-9.-]*(?::[0-9]{1,5})?", self.PUBLIC_ORIGIN):
                raise ValueError("Set PUBLIC_ORIGIN to the lowercase HTTPS origin without trailing slash")
            if not self.DATABASE_URL.get_secret_value().startswith(("postgresql://", "postgres://", "sqlite:///")):
                raise ValueError("Set DATABASE_URL for persistent storage")
            if not self.ALLOW_PENDING_INTEGRATIONS and (not self.GEMINI_API_KEY.get_secret_value().strip() or not self.GEMINI_MODEL.strip()):
                raise ValueError("Production requires Gemini credentials and model")
        return self

    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = Field(default=8000, ge=1, le=65535)
    GEMINI_API_KEY: SecretStr = Field(default="", exclude=True, repr=False)
    GEMINI_MODEL: str = ""
    MAX_UPLOAD_SIZE_MB: PositiveInt = 10
    UPLOAD_DIR: Path = Path("uploads")
    DOCUMENT_TTL_MINUTES: PositiveInt = 60
    TESSERACT_CMD: str = "tesseract"
    OCR_PAGE_LIMIT: PositiveInt = 20
    REQUESTS_PER_MINUTE: PositiveInt = 120
    MAX_CONCURRENT_REQUESTS: PositiveInt = 6
    GEMINI_CONCURRENCY: PositiveInt = 2
    GEMINI_TIMEOUT_SECONDS: int = Field(default=30, ge=1, le=120)
    GEMINI_RETRIES: int = Field(default=2, ge=0, le=3)

    @field_validator("APP_NAME", "APP_HOST", "APP_ENV")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Setting cannot be blank")
        return value.strip()

    @field_validator("UPLOAD_DIR")
    @classmethod
    def private_directory(cls, path: Path) -> Path:
        target = (ROOT / path).resolve()
        if target.is_relative_to(FRONTEND.resolve()) or ROOT.is_relative_to(target):
            raise ValueError("Choose a dedicated directory outside the public frontend")
        return target


def load_settings(env_file: Path = ROOT / ".env") -> Settings:
    values = {**dotenv_values(env_file), **os.environ}
    if values.get("APP_ENV") == "test":
        raise ValueError("test mode is reserved for isolated test fixtures")
    if values.get("APP_ENV")=="production":
        if not values.get("PUBLIC_ORIGIN"):
            values["PUBLIC_ORIGIN"]=values.get("RENDER_EXTERNAL_URL","").rstrip("/")
        if not values.get("MFA_KEY") and len(values.get("MFA_SEED") or "")>=32:
            import base64, hmac
            raw=hmac.digest(values["MFA_SEED"].encode(),b"ChaosToClarity/MFA/v1","sha256")
            values["MFA_KEY"]=base64.urlsafe_b64encode(raw).decode()
    return Settings.model_validate({k: values[k] for k in Settings.model_fields if k in values})

ANALYSIS_CHARACTER_LIMIT = 200_000
