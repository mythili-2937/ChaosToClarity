"""Single-process, bounded, ephemeral storage. No filenames are used as paths."""
from dataclasses import dataclass
from secrets import compare_digest, token_urlsafe
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException

from ..schemas.analysis import Analysis
from ..schemas.document import Source, UploadResponse


@dataclass
class Record:
    owner: str
    expires: float
    info: UploadResponse
    data: bytes
    sources: list[Source]
    analysis: Analysis | None = None
    analyzing: bool = False


class DocumentStore:
    """Called only on the event loop. Restarting clears all records."""
    def __init__(self, ttl_minutes):
        self.ttl = ttl_minutes * 60
        self.records = {}

    def purge(self):
        now = monotonic()
        for key in list(self.records):
            if self.records[key].expires <= now:
                del self.records[key]

    def save(self, cookie, filename, data, kind, sources, warnings):
        self.purge()
        if len(self.records) >= 16:
            raise HTTPException(503)
        owner = cookie if any(r.owner == cookie for r in self.records.values()) else token_urlsafe(32)
        ocr = [s.page_number for s in sources if s.method == "ocr"]
        partial = [s.page_number for s in sources if s.incomplete and s.page_number]
        info = UploadResponse(
            quality="partial" if partial else "review OCR" if ocr else "readable",
            ocr_pages=ocr, incomplete_pages=partial,
            document_id="doc_" + uuid4().hex, filename=filename, file_type=kind,
            character_count=sum(len(s.text) for s in sources),
            page_count=len(sources) if kind == "pdf" else None,
            status="extracted", warnings=warnings,
        )
        self.records[info.document_id] = Record(owner, monotonic() + self.ttl, info, data, sources)
        return info, owner

    def get(self, key, cookie):
        self.purge()
        record = self.records.get(key)
        if record is None:
            raise HTTPException(404)
        if not cookie or not cookie.isascii() or not compare_digest(cookie, record.owner):
            raise HTTPException(403)
        return record

    def delete(self, key, cookie):
        self.get(key, cookie)
        del self.records[key]
