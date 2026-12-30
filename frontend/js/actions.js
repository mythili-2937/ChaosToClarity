import { state } from "./state.js";

export function exportBlueprint() {
  const {file, plan, analysis, ticks} = state;
  const lines = ["ChaosToClarity | Action blueprint", file.filename, "",
    ...(analysis.demo ? ["DEMO · Fictional sample"] : []),
    "Check dates, conditions and eligibility with the issuer."];
  for (const [heading, items, prefix] of [
    ["Actions", plan.actions, "action"], ["Supporting documents", plan.required_documents, "doc"],
    ["Deadlines", plan.deadlines, null]]) {
    lines.push("", heading);
    if (!items.length) lines.push("None detected. Verify with the original.");
    items.forEach((item, i) => {
      const status = prefix ? (ticks.has(prefix + i) ? "[x] " : "[ ] ") : "";
      const priority = item.priority ? item.priority.toUpperCase() + " · " : "";
      const due = item.deadline || item.date_value;
      lines.push(status + priority + (item.title || item.text) + (due ? " · " + due : ""));
      if (item.description) lines.push("  " + item.description);
      for (const id of item.evidence_ids) {
        const e = analysis.evidence.find(source => source.id === id);
        if (e) lines.push("  " + (e.page_number ? "Page " + e.page_number : "Paragraph " + e.paragraph_number)
          + (e.verified ? "" : " (unverified)"));
      }
    });
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([lines.join("\n")], {type:"text/plain;charset=utf-8"}));
  link.download = "ChaosToClarity-actions.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
