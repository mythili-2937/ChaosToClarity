from io import BytesIO
from threading import Lock

import pymupdf
from docx import Document
from docx.text.paragraph import Paragraph
from fastapi import HTTPException

from ..schemas.document import Source
from ..config import Settings
from .ocr import recognize
from ..utils.file_validator import validate
from ..utils.text_cleaner import clean

# PyMuPDF calls must never overlap within this server process.
_pdf_lock = Lock()
# Malformed PDF diagnostics may contain user-supplied strings.
pymupdf.TOOLS.mupdf_display_errors(False)
pymupdf.TOOLS.mupdf_display_warnings(False)


def pdf_pages(data, settings, warnings):
    attempts = 0
    with _pdf_lock, pymupdf.open(stream=data, filetype="pdf") as pdf:
        if not pdf.is_pdf or pdf.needs_pass or not 0 < len(pdf) <= 500:
            raise HTTPException(400)
        for number in range(1, len(pdf) + 1):
            prefix = f"Page {number}: "
            try:
                page = pdf[number - 1]
                raw = page.get_text("text", sort=True)
                images = page.get_image_info()
                large_image = any(pymupdf.Rect(i["bbox"]).get_area() >
                                  page.rect.get_area() * .35 for i in images)
            except Exception:
                warnings.append(prefix + "Could not read this page.")
                yield "", "unreadable", True
                continue
            damaged = raw.count("�") > len(raw) * .02
            sparse = len(raw.strip()) < 80
            if raw.strip() and not damaged and not (large_image and sparse):
                if large_image:
                    warnings.append(prefix + "Large embedded image. Check for missing image text.")
                yield raw, "text", large_image
                continue
            if not raw.strip() and not images and not page.get_contents():
                warnings.append(prefix + "Empty page.")
                yield "", "empty", True
                continue
            if attempts >= settings.OCR_PAGE_LIMIT:
                warnings.append(prefix + "OCR page limit reached. Text may be missing.")
                yield raw, "text", True
                continue
            attempts += 1
            try:
                scanned, uncertain = recognize(page, settings.TESSERACT_CMD)
                if not scanned.strip() or (not damaged and len(scanned.strip()) < len(raw.strip())):
                    raise ValueError
                warnings.append(prefix + ("Low-confidence OCR. Check the original." if uncertain
                                          else "OCR used. Verify names, numbers and dates."))
                yield scanned, "ocr", uncertain
            except FileNotFoundError:
                warnings.append(prefix + "Tesseract unavailable. Image text is missing.")
                yield raw, "unreadable", True
            except Exception:
                warnings.append(prefix + "OCR failed or unreadable. Text may be missing.")
                yield raw, "unreadable", True


def paragraphs(doc):
    # Body and table paragraphs in XML order, including empty paragraphs.
    for node in doc.element.body.xpath(".//w:p"):
        yield Paragraph(node, doc).text


def extract(filename, data, settings=None):
    try:
        kind = validate(filename, data)
        pdf = kind == "pdf"
        warnings = []
        parts = pdf_pages(data, settings or Settings(), warnings) if pdf else (
            (value, "text", False) for value in paragraphs(Document(BytesIO(data))))
        sources = []
        total = 0
        for number, (raw, method, incomplete) in enumerate(parts, 1):
            total += len(raw)
            if total > 5_000_000 or number > 100_000:
                raise HTTPException(413)
            text = clean(raw)
            sources.append(Source(method=method, incomplete=incomplete, original_text=raw, text=text,
                                  page_number=number if pdf else None,
                                  paragraph_number=None if pdf else number))
        if not any(item.text for item in sources):
            raise HTTPException(400, "ocr_missing" if any("unavailable" in w for w in warnings) else "unreadable")
        return kind, sources, warnings
    except HTTPException:
        raise
    except Exception:
        # Never pass parser diagnostics or document text to the client.
        raise HTTPException(400) from None
