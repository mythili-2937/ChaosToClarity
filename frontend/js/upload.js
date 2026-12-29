import { renderProfile, renderReview } from "./profile.js";
import { renderDashboard } from "./dashboard.js";
import { request, uploadDocument } from "./api.js";
import { API_BASE } from "./config.js";
import { state } from "./state.js";

const form = document.querySelector("#extract");
const feedback = document.querySelector("#feedback");
const controls = document.querySelector("#controls");
const remove = document.querySelector("#remove");

const drop = document.querySelector("#drop");
const source = document.querySelector("#source");
const selection = document.querySelector("#selection");
const clear = document.querySelector("#clear");
const send = document.querySelector("#send");
const progress = document.querySelector("#progress");
let selected;

function select(files) {
  const file = files[0];
  selected = null;
  let error = "";
  if (files.length > 1) error = "Choose one file at a time.";
  else if (file && !/\.(pdf|docx)$/i.test(file.name)) error = "Choose a PDF or DOCX file.";
  else if (file && !file.size) error = "This file is empty. Choose another document.";
  else if (file && file.size > 10 * 1024 ** 2) error = "File exceeds the 10 MB upload limit.";
  else if (file) {
    selected = file;
    document.querySelector("#filename").textContent = file.name;
    const size = file.size >= 1048576 ? (file.size / 1048576).toFixed(2) + " MB" :
      Math.ceil(file.size / 1024) + " KB";
    document.querySelector("#metadata").textContent = file.name.split(".").pop().toUpperCase() + " · " + size;
  }
  feedback.textContent = error;
  feedback.classList.toggle("error", Boolean(error));
  selection.hidden = !selected;
  drop.hidden = Boolean(selected);
  send.disabled = !selected;
  source.value = "";
  if (selected) send.focus();
}

source.onchange = () => select(source.files);
clear.onclick = () => { select([]); source.focus(); };
for (const type of ["dragenter", "dragover", "dragleave", "drop"]) {
  drop.addEventListener(type, event => {
    event.preventDefault();
    drop.classList.toggle("drag", type === "dragenter" || type === "dragover");
    if (type === "drop" && !drop.hidden) select(event.dataTransfer.files);
  });
}
for (const type of ["dragover", "drop"]) {
  window.addEventListener(type, event => event.preventDefault());
}

form.onsubmit = async event => {
  event.preventDefault();
  if (!selected || send.disabled) return;
  clear.disabled = send.disabled = true;
  progress.hidden = false;
  progress.value = 0;
  feedback.classList.remove("error");
  feedback.textContent = "Uploading…";
  try {
    const result = await uploadDocument(selected, percent => {
      if (percent < 100) {
        progress.value = percent;
        feedback.textContent = "Uploading " + percent + "%";
      } else {
        progress.removeAttribute("value");
        feedback.textContent = "Upload complete. Extracting text…";
      }
    });
    state.document_id = result.document_id;
    state.file = result;
    const pages = result.page_count === null ? "" : result.page_count + (result.page_count === 1 ? " page · " : " pages · ");
    feedback.textContent = result.filename + " · " + pages + result.character_count +
      " characters extracted. " + result.warnings.join(" ");
    document.querySelector("#original").href = API_BASE + "/documents/" + state.document_id + "/preview";
    controls.hidden = false;
    selected = null;
    form.hidden = true;
    feedback.focus();
  } catch (error) {
    feedback.classList.add("error");
    feedback.textContent = error.message;
  } finally {
    progress.hidden = true;
    clear.disabled = false;
    send.disabled = !selected;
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
  state.reset();
  resume.hidden = true;
  history.replaceState(null, "", "/upload.html");
  consent.reset();
  consent.hidden = false;
  review.replaceChildren();
  review.hidden = true;
  state.analysis = null;
  controls.hidden = true;
  form.hidden = false;
  drop.hidden = false;
  selection.hidden = true;
  document.querySelector("#filename").textContent = "";
  document.querySelector("#original").removeAttribute("href");
  source.focus();
};

const consent = document.querySelector("#consent");
const review = document.querySelector("#review");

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
    navigate("profile");
  } catch (error) {
    feedback.textContent = error.message;
  } finally {
    button.disabled = remove.disabled = false;
  }
};

const upload = document.querySelector("#content");
const resume = document.createElement("button");
resume.className = "button";
resume.textContent = "Continue to profile";
resume.hidden = true;
resume.onclick = () => navigate("profile");
controls.append(resume);

function navigate(page, push = true) {
  document.querySelector(".viewer")?.close();
  if (!state.analysis) page = "upload";
  if (page === "dashboard" && !state.result) page = "profile";
  if (push) history.pushState({page}, "", "/" + page + ".html");
  else if (location.pathname !== "/" + page + ".html") history.replaceState({page}, "", "/" + page + ".html");
  document.title = page[0].toUpperCase() + page.slice(1) + " | ChaosToClarity";
  document.body.className = page;
  upload.hidden = page !== "upload";
  review.hidden = !upload.hidden;
  resume.hidden = !state.analysis;
  review.replaceChildren();
  document.querySelector(".skip").href = review.hidden ? "#content" : "#review";
  if (!review.hidden) {
    renderReview(review, page, navigate);
    if (page === "profile") renderProfile(review, navigate);
    else renderDashboard(review, navigate);
    window.lucide?.createIcons();
  }
  const heading = (review.hidden ? upload : review).querySelector("h1");
  heading.tabIndex = -1;
  heading.focus({preventScroll:true});
  window.scrollTo(0, 0);
}

window.addEventListener("popstate", () => {
  const page = location.pathname.slice(1).split(".")[0];
  navigate(page, false);
});
