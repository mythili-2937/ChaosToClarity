import { state } from "./state.js";
import { request } from "./api.js";
import { API_BASE } from "./config.js";
import { showSource } from "./evidence.js";

export function add(parent, tag, text = "", cls = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = cls;
  parent.append(node);
  return node;
}

export function panel(parent, title, icon, cls = "") {
  const section = add(parent, "section", "", "panel card " + cls);
  const heading = add(section, "h2");
  add(heading, "i").dataset.lucide = icon;
  heading.append(title);
  return section;
}

export const original = () => API_BASE + "/documents/" + state.document_id + "/preview";

export function sources(parent, ids) {
  const details = add(parent, "details");
  add(details, "summary", "Check source");
  for (const id of ids) showSource(details, state.analysis, id, original());
}

export function renderReview(root, page, navigate) {
  if (state.file.demo) add(root, "strong", "DEMO · Pre-analysed fictional sample. Use fictional answers.", "full demo-flag");
  const top = add(root, "div", "", "full bar");
  const title = add(top, "div");
  add(title, "span", page === "profile" ? "02 / 03   ·   Profile" : "03 / 03   ·   Results", "kicker");
  add(title, "h1", page === "profile" ? "Your profile" : "Your analysis");
  const tools = add(top, "div", "", "tools");
  const link = add(tools, "a", "Open original ↗", "link");
  link.href = original();
  link.target = "_blank";
  link.rel = "noopener";
  const back = add(tools, "button", page === "profile" ? "Manage document" : "Edit answers", "button");
  back.onclick = () => navigate(page === "profile" ? "upload" : "profile");
}

export function makeField(form, q, answers = state.profile, prefix = "answer-") {
  const field = add(form, "div", "", "field");
  const label = add(field, "label", q.label);
  const options = q.input_type === "boolean" ? [true, false] : q.options;
  const choice = ["select", "boolean"].includes(q.input_type);
  const input = add(field, choice ? "select" : "input");
  label.htmlFor = input.id = prefix + q.id;
  const hint = add(field, "small", [q.required ? "Required for assessment" : "Optional",
    q.validation.unit, q.validation.min != null ? "Min " + q.validation.min : "",
    q.validation.max != null ? "Max " + q.validation.max : ""].filter(Boolean).join(" · "));
  hint.id = input.id + "-hint";
  input.setAttribute("aria-describedby", hint.id);
  const saved = answers[q.field];
  if (choice) {
    input.add(new Option("Not sure", ""));
    options.forEach((v, i) => {
      const name = typeof v === "boolean" ? (v ? "Yes" : "No") : String(v);
      input.add(new Option(name, String(i), false, saved === v));
    });
  } else {
    input.type = q.input_type;
    if (input.type === "number") input.step = "any";
    for (const k of ["min", "max", "step", "minLength", "maxLength"]) {
      if (q.validation[k] != null) input.setAttribute(k, q.validation[k]);
    }
    input.value = saved ?? "";
  }
  const refs = state.analysis.requirements.filter(r => r.field === q.field).flatMap(r => r.evidence_ids);
  if (refs.length) sources(field, [...new Set(refs)]);
  const update = () => {
    if (!input.value.trim()) delete answers[q.field];
    else answers[q.field] = choice ? options[Number(input.value)] :
      input.type === "number" ? input.valueAsNumber : input.value.trim();
    if (answers === state.profile) state.result = state.plan = null;
  };
  input.addEventListener("input", update);
}

export function renderProfile(root, navigate, expired) {
  const data = state.analysis;
  const questions = data.profile_questions;
  const section = panel(root, "A few details about you", "user-round", "wide");
  add(section, "p", "These questions come from your document. Leave any unknown answer blank to flag it for verification.");
  const form = add(section, "form");
  form.autocomplete = "off";
  const count = add(form, "strong", "", "counter");
  const progress = add(form, "progress");
  progress.setAttribute("aria-label", "Questions answered");
  progress.max = questions.length || 1;
  const refresh = () => {
    progress.value = Object.keys(state.profile).length;
    count.textContent = progress.value + " of " + questions.length + " answered";
  };
  refresh();
  form.oninput = refresh;
  if (!questions.length) {
    count.hidden = progress.hidden = true;
    add(form, "p", "No questions could be generated. Continue to review the extracted information.", "notice");
  }
  const fields = add(form, "fieldset");
  questions.forEach(q => makeField(fields, q));
  const note = add(form, "p", "", "error");
  note.setAttribute("role", "alert");
  const submit = add(form, "button", "View my analysis →", "button");
  const sidebar = add(root, "aside", "", "stack");
  const file = panel(sidebar, "Your document", "file-text", "ink");
  add(file, "h3", state.file.filename);
  add(file, "p", data.summary);
  add(file, "p", "Extraction: " + state.file.quality);
  for (const warning of data.warnings) add(file, "p", warning);
  add(file, "strong", data.requirements.length + (data.requirements.length === 1 ? " requirement found" : " requirements found"), "counter");
  const privacy = panel(sidebar, "Private answers", "shield-check", "blue");
  add(privacy, "p", "Your answers go to the local server for comparison. They are never sent to Gemini. Reloading clears your answers and checklist progress.");
  add(privacy, "p", "Skip requests for passwords, account numbers or personal identifiers.");
  form.onsubmit = async event => {
    event.preventDefault();
    if (state.busy) return;
    const document_id = state.document_id;
    const options = {method: "POST", data: {document_id, profile: state.profile}};
    fields.disabled = submit.disabled = state.busy = true;
    submit.textContent = "Checking requirements…";
    note.textContent = "";
    try {
      const [result, plan] = await Promise.all([
        request("/eligibility/evaluate", options), request("/action-plan/generate", options)
      ]);
      if (!form.isConnected || state.document_id !== document_id) return;
      state.result = result;
      state.plan = plan;
      state.ticks.clear();
      navigate("dashboard");
    } catch (error) {
      if (!form.isConnected || state.document_id !== document_id) return;
      if ([403, 404].includes(error.status)) return expired();
      note.textContent = error.message;
    } finally {
      fields.disabled = submit.disabled = state.busy = false;
      submit.textContent = "View my analysis →";
    }
  };
}
