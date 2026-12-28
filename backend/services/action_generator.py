from datetime import date
from ..schemas.analysis import ActionItem, ActionPlan
from .eligibility_engine import evaluate


def generate(analysis, profile, today=None):
    today = today or date.today()
    evaluation = evaluate(analysis, profile)
    actions = []

    def add(title, text, priority, refs, deadline=None):
        actions.append(ActionItem(id=f"ACT_{len(actions)+1:03}", title=title,
                                  description=text, priority=priority, deadline=deadline,
                                  evidence_ids=refs))

    for item in analysis.deadlines:
        when = item.date_value
        if when is None:
            title = "Confirm the deadline"
        elif when < today:
            title = "Check whether late applications are accepted"
        else:
            title = "Plan for the deadline"
        priority = "high" if when is None or (when - today).days <= 7 else "medium"
        add(title, item.text, priority, item.evidence_ids, when)
    for item in analysis.hidden_conditions:
        add("Check whether this condition applies", item.text, "high", item.evidence_ids)
    for rule, result in zip(analysis.requirements, evaluation.results):
        if result.status == "satisfied":
            continue
        if result.status == "not_satisfied":
            title = "Review eligibility gap" if rule.mandatory else "Review optional criterion"
        elif not all(any(e.id == ref and e.verified for e in analysis.evidence)
                     for ref in rule.evidence_ids):
            title = "Verify the source before relying on this rule"
        elif rule.operator == "manual_review":
            title = "Clarify this requirement with the issuer"
        else:
            title = "Complete or correct your profile"
        add(title, rule.description, "high" if rule.mandatory else "low", rule.evidence_ids)
    for item in analysis.required_documents:
        add("Prepare supporting documents", item.text, "medium", item.evidence_ids)
    actions.sort(key=lambda a: (("high", "medium", "low").index(a.priority), a.deadline or date.max))
    return ActionPlan(document_id=analysis.document_id, actions=actions,
                      deadlines=analysis.deadlines, required_documents=analysis.required_documents,
                      warnings=evaluation.warnings)
