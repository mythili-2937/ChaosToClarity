from os import getenv
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
FRONTEND = ROOT / "frontend"
APP_NAME = getenv("APP_NAME", "ChaosToClarity")
APP_ENV = getenv("APP_ENV", "development")
APP_HOST = getenv("APP_HOST", "127.0.0.1")
APP_PORT = int(getenv("APP_PORT", "8000"))
GEMINI_API_KEY = getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = getenv("GEMINI_MODEL", "")
MAX_UPLOAD_SIZE_MB = int(getenv("MAX_UPLOAD_SIZE_MB", "10"))
UPLOAD_DIR = (ROOT / getenv("UPLOAD_DIR", "uploads")).resolve()
DOCUMENT_TTL_MINUTES = int(getenv("DOCUMENT_TTL_MINUTES", "60"))
