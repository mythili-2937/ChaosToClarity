"""A4 report generated entirely in memory from the actual profile."""
from io import BytesIO
from threading import Lock
from xml.sax.saxutils import escape
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

from ..config import FRONTEND
from .action_generator import generate
from .eligibility_engine import evaluate

for name, face in (("Inter", 0), ("InterBold", 2)):
    pdfmetrics.registerFont(TTFont(name, str(FRONTEND / "assets/fonts" / f"face{face}.ttf")))


def decorate(canvas, doc):
    w, h = A4
    canvas.saveState()
    canvas.setFillColor(HexColor("#262626"))
    canvas.rect(0, h - 52, w, 52, fill=1, stroke=0)
    canvas.setFillColor(HexColor("#c4ff61"))
    canvas.setFont("InterBold", 15)
    canvas.drawString(44, h - 33, "ChaosToClarity")
    canvas.setFont("Inter", 9)
    canvas.drawRightString(w - 44, h - 32, "PERSONALISED DECISION REPORT")
    canvas.setFillColor(HexColor("#525252"))
    canvas.drawString(44, 27, "Private copy   /   Verify against the original notice")
    canvas.drawRightString(w - 44, 27, f"Page {doc.page}")
    canvas.restoreState()


_render_lock = Lock()


def report(analysis, profile, completed):
    # ReportLab shares registered TrueType fonts across documents.
    with _render_lock:
        return _render(analysis, profile, completed)


def _render(analysis, profile, completed):
    result = evaluate(analysis, profile)
    plan = generate(analysis, profile)
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, title="ChaosToClarity decision report",
                            leftMargin=40, rightMargin=40, topMargin=70, bottomMargin=52)
    story = []

    def line(text, size=10, bg=None, bold=False, keep=False):
        style = ParagraphStyle("body", fontName="InterBold" if bold else "Inter",
                               fontSize=size, leading=size*1.46, textColor=HexColor("#202020"),
                               backColor=HexColor(bg) if bg else None, borderPadding=5 if bg else 0,
                               spaceAfter=10, spaceBefore=7 if bg else 0, keepWithNext=keep)
        story.append(Paragraph(escape(str(text)).replace("\n", "<br/>"), style))

    def section(title):
        line(title, 13, "#B8C6F5", True, True)

    def ref(ids):
        return " · ".join(ids) or "No matching quotation"

    if analysis.demo:
        line("DEMO   /   Pre-analysed fictional sample", 10, "#F3E8CE", True)
    line(analysis.title, 21, bold=True)
    line(f"Analysis date {analysis.analysis_date}   /   {analysis.document_type}")
    line(result.overall_status.replace("_", " ").capitalize(), 14, "#C4FF61", True)
    line(f"{result.satisfied} met   /   {result.not_satisfied} unmet   /   {result.needs_verification} to confirm")
    line("Decision support only. This is not an official determination. Check the notice and confirm all conditions with the issuer.", bold=True)
    line(analysis.summary)
    for warning in analysis.warnings:
        line(warning, 9)
    section("Requirements and your answers")
    if not result.results:
        line("No requirements extracted.")
    for rule, item in zip(analysis.requirements, result.results):
        line(f"{'Mandatory' if rule.mandatory else 'Optional'} · {item.status.replace('_',' ')} · {rule.description}", bold=True)
        answer = item.user_value if item.user_value is not None else "Not supplied"
        line(f"Your answer: {answer}   /   {item.explanation}   /   {ref(item.evidence_ids)}")
    section("Hidden conditions and document risks")
    if not analysis.hidden_conditions and not analysis.risks:
        line("No risks detected. Check the original for omissions.")
    for item in analysis.hidden_conditions:
        line(f"{item.text}   /   {ref(item.evidence_ids)}")
    for risk in analysis.risks:
        line(f"{risk.severity.upper()} · {risk.category} · {risk.explanation}", bold=True)
        line(f"{risk.next_action}   /   {ref(risk.evidence_ids)}")
    for title, items, prefix in (("Deadlines", plan.deadlines, None),
                                  ("Supporting documents", plan.required_documents, "doc"),
                                  ("Prioritised actions", plan.actions, "action")):
        section(title)
        if not items:
            line("None identified. Confirm with the issuer.")
        for i, item in enumerate(items):
            check = "" if not prefix else ("[x] " if prefix + str(i) in completed else "[ ] ")
            text = (f"{item.priority.upper()} · {item.title} · {item.description}"
                    if prefix == "action" else item.text)
            line(f"{check}{text}   /   {ref(item.evidence_ids)}")
    section("Source evidence")
    if not analysis.evidence:
        line("No source quotations available.")
    for e in analysis.evidence:
        location = f"Page {e.page_number}" if e.page_number else f"Paragraph {e.paragraph_number}"
        line(f"{e.id}   /   {location}", 10, "#F3E8CE", True, True)
        line(e.original_text if e.verified else "Quotation unavailable. Verify manually.")
    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return output.getvalue()
