import { api } from "../api.js";
import { h, ago, toast, tile, PRETTY } from "../ui.js";

const STATUS = { pending: "Waiting for you", executed: "Done", denied: "Denied", expired: "Expired", failed: "Failed", approved: "Approved" };
const SHOWN = ["to", "recipient", "subject", "title", "start", "when", "path", "name", "body", "text", "content"];

// The few arguments a person needs to judge the action, as label and value rows. The full JSON stays one tap away.
function argRows(args) {
  const keys = Object.keys(args || {}).sort((a, b) => (SHOWN.indexOf(a) + 99) % 99 - (SHOWN.indexOf(b) + 99) % 99);
  return keys.slice(0, 4).map((k) => {
    let v = args[k]; if (typeof v !== "string") v = JSON.stringify(v);
    const label = k.replace(/_/g, " ");
    return h("div", { class: "kv" }, h("span", {}, label[0].toUpperCase() + label.slice(1)), h("span", {}, v.length > 180 ? v.slice(0, 180) + "…" : v));
  });
}

// One approval as a card: used on Home (pending ones) and on the Approvals screen.
export function approvalCard(a, onChange) {
  const act = async (verb, btn) => {
    btn.disabled = true;
    try {
      const r = await api(`/api/actions/${a.id}/${verb}`, { method: "POST" });
      toast(r.ok === false ? r.error : verb === "deny" ? "Denied" : r.status === "executed" ? "Done" : `Finished: ${r.status}`);
    } catch (e) { toast(e.message); }
    window.dispatchEvent(new Event("fungo:changed")); onChange?.();
  };
  const pending = a.status === "pending";
  return h("article", { class: `card approval ${pending ? "pending" : ""}` },
    h("header", { class: "card-head" }, tile("approval"),
      h("div", { class: "grow" }, h("h3", {}, String(a.summary || "").replace(/^\[[^\]]+\]\s*/, "")),
        h("p", { class: "sub" }, `${PRETTY[a.connector] || a.connector} · ${ago(a.created_at)}`)),
      pending ? null : h("span", { class: `state s-${a.status}` }, STATUS[a.status] || a.status)),
    Object.keys(a.args || {}).length ? h("div", { class: "inset" }, argRows(a.args)) : null,
    h("details", { class: "more" }, h("summary", {}, "Full details"), h("pre", {}, `${a.connector} › ${a.tool}\n` + JSON.stringify(a.args, null, 2))),
    pending ? h("div", { class: "card-actions two" },
      h("button", { class: "btn soft", onClick: (e) => act("deny", e.currentTarget) }, "Deny"),
      h("button", { class: "btn primary", onClick: (e) => act("approve", e.currentTarget) }, "Approve")) : null);
}

export async function actions(main) {
  const list = h("div", { class: "board" });
  main.append(h("div", { class: "crumbs" }, h("a", { href: "#/home" }, "Home"), h("span", {}, "Approvals")),
    h("p", { class: "lede" }, "Fungo asks before it changes anything outside: sending an email, creating an event, writing a note."), list);
  async function load() {
    const all = await api("/api/actions");
    const pending = all.filter((a) => a.status === "pending"), rest = all.filter((a) => a.status !== "pending").slice(0, 20);
    list.replaceChildren(...pending.map((a) => approvalCard(a, load)), ...rest.map((a) => approvalCard(a, load)));
    if (!all.length) list.replaceChildren(h("p", { class: "empty" }, "Nothing has needed your approval yet."));
  }
  await load();
}
