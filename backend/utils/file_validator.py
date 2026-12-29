from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, is_zipfile

from fastapi import HTTPException


def validate(filename: str, data: bytes) -> str:
    if not filename or any(c in "/\\:" or ord(c) < 32 for c in filename) or len(filename) > 255:
        raise HTTPException(400)
    kind = Path(filename).suffix.lower()
    if kind not in (".pdf", ".docx"):
        raise HTTPException(415)
    if not data:
        raise HTTPException(400)
    if kind == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise HTTPException(415)
        return "pdf"
    if not is_zipfile(BytesIO(data)):
        raise HTTPException(415)
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 2000 or sum(i.file_size for i in entries) > 50 * 1024**2:
            raise HTTPException(413)
        names = set(archive.namelist())
        if not {"[Content_Types].xml", "word/document.xml"} <= names:
            raise HTTPException(415)
        if len(names) != len(entries) or any(
            i.flag_bits & 1 or i.filename.lower().endswith("vbaproject.bin") for i in entries
        ):
            raise HTTPException(400)
    return "docx"
