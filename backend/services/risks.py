"""Conservative review flags, anchored to the actual file."""
from datetime import date
from itertools import combinations
import re
from ..schemas.analysis import Risk
from .evidence_validator import cite

ALTERNATIVE = re.compile(r"\b(?:either|alternatively|in lieu of|one of the following|or)\b", re.I)
UNCLEAR = re.compile(r"\b(may be eligible|at (?:the )?discretion|normally|approximately|"
                     r"case.by.case|special circumstances|where applicable|subject to approval)\b", re.I)
MISSING = re.compile(r"\b(to be announced|to be confirmed|not specified|TBD|TBA)\b", re.I)


def conflict(a, b):
    if a.field != b.field or a.unit != b.unit or not a.mandatory or not b.mandatory:
        return False
    x, y = a.expected_value, b.expected_value
    if a.operator == b.operator == "eq":
        return str(x).strip().casefold() != str(y).strip().casefold()
    if a.operator == b.operator == "in" and isinstance(x, list) and isinstance(y, list):
        return not {str(v).casefold() for v in x}.intersection(str(v).casefold() for v in y)
    if type(x) not in (int, float) or type(y) not in (int, float):
        return False
    if a.operator in ("lte", "lt") or b.operator in ("gt", "gte"):
        a, b, x, y = b, a, y, x
    return (a.operator in ("gt", "gte", "eq") and b.operator in ("lt", "lte", "eq")
            and (x > y or (x == y and (a.operator == "gt" or b.operator == "lt"))))


def assess(record, analysis):
    analysis.demo = record.info.demo
    analysis.incomplete = any(s.incomplete and s.method != "empty" for s in record.sources)
    refs = {e.id: e for e in analysis.evidence}
    review = set()

    def add(category, level, why, action, ids):
        analysis.risks.append(Risk(category=category, severity=level, explanation=why,
                                   next_action=action, evidence_ids=list(dict.fromkeys(ids))))

    for a, b in combinations(analysis.requirements, 2):
        ids = a.evidence_ids + b.evidence_ids
        if all(refs[i].verified for i in ids) and conflict(a, b):
            review.update([a.id, b.id])
            if len(analysis.risks) >= 100:
                continue
            add("Conflicting rules", "high", f"{a.description} and {b.description} appear incompatible.",
                "Ask the issuer which rule or pathway applies.", ids)
    for rule in analysis.requirements:
        kind = "Mandatory" if rule.mandatory else "Optional"
        if not all(refs[i].verified for i in rule.evidence_ids):
            add("Unconfirmed source", "high", kind + " rule lacks a matching quotation.",
                "Confirm the wording before relying on this rule.", rule.evidence_ids)
        elif rule.operator == "manual_review":
            add("Manual verification", "medium", kind + " rule cannot be assessed automatically.",
                "Confirm applicable exceptions with the issuer.", rule.evidence_ids)
    for item in analysis.hidden_conditions:
        add("Restriction or exception", "medium", "An exception may change how a rule applies.",
            "Check who is covered by this clause.", item.evidence_ids)
    for item in analysis.deadlines:
        if item.date_value is None:
            add("Unclear deadline", "medium", "The exact date could not be resolved.",
                "Check the date format and closing time.", item.evidence_ids)
        elif item.date_value < date.today():
            add("Expired deadline", "high", "This stated deadline has passed.",
                "Check for an extension or another application round.", item.evidence_ids)

    def anchor(number, text):
        ev = cite(record, number, text, len(analysis.evidence) + 1)
        analysis.evidence.append(ev)
        refs[ev.id] = ev
        return [ev.id]

    for number, source in enumerate(record.sources, 1):
        if source.incomplete or source.method == "ocr":
            add("Incomplete extraction" if source.incomplete else "OCR transcription",
                "high" if source.incomplete else "medium",
                "Text may be missing or misread on this page.",
                "Check the original page, especially values and dates.", anchor(number, source.text[:140]))
        for sentence in re.split(r"(?<=[.!?])\s+|[\r\n]+", source.original_text):
            if not sentence.strip():
                continue
            for pattern, category, why in (
                (ALTERNATIVE, "Possible alternative", "There may be more than one way to qualify."),
                (UNCLEAR, "Ambiguous wording", "Discretionary wording may change the outcome."),
                (MISSING, "Missing information", "The notice leaves information unresolved.")):
                if not pattern.search(sentence):
                    continue
                linked = [r for r in analysis.requirements if any(
                    refs[i].verified and refs[i].page_number == source.page_number and
                    refs[i].paragraph_number == source.paragraph_number and
                    (refs[i].original_text in sentence or sentence in refs[i].original_text)
                    for i in r.evidence_ids)]
                if pattern is ALTERNATIVE and not linked and not re.search(
                        r"eligible|either|alternatively|qualify|pathway|in lieu of", sentence, re.I):
                    continue
                review.update(r.id for r in linked)
                if len(analysis.risks) < 150:
                    add(category, "medium", why, "Confirm the applicable terms with the issuer.",
                        anchor(number, sentence[:1000]))
    for rule in analysis.requirements:
        if rule.id in review:
            rule.operator = "manual_review"
    if not any(r.mandatory for r in analysis.requirements):
        add("Missing requirements", "high", "No mandatory criteria could be confirmed.",
            "Request the full eligibility criteria.", [])
    return analysis
