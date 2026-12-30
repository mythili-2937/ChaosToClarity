import { renderProfile, renderReview } from "./profile.js";
import { renderDashboard } from "./dashboard.js";
import { request, uploadDocument } from "./api.js";
import { API_BASE } from "./config.js";
import { state, activeId, remember } from "./state.js";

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
let selected, config, expiryTimer;
const setup = document.querySelector("#setup");
source.disabled = true;

function select(files) {
  if (!config || source.disabled) return;
  const file = files[0];
  selected = null;
  let error = "";
  if (files.length > 1) error = "Choose one file at a time.";
  else if (file && !/\.(pdf|docx)$/i.test(file.name)) error = "Choose a PDF or DOCX file.";
  else if (file && !file.size) error = "This file is empty. Choose another document.";
  else if (file && file.size > config.max_upload_size_mb * 1024 ** 2) error = "File exceeds the " + config.max_upload_size_mb + " MB upload limit.";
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
        feedback.textContent = "Reading the document and checking scanned pages…";
      }
    });
    selected = null;
    remember(result.document_id);
    present(result, null, config.document_ttl_minutes * 60);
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
  remove.disabled = resume.disabled = consent.querySelector("button").disabled = true;
  try {
    await request("/documents/" + state.document_id, {method: "DELETE"});
    feedback.textContent = "Document deleted.";
  } catch (error) {
    feedback.textContent = error.message;
    if (error.status !== 404 && error.status !== 403) return;
  } finally {
    remove.disabled = resume.disabled = consent.querySelector("button").disabled = false;
  }
  clearReview();
};

function clearReview() {
  clearTimeout(expiryTimer);
  remember(null);
  state.reset();
  setup.hidden = true;
  setup.textContent = "";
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
  navigate("upload", false);
  source.focus();
}

const consent = document.querySelector("#consent");
const review = document.querySelector("#review");

consent.onsubmit = async event => {
  event.preventDefault();
  const button = consent.querySelector("button");
  const current = state.document_id;
  button.disabled = remove.disabled = true;
  feedback.textContent = "Analysing the document with Gemini…";
  try {
    const analysis = await request("/documents/analyze", {
      method: "POST", headers: {"X-Gemini-Consent": "yes"},
      data: {document_id: state.document_id}
    });
    if (current !== state.document_id) return;
    state.analysis = analysis;
    consent.hidden = true;
    feedback.textContent = "Analysis ready. Check each rule against the original.";
    navigate("profile");
  } catch (error) {
    if (current !== state.document_id) return;
    if ([403,404].includes(error.status)) return expired();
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
    if (page === "profile") renderProfile(review, navigate, expired);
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

function present(file, analysis, seconds) {
  state.file = file;
  state.document_id = file.document_id;
  state.analysis = analysis;
  form.hidden = true;
  controls.hidden = false;
  document.querySelector("#quality").textContent = (file.demo ? "Pre-analysed fictional demo · " : "") +
    "Extraction: " + file.quality + (file.ocr_pages.length ? " · OCR pages " + file.ocr_pages.join(", ") : "") +
    (file.incomplete_pages.length ? " · Check pages " + file.incomplete_pages.join(", ") : "");
  const pages = file.page_count ? file.page_count + (file.page_count === 1 ? " page · " : " pages · ") : "";
  feedback.textContent = file.filename + " · " + pages + file.character_count +
    " characters extracted. " + file.warnings.join(" ");
  document.querySelector("#original").href = API_BASE + "/documents/" + file.document_id + "/preview";
  const oversized = file.character_count > config.analysis_character_limit;
  setup.hidden = Boolean(analysis) || (config.analysis_configured && !oversized);
  setup.textContent = oversized ? "Choose a shorter file for analysis. The text limit is " +
    config.analysis_character_limit + " characters." :
    "Local extraction is ready. To enable analysis, set GEMINI_API_KEY and GEMINI_MODEL in .env, restart FastAPI and upload again.";
  consent.hidden = Boolean(analysis) || !setup.hidden;
  resume.hidden = !analysis;
  clearTimeout(expiryTimer);
  if (seconds < 2147483) expiryTimer = setTimeout(expired, seconds * 1000);
}

function expired() {
  clearReview();
  feedback.textContent = "Your document session ended. Upload a file to start again.";
  feedback.focus();
}

async function start() {
  const id = activeId();
  form.hidden = true;
  feedback.textContent = "Connecting to the server…";
  try {
    config = await request("/config");
    document.querySelector("#max-file").textContent = config.max_upload_size_mb + " MB";
    document.querySelector("#ttl").textContent = config.document_ttl_minutes + " min";
    source.disabled = false;
    feedback.textContent = "";
    const sample = location.hash.match(/^#demo-(scholarship|welfare|internship)$/)?.[1];
    if (sample && !id) {
      feedback.textContent = "Opening pre-analysed sample…";
      const demo = await request("/documents/demo/" + sample, {method: "POST"});
      remember(demo.file.document_id);
      present(demo.file, demo.analysis, demo.remaining_seconds);
      history.replaceState(null, "", "/upload.html");
      navigate("profile");
      return;
    }
    if (!id) {
      form.hidden = false;
      return;
    }
    const snapshot = await request("/documents/" + id);
    present(snapshot.file, snapshot.analysis, snapshot.remaining_seconds);
    if (sample) {
      feedback.textContent += " An active document is open. Continue with it, or delete it and choose Try Demo again.";
      history.replaceState(null, "", "/upload.html");
    }
    if (snapshot.analyzing) feedback.textContent += " Analysis in progress. Refresh shortly.";
    if (location.hash === "#resume") navigate(snapshot.analysis ? "profile" : "upload", false);
  } catch (error) {
    if ([403, 404].includes(error.status) && config) return expired();
    feedback.textContent = error.message + " ";
    const retry = document.createElement("button");
    retry.className = "pill";
    retry.textContent = "Retry connection";
    retry.onclick = start;
    feedback.append(retry);
  }
}

window.addEventListener("pageshow", event => {
  if (event.persisted) location.reload();
});
start();
