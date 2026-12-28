import { showSource } from "./evidence.js";

export function showPlan(output, plan, data, url, add) {
  add(output, "h2", "Your action plan");
  if (!plan.actions.length) add(output, "p", "No actions identified. Check the original for omissions.");
  for (const action of plan.actions) {
    const label = add(output, "label");
    const tick = add(label, "input");
    tick.type = "checkbox";
    label.append(document.createTextNode(action.priority.toUpperCase() + " · " + action.title +
      (action.deadline ? " · " + action.deadline : "")));
    add(output, "p", action.description);
    for (const id of action.evidence_ids) showSource(output, data, id, url);
  }
  if (plan.actions.length) add(output, "p", "Ticks reset when you recheck or reload.");
}
