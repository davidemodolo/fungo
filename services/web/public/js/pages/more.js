// Apps, Activity and Settings: quiet, list style screens reached from the menu.
import { accountsPanel } from "../accounts.js";
import { api } from "../api.js";
import { h, field, ago, toast, tile, segmented, toggle, PRETTY } from "../ui.js";

const crumbs = (label) => h("div", { class: "crumbs" }, h("a", { href: "#/home" }, "Home"), h("span", {}, label));
const MODES = [["read_only", "Read only"], ["review", "Ask first"], ["read_write", "Free"]];
// A titled block: title on the left on wide screens, rows on the right (like a spec sheet).
const section = (title, hint, ...rows) => h("section", { class: "spec" },
  h("div", { class: "spec-title" }, h("h2", {}, title), hint ? h("p", { class: "hint" }, hint) : null), h("div", { class: "spec-rows" }, ...rows));

export async function apps(main) {
  const list = await api("/api/connectors");
  main.append(crumbs("Apps"),
    h("h2", { class: "group" }, "Accounts"),
    accountsPanel(),
    h("h2", { class: "group" }, "Permissions"),
    h("p", { class: "lede" }, "Read only: Fungo can look but never change anything. Ask first: changes wait for your approval. Free: changes run right away, and are still logged."),
    h("div", { class: "panel" }, list.map((c) => {
      const reads = c.tools.filter((t) => t.class === "read").length, writes = c.tools.length - reads;
      const name = PRETTY[c.name] || c.name;
      return h("div", { class: "app-row" },
        h("div", { class: "app-id" }, tile(c.name),
          h("div", { class: "grow" }, h("b", {}, name),
            h("small", {}, h("span", { class: `status ${c.reachable ? "on" : "off"}` }), c.reachable ? "Connected" : "Not connected",
              c.account ? ` · ${c.account}` : "", ` · ${reads} read, ${writes} write`))),
        segmented(`${name} permission`, MODES, c.mode, async (v) => {
          await api(`/api/connectors/${c.name}/mode`, { method: "PUT", body: { mode: v } }); toast("Saved"); }));
    })));
}

export async function activity(main) {
  const [audit, jobs, llm] = await Promise.all([api("/api/audit"), api("/api/jobs"), api("/api/llm-log")]);
  const rows = (items, f, none) => items.length ? h("ul", { class: "rows" }, items.map((r) => h("li", { class: "row-item" }, ...f(r))))
    : h("p", { class: "empty" }, none);
  const state = (ok, text) => h("span", { class: `state ${ok === null ? "s-pending" : ok ? "s-executed" : "s-failed"}` }, text);
  const run = (job, label) => h("button", { class: "btn soft", onClick: async (e) => {
    const b = e.currentTarget; b.disabled = true; toast(`${label}…`);
    try { await api(`/api/jobs/${job}/run`, { method: "POST" }); toast("Done"); } catch (x) { toast(x.message); }
    b.disabled = false; } }, label);
  main.append(crumbs("Activity"),
    h("div", { class: "chips" }, run("collect", "Check mail and calendar"), run("process", "Look for news"), run("digest", "Send digest")),
    section("Actions on your apps", "Every read and change that went through the gatekeeper.",
      rows(audit.slice(0, 40), (r) => [h("div", { class: "grow" }, h("b", {}, `${PRETTY[r.connector] || r.connector}: ${r.tool.replace(/_/g, " ")}`),
        h("small", {}, `${ago(r.ts)} · ${r.class}`)), state(/pending|review/.test(r.decision) ? null : !/denied|blocked|error|failed/.test(r.decision), r.decision)], "Nothing yet.")),
    section("Background jobs", null,
      rows(jobs.slice(0, 25), (r) => [h("div", { class: "grow" }, h("b", {}, r.job), h("small", {}, ago(r.started_at) + (r.error ? ` · ${r.error}` : ""))),
        state(r.status === "ok", r.status)], "No jobs have run yet.")),
    section("Where answers came from", "Background work never goes to the cloud.",
      rows(llm.slice(0, 25), (r) => [h("div", { class: "grow" }, h("b", {}, `${r.logical}${r.purpose ? " · " + r.purpose : ""}`), h("small", {}, ago(r.ts))),
        state(r.ok, r.target)], "No model calls yet.")));
}

export async function settings(main) {
  const [s, health, ntfy] = await Promise.all([api("/api/settings"), api("/api/health"), api("/api/ntfy-info")]);
  const draft = structuredClone(s);
  const bind = (obj, key, props = {}) => h("input", { value: obj[key] ?? "", ...props,
    onInput: (e) => { obj[key] = e.target.type === "number" ? Number(e.target.value) : e.target.value; } });
  const select = (obj, key, options, conv = String) => h("select", { onChange: (e) => { obj[key] = conv(e.target.value); } },
    options.map(([v, l]) => h("option", { value: v, selected: v === obj[key] }, l)));
  const copyRow = (k, v) => h("div", { class: "kv" }, h("span", {}, k), h("button", { class: "copy", title: "Copy", onClick: () => {
    navigator.clipboard?.writeText(v).then(() => toast("Copied")).catch(() => {}); } }, v));

  main.append(crumbs("Settings"),
    section("Cloud model", "Optional. Only chat messages can go to the cloud, never background work.",
      field("Provider", select(draft.cloud, "provider", [["", "None"], ["anthropic", "Anthropic"], ["openai", "OpenAI"], ["openrouter", "OpenRouter"], ["custom", "Other (OpenAI compatible)"]])),
      field("Model", bind(draft.cloud, "model", { placeholder: "for example claude-sonnet-5-5" })),
      field("API key", bind(draft.cloud, "api_key", { type: "password", autocomplete: "off", placeholder: s.cloud.api_key ? "Saved (type to replace)" : "" })),
      field("Base URL (Other only)", bind(draft.cloud, "base_url", { placeholder: "https://…/v1" })),
      toggle("Cloud model enabled", draft.cloud.enabled, (v) => { draft.cloud.enabled = v; }),
      toggle("Fall back to the cloud when the local model fails", draft.cloud.fallback, (v) => { draft.cloud.fallback = v; })),
    section("Notifications", "Fungo stays quiet at night and keeps a daily limit.",
      toggle("Proactive mode", draft.proactive.enabled, (v) => { draft.proactive.enabled = v; }),
      h("div", { class: "pair" }, field("Quiet from", bind(draft.proactive.quiet_hours, "start", { type: "time" })),
        field("Until", bind(draft.proactive.quiet_hours, "end", { type: "time" }))),
      h("div", { class: "pair" }, field("Daily digest at", bind(draft.proactive, "digest_time", { type: "time" })),
        field("Maximum per day", bind(draft.proactive, "max_notifications_per_day", { type: "number", min: 1, max: 50 }))),
      field("Notify me for", select(draft.proactive, "push_min_priority", [[1, "Anything worth seeing"], [2, "Things that need me soon"], [3, "Urgent things only"]], Number)),
      h("div", { class: "inset" }, h("p", { class: "hint" }, "Phone notifications use the ntfy app. Add this server and subscribe to the topic:"),
        copyRow("Server", ntfy.server), copyRow("Topic", ntfy.topic), copyRow("User", ntfy.user), copyRow("Password", ntfy.password))),
    section("Appearance", null,
      segmented("Theme", [["auto", "Match device"], ["light", "Light"], ["dark", "Dark"]], draft.ui.theme || "auto", (v) => { draft.ui.theme = v; apply(v); })),
    h("div", { class: "save" }, h("button", { class: "btn primary wide", onClick: async () => {
      await api("/api/settings", { method: "PUT", body: draft }); toast("Settings saved"); } }, "Save settings")),
    section("System", null,
      h("ul", { class: "rows" }, Object.entries(health.services).map(([k, ok]) => h("li", { class: "row-item" },
        h("span", { class: "grow" }, k), h("span", { class: `state ${ok ? "s-executed" : "s-failed"}` }, ok ? "Running" : "Down")))),
      health.ram_mb.MemTotal ? h("p", { class: "hint" }, `Memory: ${Math.round(health.ram_mb.MemAvailable / 1024)} GB free of ${Math.round(health.ram_mb.MemTotal / 1024)} GB`) : null));
}

export function apply(theme) {
  if (theme === "auto") document.documentElement.removeAttribute("data-theme"); else document.documentElement.dataset.theme = theme;
  localStorage.setItem("fungo:theme", theme);
}
apply(localStorage.getItem("fungo:theme") || "auto");
