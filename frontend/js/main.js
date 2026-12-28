import { request } from "./api.js";
import { state, activeId } from "./state.js";

window.lucide?.createIcons();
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
