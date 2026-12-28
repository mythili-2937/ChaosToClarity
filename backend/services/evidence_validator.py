"""Validate text and location together. Never repair a citation by guessing a page."""
import re
from ..schemas.evidence import Evidence


def cite(record, number, quote, index):
    if not 1 <= number <= len(record.sources):
        raise ValueError("Unknown source")
    source = record.sources[number - 1]
    raw = source.original_text
    quote = quote.strip()
    matched = ""
    if quote and quote in raw:
        matched = quote
    elif quote:
        # Retain the original source span, including PDF line breaks.
        tokens = list(re.finditer(r"\S+", raw))
        target = " ".join(quote.split())
        normalized = " ".join(t.group() for t in tokens)
        offset = normalized.find(target)
        if offset >= 0:
            cursor = 0
            for token in tokens:
                end = cursor + len(token.group())
                if cursor <= offset < end:
                    start = token.start() + offset - cursor
                if cursor < offset + len(target) <= end:
                    matched = raw[start:token.start() + offset + len(target) - cursor]
                    break
                cursor = end + 1
    return Evidence(id=f"EV_{index:03}", document_id=record.info.document_id,
                    page_number=source.page_number, paragraph_number=source.paragraph_number,
                    original_text=matched, verified=bool(matched))
