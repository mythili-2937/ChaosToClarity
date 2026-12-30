"""One supervised parser per production upload. No credentials in child environment."""
import json
import os
import subprocess
import sys
from threading import BoundedSemaphore

from fastapi import HTTPException
from pydantic import TypeAdapter

from ..config import ROOT, Settings
from ..schemas.document import Source
from .document_extractor import extract

slots = BoundedSemaphore(1)
sources = TypeAdapter(list[Source])


def process_upload(name, data, settings):
    if settings.APP_ENV != "production":
        return extract(name, data, settings)
    if not slots.acquire(blocking=False):
        raise HTTPException(429, headers={"Retry-After": "5"})
    try:
        header = json.dumps([name, settings.OCR_PAGE_LIMIT, settings.TESSERACT_CMD]).encode()
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "backend.services.parser_worker"],
            cwd=ROOT, env={k: v for k, v in os.environ.items() if k.upper() in {
                "PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "TESSDATA_PREFIX", "OMP_THREAD_LIMIT"}},
            input=header + b"\n" + data, timeout=90, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, check=True)
        result = json.loads(proc.stdout)
        if "error" in result:
            raise HTTPException(result["error"], detail=result.get("detail"))
        return result["kind"], sources.validate_python(result["sources"]), result["warnings"]
    except (subprocess.SubprocessError, ValueError, OSError):
        raise HTTPException(400, detail="parser_limit") from None
    finally:
        slots.release()


def main():
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    name, limit, command = json.loads(sys.stdin.buffer.readline())
    try:
        kind, parts, warnings = extract(name, sys.stdin.buffer.read(),
                                        Settings(OCR_PAGE_LIMIT=limit, TESSERACT_CMD=command))
        if len(parts) > 20000 or sum(len(p.original_text) for p in parts) > 1000000:
            raise HTTPException(413)
        result = dict(kind=kind, sources=sources.dump_python(parts), warnings=warnings)
    except HTTPException as exc:
        result = dict(error=exc.status_code, detail=exc.detail)
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode())


if __name__ == "__main__":
    main()
