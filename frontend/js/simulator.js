import { add, panel, makeField } from "./profile.js";
import { state } from "./state.js";
import { request } from "./api.js";

const readable = status => status.replaceAll("_", " ");
function gap(rule, value) {
  if (typeof value !== "number" || typeof rule.expected_value !== "number" ||
      !["gte","gt","lte","lt","eq"].includes(rule.operator)) return "";
  const delta = Number(Math.abs(rule.expected_value - value).toPrecision(10));
  return " · Distance to threshold " + delta + " " + (rule.unit || "") +
    (["lt","gt"].includes(rule.operator) ? " (strict boundary)" : "");
}

export function simulator(parent) {
  const box = panel(parent, "What if?", "sliders-horizontal", "full simulator");
  box.id = "simulator";
  const {analysis, result, document_id} = state;
  add(box, "p", "Hypothetical comparison only. Use accurate details on applications. This does not change your profile, report or saved assessment.");
  if (!analysis.profile_questions.length) {
    add(box, "p", "No comparable questions were extracted.");
    return;
  }
  const grid = add(box, "div", "", "sim-grid");
  const inputs = add(grid, "div");
  const summary = add(grid, "div", "", "sim-summary");
  summary.setAttribute("aria-live", "polite");
  let revision = 0, timer, scenario;
  function compare(next) {
    summary.replaceChildren();
    add(summary, "strong", "Original · " + readable(result.overall_status));
    add(summary, "h3", "Simulated · " + readable(next.overall_status));
    add(summary, "p", "Met " + result.satisfied + " → " + next.satisfied +
      " · Gaps " + result.not_satisfied + " → " + next.not_satisfied);
    for (const [i, rule] of analysis.requirements.entries()) {
      const before = result.results[i], after = next.results[i];
      if (after.status === "satisfied" && before.status === after.status) continue;
      const row = add(summary, "div", "", "entry");
      add(row, "strong", (rule.mandatory ? "Mandatory · " : "Optional · ") + rule.description);
      add(row, "p", readable(before.status) + " → " + readable(after.status));
      add(row, "p", (before.user_value ?? "Unknown") + " → " + (after.user_value ?? "Unknown") +
        (after.status === "not_satisfied" ? gap(rule, after.user_value) : ""));
    }
  }
  function reset() {
    ++revision;
    clearTimeout(timer);
    inputs.replaceChildren();
    scenario = Object.assign(Object.create(null), state.profile);
    for (const q of analysis.profile_questions) makeField(inputs, q, scenario, "sim-");
    compare(result);
  }
  inputs.oninput = () => {
    clearTimeout(timer);
    const current = ++revision;
    if (inputs.querySelector(":invalid")) {
      summary.textContent = "Check the highlighted value before comparing.";
      return;
    }
    summary.textContent = "Comparing…";
    timer = setTimeout(async () => {
      if (!box.isConnected) return;
      try {
        const next = await request("/eligibility/evaluate", {
          method:"POST", data:{document_id, profile:scenario}
        });
        if (current === revision) compare(next);
      } catch (error) {
        if (current === revision) summary.textContent = error.message;
      }
    }, 220);
  };
  add(box, "button", "Reset simulation", "button").onclick = reset;
  reset();
}
