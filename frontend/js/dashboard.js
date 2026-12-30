import { request } from "./api.js";
import { simulator } from "./simulator.js";
import { openViewer } from "./evidence.js";
import { exportBlueprint } from "./actions.js";
import { original } from "./profile.js";
import { state } from "./state.js";
import { add, panel, sources } from "./profile.js";

const statuses = {
  meets_extracted_requirements: "Extracted requirements met",
  eligibility_gap_detected: "Eligibility gap detected",
  needs_verification: "Needs verification"
};
const labels = {satisfied: "Met", not_satisfied: "Gap", needs_verification: "Check"};
const operators = {gte:"≥", lte:"≤", gt:">", lt:"<", eq:"=", neq:"≠", in:"one of",
  not_in:"excluding", exists:"Value needed", manual_review:"Manual review"};

function display(value) {
  if (Array.isArray(value)) return value.map(display).join(", ");
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value ?? "Not provided");
}

function requirements(parent, analysis, result) {
  const box = panel(parent, "Eligibility breakdown", "list-filter");
  if (!result.results.length) {
    add(box, "p", "No requirements found. Confirm eligibility with the issuer.");
    return;
  }
  const filters = add(box, "div", "", "filters");
  const list = add(box, "div");
  const select = status => {
    for (const button of filters.children) button.setAttribute("aria-pressed", button.value === status);
    list.replaceChildren();
    for (const item of result.results) {
      if (status && status !== item.status) continue;
      const rule = analysis.requirements.find(r => r.id === item.requirement_id);
      const row = add(list, "article", "", "entry");
      const line = add(row, "div", "", "split");
      add(line, "small", rule.mandatory ? "Mandatory" : "Optional");
      add(line, "strong", labels[item.status], "badge " + item.status);
      add(row, "h3", rule.description);
      const unit = rule.unit ? " " + rule.unit : "";
      const expected = item.expected_value == null ? "" : " " + display(item.expected_value) + unit;
      const actual = display(item.user_value) + (item.user_value == null ? "" : unit);
      add(row, "p", "Your answer: " + actual + " · Rule: " + operators[rule.operator] + expected);
      add(row, "p", item.explanation);
      sources(row, item.evidence_ids);
    }
    if (!list.children.length) add(list, "p", "No requirements match this filter.");
  };
  for (const [key, name] of Object.entries({"":"All", ...labels})) {
    const button = add(filters, "button", name + " " + (key ? result[key] : result.total_requirements));
    button.value = key;
    button.onclick = () => select(key);
  }
  select("");
}

function checklist(parent, title, icon, items, empty, group) {
  const box = panel(parent, title, icon);
  if (group === "action") box.id = "blueprint";
  if (!items.length) {
    add(box, "p", empty);
    return;
  }
  const counter = add(box, "small");
  const progress = add(box, "progress");
  progress.max = items.length;
  progress.setAttribute("aria-label", title + " completion");
  const filters = add(box, "div", "", "filters");
  let filter = "All";
  const emptyView = add(box, "p", "Nothing in this view.");
  const update = () => {
    const done = box.querySelectorAll("input:checked").length;
    progress.value = done;
    for (const button of filters.children) button.setAttribute("aria-pressed", filter === button.textContent);
    box.querySelectorAll(".entry").forEach((entry, i) => {
      const checked = state.ticks.has(group + i);
      entry.hidden = (filter === "To do" && checked) || (filter === "Done" && !checked) ||
        (filter === "High priority" && items[i].priority !== "high");
    });
    emptyView.hidden = !!box.querySelector(".entry:not([hidden])");
    counter.textContent = done + " of " + items.length + " complete";
  };
  counter.setAttribute("aria-live", "polite");
  const tabs = ["All", "To do", "Done"];
  if (group === "action") tabs.push("High priority");
  for (const tab of tabs) {
    add(filters, "button", tab).onclick = () => { filter = tab; update(); };
  }
  for (const [i, item] of items.entries()) {
    const entry = add(box, "div", "", "entry");
    const key = group + i;
    if (item.priority) add(entry, "small", item.priority + " priority" +
      (item.deadline ? " · " + item.deadline : ""), "priority");
    const label = add(entry, "label", "", "tick");
    const check = add(label, "input");
    check.type = "checkbox";
    check.checked = state.ticks.has(key);
    check.onchange = () => {
      if (check.checked) state.ticks.add(key);
      else state.ticks.delete(key);
      update();
    };
    add(label, "span", item.title || item.text);
    if (item.description) add(entry, "p", item.description);
    sources(entry, item.evidence_ids);
  }
  update();
}

export function renderDashboard(root, navigate) {
  const {analysis, result, plan} = state;
  const overview = add(root, "section", "", "card panel ink full overview");
  const stats = add(overview, "div");
  add(stats, "span", "Eligibility check", "kicker");
  add(stats, "h2", statuses[result.overall_status]);
  add(stats, "p", "Based on extracted rules and your answers. Confirm with the issuer.");
  const totals = add(overview, "div", "", "totals");
  for (const [key, name] of Object.entries(labels)) {
    const cell = add(totals, "div");
    add(cell, "strong", result[key]);
    add(cell, "span", name);
  }
  const shortcuts = add(root, "div", "", "full shortcuts");
  const viewer = add(shortcuts, "button", "Evidence viewer", "button");
  viewer.disabled = !analysis.evidence.length;
  viewer.onclick = () => openViewer(null, original());
  add(shortcuts, "button", "Action blueprint ↓", "button").onclick = () =>
    document.querySelector("#blueprint").scrollIntoView();
  add(shortcuts, "button", "Download plan ↓", "button").onclick = exportBlueprint;
  add(shortcuts, "button", "What if?", "button").onclick = () => document.querySelector("#simulator").scrollIntoView();
  const download = add(shortcuts, "button", "Download Report", "button");
  const message = add(shortcuts, "small", "Private PDF · Includes your actual answers.", "report-note");
  message.setAttribute("role", "status");
  download.onclick = async () => {
    download.disabled = true;
    message.textContent = "Preparing private PDF…";
    try {
      const file = await request("/reports/decision", {method: "POST", pdf:true, data:{
        document_id:state.document_id, profile:state.profile, completed:[...state.ticks]
      }});
      if (!download.isConnected) return;
      const link = document.createElement("a");
      link.href = URL.createObjectURL(file);
      link.download = "ChaosToClarity-decision.pdf";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      message.textContent = "Download started. Keep your copy private.";
    } catch (error) {
      message.textContent = error.message;
    } finally {
      download.disabled = false;
    }
  };
  const left = add(root, "div", "", "stack");
  const right = add(root, "div", "", "stack");
  const summary = panel(left, "Document summary", "file-text");
  add(summary, "h3", analysis.title || state.file.filename);
  add(summary, "p", analysis.summary);
  if (analysis.warnings.length) {
    const warnings = add(summary, "div", "", "notice");
    add(warnings, "strong", "Review notes");
    analysis.warnings.forEach(w => add(warnings, "p", w));
  }
  requirements(left, analysis, result);
  checklist(left, "Action blueprint", "list-checks", plan.actions,
    "No actions identified. Check the original for omissions.", "action");
  const risks = panel(right, "Document risk", "shield-alert");
  if (!analysis.risks.length) add(risks, "p", "No flags detected. Verify the original for omissions.");
  for (const risk of analysis.risks) {
    const item = add(risks, "article", "", "entry");
    add(item, "strong", risk.severity.toUpperCase() + " · " + risk.category, "severity " + risk.severity);
    add(item, "p", risk.explanation);
    add(item, "p", risk.next_action);
    if (risk.evidence_ids.length) sources(item, risk.evidence_ids);
    else add(item, "small", "No source available. Verify manually.");
  }
  for (const [title, icon, items, cls] of [
    ["Deadlines", "calendar-days", plan.deadlines, "blue"],
    ["Conditions to check", "scan-search", analysis.hidden_conditions, ""]]) {
    const box = panel(right, title, icon, cls);
    if (!items.length) add(box, "p", "None detected. Check the original to confirm.");
    for (const item of items) {
      const entry = add(box, "div", "", "entry");
      if ("date_value" in item) add(entry, "strong", item.date_value || "Confirm date manually");
      add(entry, "p", item.text);
      sources(entry, item.evidence_ids);
    }
  }
  checklist(right, "Document checklist", "files", plan.required_documents,
    "No supporting documents detected. Check the original.", "doc");
  const manage = panel(right, "Review settings", "settings-2");
  add(manage, "p", "Rechecking your answers resets the checklists. Reloading clears your answers and checklist progress.");
  const button = add(manage, "button", "Manage document", "button");
  button.onclick = () => navigate("upload");
  simulator(root);
}
