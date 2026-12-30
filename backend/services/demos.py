"""Reviewed fictional notices. These records are never used for uploaded documents."""
from fastapi import HTTPException
from ..config import ROOT
from .document_extractor import extract
from .requirement_extractor import Draft, Rule, build

SAMPLES = {
    "scholarship": (
        "Bright Horizons Scholarship", "Scholarship",
        "Support for students with a strong academic record and limited household income.",
        [("cgpa", "What is your CGPA?", "gte", "7.5", "points", "Minimum CGPA is 7.5.", True),
         ("income", "What is your annual household income?", "lte", "250000", "INR",
          "Annual household income must not exceed INR 250000.", True)],
        ["Submit an income certificate.", "Attach the latest transcript.",
         "Deadline 2030-08-31.", "Awards cannot be combined with another full scholarship."]),
    "welfare": (
        "Green Valley Household Support", "Government welfare scheme",
        "A fictional assistance programme for residents with low household income.",
        [("resident", "Are you a Green Valley resident?", "eq", "true", "",
          "Applicants must be Green Valley residents.", True),
         ("income", "What is your monthly household income?", "lte", "18000", "INR",
          "Monthly household income is capped at INR 18000.", True)],
        ["Submit proof of residence.", "Deadline 2030-06-30.",
         "Renewal is subject to annual review.", "Payment date to be confirmed."]),
    "internship": (
        "Northstar Research Internship", "Internship",
        "A research placement for enrolled students with an optional project portfolio.",
        [("year", "What year of study are you in?", "gte", "2", "years",
          "Applicants must be in year 2 or higher.", True),
         ("enrolled", "Are you currently enrolled?", "eq", "true", "",
          "Current enrolment is mandatory.", True),
         ("portfolio", "Do you have a project portfolio?", "eq", "true", "",
          "A project portfolio is optional.", False)],
        ["Attach a transcript.", "Deadline 2024-04-01.", "Late applications will be rejected."]),
}


def sample_data(name):
    if name not in SAMPLES:
        raise HTTPException(404)
    title, kind, summary, fields, notes = SAMPLES[name]
    filename = name + ".pdf"
    data = (ROOT / "sample_documents" / filename).read_bytes()
    rules = [Rule(field=field, question=question, operator=op, values=[value], unit=unit,
                  description=quote, mandatory=mandatory, ambiguous=False,
                  input_type="boolean" if value == "true" else "number", quote=quote, source_number=1)
             for field, question, op, value, unit, quote, mandatory in fields]
    draft = Draft(title=title, document_type=kind, summary=summary, requirements=rules)
    return filename, data, extract(filename, data), draft
