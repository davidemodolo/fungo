import { api } from "../api.js";
import { h, field, orb } from "../ui.js";

export async function login(onDone) {
  const pw = h("input", { type: "password", autocomplete: "current-password", required: true });
  const err = h("p", { class: "err", role: "alert" });
  const btn = h("button", { class: "btn primary wide", type: "submit" }, "Sign in");
  const form = h("form", { class: "stage", onSubmit: async (e) => {
    e.preventDefault(); err.textContent = ""; btn.disabled = true;
    try { await api("/api/login", { method: "POST", body: { password: pw.value } }); onDone(); }
    catch (x) { err.textContent = x.message; }
    btn.disabled = false;
  } },
    orb("idle", 130), h("h1", {}, "Welcome back"), h("p", { class: "hint" }, "Fungo is running on your computer."),
    field("Password", pw), err, btn);
  setTimeout(() => pw.focus());
  return form;
}
