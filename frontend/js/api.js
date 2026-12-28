import { API_BASE } from "./config.js";

export async function request(path, {method = "GET", data, signal, headers = {}} = {}) {
  const json = data !== undefined && !(data instanceof FormData);
  const response = await fetch(API_BASE + path, {
    method, signal, credentials: "same-origin",
    headers: json ? {...headers, "Content-Type": "application/json"} : headers,
    body: json ? JSON.stringify(data) : data
  });
  if (response.status === 204) return null;
  const result = response.headers.get("content-type")?.includes("application/json")
    ? await response.json() : await response.blob();
  if (!response.ok) {
    throw Object.assign(new Error(result?.error?.message || "Request failed"), {
      code: result?.error?.code, status: response.status
    });
  }
  return result;
}
