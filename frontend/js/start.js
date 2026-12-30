import {request} from "./api.js";
const target = document.querySelector("#content");
try {
  await request("/account/me");
  await import("./upload.js");
} catch (error) {
  if (error.status === 401) location.replace("/account.html#upload" + location.hash);
  else target.textContent = error.message;
}
