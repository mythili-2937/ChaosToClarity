import { request } from "./api.js";
import { state, activeId } from "./state.js";

window.lucide?.createIcons();
const demo = document.querySelector("#demo-open");
if (demo) demo.onclick = () => document.querySelector(".samples").showModal();
const status = document.querySelector(".status");
try {
  state.health = await request("/health");
  if (state.health.status !== "ok") throw new Error();
  status.textContent = "Server online · v" + state.health.version;
  status.dataset.state = "ok";
} catch {
  status.textContent = "Server unavailable. Refresh to retry.";
  status.dataset.state = "error";
}

if (activeId() && !document.querySelector("#extract") &&
    ["/profile.html", "/dashboard.html"].includes(location.pathname)) {
  location.replace("/upload.html#resume");
}

window.addEventListener("storage", e=>{
  if(e.key==="ctc.logout" && e.newValue) location.replace("/account.html");
});
window.addEventListener("pageshow", e=>{if(e.persisted) location.reload();});
