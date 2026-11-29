// Thin fetch wrapper used by every page. The token lives in localStorage when the browser allows it.
let memoryToken = null;
const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

export const tokenStore = {
  get() {
    try { return localStorage.getItem("gf_token") || memoryToken; } catch { return memoryToken; }
  },
  set(token) {
    memoryToken = token;
    try { token ? localStorage.setItem("gf_token", token) : localStorage.removeItem("gf_token"); } catch { /* private mode */ }
  },
};

/** api("/topics") or api("/chat", { method: "POST", body: {...} }) or api("/documents", { method: "POST", form }) */
export async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(`${apiBaseUrl}/api${path}`, { method, headers, body: payload });
  } catch {
    throw new Error("Can't reach the server. Check that the backend is running on port 8000.");
  }
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/auth/login")) tokenStore.set(null);
    const d = data?.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? d.map((x) => x.msg).join(", ") : `Something went wrong (${res.status}).`);
  }
  return data;
}

export function uploadDocument(file, docType) {
  const form = new FormData();
  form.append("file", file);
  form.append("doc_type", docType);
  return api("/documents", { method: "POST", form });
}
