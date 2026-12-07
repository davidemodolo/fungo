export class AuthError extends Error {}

export async function api(path, { method = "GET", body, raw, headers = {} } = {}) {
  const res = await fetch(path, {
    method, credentials: "same-origin",
    headers: { ...(body && !(body instanceof FormData) ? { "content-type": "application/json" } : {}), ...headers },
    body: body ? (body instanceof FormData ? body : JSON.stringify(body)) : undefined,
  });
  if (res.status === 401 && path !== "/api/login") { window.dispatchEvent(new Event("fungo:auth")); throw new AuthError("signed out"); }
  if (raw) return res;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
}

// Streams the chat answer as server sent events and calls onEvent for each one.
export async function chatStream(payload, onEvent) {
  const res = await api("/api/chat", { method: "POST", body: payload, raw: true });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "Chat failed");
  const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const line = buf.slice(0, i).trim(); buf = buf.slice(i + 2);
      if (line.startsWith("data:")) onEvent(JSON.parse(line.slice(5)));
    }
  }
}
