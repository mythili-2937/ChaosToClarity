from io import BytesIO
from threading import Lock

import pymupdf
from docx import Document
from docx.text.paragraph import Paragraph
from fastapi import HTTPException

from ..schemas.document import Source
from ..utils.file_validator import validate
from ..utils.text_cleaner import clean

# PyMuPDF calls must never overlap within this server process.
_pdf_lock = Lock()


def pdf_pages(data):
    with _pdf_lock, pymupdf.open(stream=data, filetype="pdf") as pdf:
        if not pdf.is_pdf or pdf.needs_pass or not 0 < len(pdf) <= 500:
            raise HTTPException(400)
        for page in pdf:
            yield page.get_text("text", sort=True)


def paragraphs(doc):
    # Body and table paragraphs in XML order, including empty paragraphs.
    for node in doc.element.body.xpath(".//w:p"):
        yield Paragraph(node, doc).text


def extract(filename, data):
    try:
        kind = validate(filename, data)
        pdf = kind == "pdf"
        parts = pdf_pages(data) if pdf else paragraphs(Document(BytesIO(data)))
        sources = []
        total = 0
        warnings = []
        for number, raw in enumerate(parts, 1):
            total += len(raw)
            if total > 5_000_000 or number > 100_000:
                raise HTTPException(413)
            text = clean(raw)
            if pdf and not text:
                warnings.append(f"Page {number} has no readable text. OCR may be required.")
            sources.append(Source(original_text=raw, text=text,
                                  page_number=number if pdf else None,
                                  paragraph_number=None if pdf else number))
        if not any(item.text for item in sources):
            raise HTTPException(400)
        return kind, sources, warnings
    except HTTPException:
        raise
    except Exception:
        # Never pass parser diagnostics or document text to the client.
        raise HTTPException(400) from None
