"""Load validated settings without changing the process environment."""
import os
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
    APP_ENV: str = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = Field(default=8000, ge=1, le=65535)
    GEMINI_API_KEY: SecretStr = Field(default="", exclude=True, repr=False)
    GEMINI_MODEL: str = ""
    MAX_UPLOAD_SIZE_MB: PositiveInt = 10
    UPLOAD_DIR: Path = Path("uploads")
    DOCUMENT_TTL_MINUTES: PositiveInt = 60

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
    return Settings.model_validate({k: values[k] for k in Settings.model_fields if k in values})

ANALYSIS_CHARACTER_LIMIT = 200_000
