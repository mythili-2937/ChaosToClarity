import { showSource } from "./evidence.js";
import { showPlan } from "./actions.js";
import { request } from "./api.js";
import { API_BASE } from "./config.js";
import { state } from "./state.js";

const form = document.querySelector("#extract");
const feedback = document.querySelector("#feedback");
const controls = document.querySelector("#controls");
const remove = document.querySelector("#remove");

form.onsubmit = async event => {
  event.preventDefault();
  const submit = form.querySelector("button");
  submit.disabled = true;
  feedback.textContent = "Extracting text…";
  try {
    const result = await request("/documents/upload", {method: "POST", data: new FormData(form)});
    state.document_id = result.document_id;
    const pages = result.page_count === null ? "" : result.page_count + " pages · ";
    feedback.textContent = result.filename + " · " + pages + result.character_count +
      " characters extracted. " + result.warnings.join(" ");
    document.querySelector("#original").href =
      API_BASE + "/documents/" + state.document_id + "/preview";
    controls.hidden = false;
    form.reset();
    form.style.display = "none";
  } catch (error) {
    feedback.textContent = error.message;
  } finally {
    submit.disabled = false;
  }
};

remove.onclick = async () => {
  remove.disabled = true;
  try {
    await request("/documents/" + state.document_id, {method: "DELETE"});
    feedback.textContent = "Document deleted.";
  } catch (error) {
    feedback.textContent = error.message;
    if (error.status !== 404 && error.status !== 403) return;
  } finally {
    remove.disabled = false;
  }
  state.document_id = null;
  consent.reset();
  consent.hidden = false;
  review.replaceChildren();
  review.hidden = true;
  state.analysis = null;
  controls.hidden = true;
  form.style.display = "";
};

const consent = document.querySelector("#consent");
const review = document.querySelector("#review");

function add(parent, tag, text = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}

consent.onsubmit = async event => {
  event.preventDefault();
  const button = consent.querySelector("button");
  button.disabled = remove.disabled = true;
  feedback.textContent = "Analysing the document with Gemini…";
  try {
    state.analysis = await request("/documents/analyze", {
      method: "POST", headers: {"X-Gemini-Consent": "yes"},
      data: {document_id: state.document_id}
    });
    consent.hidden = true;
    feedback.textContent = "Analysis ready. Check each rule against the original.";
    renderAnalysis(state.analysis);
  } catch (error) {
    feedback.textContent = error.message;
  } finally {
    button.disabled = remove.disabled = false;
  }
};

function renderAnalysis(data) {
  review.replaceChildren();
  review.hidden = false;
  const originalUrl = document.querySelector("#original").href;
  add(review, "h2", data.title);
  add(review, "p", data.summary);
  for (const warning of data.warnings) add(review, "p", warning);
  for (const rule of data.requirements) {
    add(review, "h3", (rule.mandatory ? "Required · " : "Optional · ") + rule.description);
    for (const id of rule.evidence_ids) showSource(review, data, id, originalUrl);
  }
  for (const [title, items] of [["Conditions to check", data.hidden_conditions],
                                ["Deadlines", data.deadlines], ["Document checklist", data.required_documents]]) {
    add(review, "h2", title);
    if (!items.length) add(review, "p", "None detected. Check the original to confirm.");
    for (const item of items) showSource(review, data, item.evidence_ids[0], originalUrl);
  }
  add(review, "h2", "Check your profile");
  add(review, "p", "Answers stay on this server and are not sent to Gemini. Leave unknown answers blank. Never enter passwords or personal identifiers.");
  const profile = add(review, "form");
  profile.autocomplete = "off";
  const fields = data.profile_questions.map(q => {
    const label = add(profile, "label", q.label + (q.validation.unit ? " (" + q.validation.unit + ")" : ""));
    const input = add(label, q.input_type === "boolean" ? "select" : "input");
    if (q.input_type === "boolean") {
      input.add(new Option("Unknown", ""));
      input.add(new Option("Yes", "true"));
      input.add(new Option("No", "false"));
    } else {
      input.type = q.input_type;
      if (input.type === "number") input.step = "any";
    }
    return {q, input};
  });
  const submit = add(profile, "button", "Check eligibility");
  submit.className = "button";
  const output = add(review, "div");
  output.setAttribute("role", "status");
  profile.onsubmit = async event => {
    event.preventDefault();
    const answers = Object.create(null);
    for (const {q, input} of fields) {
      if (!input.value.trim()) continue;
      answers[q.field] = q.input_type === "number" ? input.valueAsNumber :
        q.input_type === "boolean" ? input.value === "true" : input.value.trim();
    }
    submit.disabled = remove.disabled = true;
    output.textContent = "Checking…";
    try {
      const options = {method: "POST", data: {document_id: data.document_id, profile: answers}};
      const [result, plan] = await Promise.all([
        request("/eligibility/evaluate", options), request("/action-plan/generate", options)
      ]);
      output.replaceChildren();
      add(output, "h2", result.overall_status.replaceAll("_", " "));
      for (const item of result.results) {
        const rule = data.requirements.find(r => r.id === item.requirement_id);
        add(output, "p", rule.description + " — " + item.explanation);
      }
      for (const warning of result.warnings) add(output, "p", warning);
      showPlan(output, plan, data, originalUrl, add);
    } catch (error) {
      output.textContent = error.message;
    } finally {
      submit.disabled = remove.disabled = false;
    }
  };
  review.scrollIntoView();
}
