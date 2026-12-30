import { API_BASE } from "./config.js";

export async function request(path, {method = "GET", data, signal, headers = {}, pdf = false} = {}) {
  const json = data !== undefined && !(data instanceof FormData);
  let response;
  try {
    response = await fetch(API_BASE + path, {
      method, signal, credentials: "same-origin",
      headers: json ? {...headers, "Content-Type": "application/json"} : headers,
      body: json ? JSON.stringify(data) : data
    });
  } catch {
    throw new Error("Connection lost. Check the server and retry.");
  }
  if (response.status === 204) return null;
  const result = response.headers.get("content-type")?.includes("application/json")
    ? await response.json() : await response.blob();
  if (!response.ok) {
    throw Object.assign(new Error(result?.error?.message || "Request failed"), {
      code: result?.error?.code, status: response.status, retryAfter: Number(response.headers.get("Retry-After"))
    });
  }
  if (pdf && result instanceof Blob && result.type === "application/pdf") return result;
  if (result instanceof Blob) throw new Error("Unexpected response. Restart the server and retry.");
  return result;
}

// XHR exposes actual request-body transfer progress, separate from extraction.
export function uploadDocument(file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", API_BASE + "/documents/upload");
    xhr.responseType = "json";
    xhr.timeout = 300000;
    xhr.upload.onprogress = e => {
      if (e.lengthComputable) onProgress(Math.floor(100 * e.loaded / e.total));
    };
    xhr.upload.onload = () => onProgress(100);
    xhr.onerror = () => reject(new Error("Connection lost. Check the server and retry."));
    xhr.ontimeout = () => reject(new Error("The upload timed out. Try a smaller document."));
    xhr.onload = () => {
      if (xhr.status === 200 && xhr.response?.document_id) resolve(xhr.response);
      else reject(new Error(xhr.response?.error?.message || "Upload failed. Please retry."));
    };
    const data = new FormData();
    data.append("file", file);
    xhr.send(data);
  });
}
