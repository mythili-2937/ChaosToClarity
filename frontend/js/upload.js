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
  controls.hidden = true;
  form.style.display = "";
};
