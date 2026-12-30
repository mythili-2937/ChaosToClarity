"""Conservative English cue detection over source clauses, independent of model output."""
import re
from datetime import datetime
from ..schemas.analysis import Deadline, Finding
from .evidence_validator import cite

EXCEPTION = re.compile(
    r"\b(unless|except(?:ion|ions)?|only if|subject to|provided that|ineligible|"
    r"not eligible|excluding|exempt(?:ed)?|disqualif\w*|not applicable|"
    r"will be rejected|shall be rejected|cannot be combined|must not(?!\s+exceed\b))\b", re.I)
DUE = re.compile(r"\b(deadline|last date|closing date|due date|no later than|on or before|"
                 r"applications? close[sd]?|(?:submit\w*|apply|due|received) by)\b", re.I)
DOC = re.compile(r"\b(certificate[s]?|transcripts?|mark\s*sheets?|proof|passport|"
                 r"identity card|affidavit|photo(?:graph)?s?|bank statement|receipts?|"
                 r"recommendation letter|id card|resum[eé]|cv)\b", re.I)
NEED = re.compile(r"\b(required|mandatory|attach\w*|enclose\w*|submit\w*|provide|upload\w*|"
                  r"must include|furnish|bring)\b", re.I)
NEGATIVE = re.compile(r"\b(not required|optional|need not|do not|not mandatory|no need|"
                      r"not necessary|not needed|no deadline|no documents)\b", re.I)
DATES = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2} [a-zA-Z]{3,9} \d{4}|"
                   r"[a-zA-Z]{3,9} \d{1,2},? \d{4})\b")


def parse_date(text):
    matches = DATES.findall(" ".join(text.split()))
    if len(matches) == 1 and not re.search(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{4}", text):
        for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
            try:
                return datetime.strptime(matches[0].replace(",", ""), fmt).date()
            except ValueError:
                pass
    return None


def detect(record, analysis):
    seen = set()
    listing = False
    for number, source in enumerate(record.sources, 1):
        for part in re.split(r"(?<=[.!?;])\s+|[\r\n]+", source.original_text):
            text = part.strip()
            if not text:
                continue
            if re.fullmatch(r"(?:required documents|documents required|mandatory documents)\s*:?", text, re.I):
                listing = True
                continue
            if listing and not DOC.search(text):
                listing = False
            conditional = bool(EXCEPTION.search(text))
            due = DUE.search(text) and not NEGATIVE.search(text)
            document = (listing or NEED.search(text)) and DOC.search(text) and not NEGATIVE.search(text)
            if not (conditional or due or document) or text in seen:
                continue
            if len(seen) >= 100 or len(text) > 2000:
                analysis.warnings.append("Some long or additional clauses were omitted. Review the original.")
                return
            seen.add(text)
            evidence = cite(record, number, text, len(analysis.evidence) + 1)
            analysis.evidence.append(evidence)
            fields = dict(text=text, evidence_ids=[evidence.id])
            if conditional:
                analysis.hidden_conditions.append(Finding(**fields))
                for rule in analysis.requirements:
                    ref = analysis.evidence[int(rule.evidence_ids[0][3:]) - 1]
                    if (ref.verified and ref.page_number == source.page_number
                            and ref.paragraph_number == source.paragraph_number
                            and (ref.original_text in text or text in ref.original_text)):
                        rule.operator = "manual_review"
                        rule.evidence_ids.append(evidence.id)
            if due:
                when = parse_date(text)
                analysis.deadlines.append(Deadline(**fields, date_value=when))
                if not when:
                    analysis.warnings.append(f"Confirm the date in {evidence.id} manually.")
            if document and not conditional:
                analysis.required_documents.append(Finding(**fields))
    return analysis
