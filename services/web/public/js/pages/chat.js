// Conversation: the assistant writes on the page, your messages sit in soft bubbles on the right.
// The text box is the dock pill (composer.js); this screen registers itself as its sender.
import { api, chatStream } from "../api.js";
import { h, icon, orb, roundBtn, segmented, sheet, formatText, ago, clock, dayLabel, tile, PRETTY } from "../ui.js";
import { setHandler, takePending } from "../composer.js";
import { approvalCard } from "./actions.js";

const SUGGESTIONS = ["What is on my calendar today?", "Anything important in my mail?", "Remember that I prefer short answers"];
const BUILTIN = { memory_save: "Saved to memory", memory_search: "Searched memory", actions__get_status: "Checked an approval" };
const toolLabel = (name) => {
  if (BUILTIN[name] || !name.includes("__")) return { conn: "fungo", text: BUILTIN[name] || name.replace(/_/g, " ") };
  const [conn, tool] = name.split("__");
  return { conn, text: `${PRETTY[conn] || conn}: ${tool.replace(/_/g, " ")}` };
};

export async function chat(main, { dock }) {
  let conv = sessionStorage.getItem("fungo:conv") || localStorage.getItem("fungo:lastconv") || null;
  sessionStorage.removeItem("fungo:conv");
  let force = null, sending = false, lastDay = "", lastTs = 0;
  const settings = await api("/api/settings");
  const cloudOn = settings.cloud.enabled && settings.cloud.api_key;

  const log = h("div", { class: "log", "aria-live": "polite" });
  const top = h("div", { class: "topbar" },
    roundBtn("clock", "History", showHistory),
    cloudOn ? segmented("Model", [["auto", "Auto"], ["local", "Local"], ["cloud", "Cloud"]], "auto", (v) => { force = v === "auto" ? null : v; }) : h("span"),
    roundBtn("plus", "New conversation", newChat));
  main.append(top, log);

  function stamp(ts) {
    if (!ts) return;
    const day = dayLabel(ts);
    if (day !== lastDay || ts - lastTs > 3600) log.append(h("p", { class: "stamp" }, `${day} ${clock(ts)}`));
    lastDay = day; lastTs = ts;
  }
  function userMsg(text, imgs = [], ts = Date.now() / 1000) {
    stamp(ts);
    const el = h("div", { class: "msg user" }, ...imgs.map((u) => h("img", { src: u, alt: "Attached photo" })), text ? formatText(text) : null);
    log.append(el); return el;
  }
  function botMsg(text, meta = {}, ts) {
    stamp(ts);
    const body = h("div", { class: "text" }, formatText(text));
    const pills = h("div", { class: "pills" });
    if (meta.answered_by) pills.append(wherePill(meta.answered_by));
    const el = h("div", { class: "msg assistant" }, body, pills);
    log.append(el); return { el, body, pills };
  }
  // An action the assistant prepared in this chat is approved here, under its answer.
  async function approvalIn(el, id) {
    const slot = h("div", { class: "inline-approval" });
    el.append(slot);
    const draw = async () => {
      try { slot.replaceChildren(approvalCard(await api(`/api/actions/${id}`), draw)); } catch { slot.remove(); }
    };
    await draw();
  }
  const wherePill = (t) => h("span", { class: "pill" }, icon(t === "cloud" ? "globe" : "spark", 13), t === "cloud" ? "Answered by the cloud model" : "Answered locally");

  function empty() {
    log.replaceChildren(h("div", { class: "chat-empty" }, orb("warm", 120),
      h("h1", {}, "What can I do for you?"),
      h("p", { class: "hint" }, "Fungo can read your mail and calendar, search the web and remember things about you."),
      h("div", { class: "suggest" }, SUGGESTIONS.map((s) => h("button", { class: "btn soft", onClick: () => dock.fill(s) }, s)))));
    lastDay = ""; lastTs = 0;
  }
  async function open(id) {
    conv = id; localStorage.setItem("fungo:lastconv", id);
    const c = await api(`/api/conversations/${id}`);
    log.replaceChildren(); lastDay = ""; lastTs = 0;
    if (!c.messages.length) return empty();
    for (const m of c.messages) {
      if (m.role === "user") userMsg(m.content, [], m.created_at);
      else if (m.role === "assistant") {
        const { el } = botMsg(m.content, m.meta, m.created_at);
        for (const id of m.meta?.actions || []) approvalIn(el, id);
      }
    }
    window.scrollTo(0, document.body.scrollHeight);
  }
  function newChat() { conv = null; localStorage.removeItem("fungo:lastconv"); empty(); }

  function showHistory() {
    sheet("Conversations", async (body, close) => {
      const list = await api("/api/conversations");
      if (!list.length) { body.append(h("p", { class: "empty" }, "No conversations yet.")); return; }
      body.append(h("ul", { class: "rows" }, list.map((c) => {
        const li = h("li", { class: "row-item" },
          h("button", { class: "row-main", onClick: () => { close(); open(c.id); } },
            h("b", {}, c.title || "Conversation"), h("small", {}, ago(c.updated_at))),
          h("button", { class: "icon-btn", "aria-label": `Delete conversation ${c.title}`, title: "Delete", onClick: async () => {
            await api(`/api/conversations/${c.id}`, { method: "DELETE" }); li.remove();
            if (c.id === conv) newChat(); } }, icon("x", 16)));
        return li;
      })));
    });
  }

  async function send({ text, images }) {
    if (sending) return;
    sending = true; dock.setBusy(true);
    if (log.querySelector(".chat-empty")) log.replaceChildren();
    userMsg(text, images);
    const { el, body, pills } = botMsg("");
    const dots = h("span", { class: "dots", "aria-label": "Thinking" }, h("i"), h("i"), h("i"));
    body.replaceChildren(dots);
    document.body.classList.add("thinking");
    el.scrollIntoView({ block: "end", behavior: "smooth" });
    let acc = "";
    const live = new Map();
    try {
      await chatStream({ message: text || "What is in this photo?", conversation_id: conv, images, force }, (ev) => {
        if (ev.type === "start") { conv = ev.conversation_id; localStorage.setItem("fungo:lastconv", conv); }
        if (ev.type === "delta") { acc += ev.text; body.replaceChildren(formatText(acc)); }
        if (ev.type === "tool") {
          const { conn, text: label } = toolLabel(ev.name);
          let p = live.get(ev.name);
          if (!p) { p = h("span", { class: "pill" }); live.set(ev.name, p); pills.append(p); }
          if (ev.status === "running") p.replaceChildren(h("span", { class: "spin" }), label);
          else if (ev.status === "pending_confirmation") {
            p.replaceChildren(tile(conn), label);
            if (ev.action_id) approvalIn(el, ev.action_id);
            window.dispatchEvent(new Event("fungo:changed"));
          } else p.replaceChildren(tile(conn), label, ev.status === "ok" ? "" : ` (${ev.status})`);
        }
        if (ev.type === "done" && ev.answered_by) pills.append(wherePill(ev.answered_by));
        if (ev.type === "error") body.replaceChildren(h("span", { class: "err" }, ev.message));
        window.scrollTo({ top: document.body.scrollHeight });
      });
      if (!acc && body.contains(dots)) body.replaceChildren();
    } catch (e) { body.replaceChildren(h("span", { class: "err" }, e.message)); }
    document.body.classList.remove("thinking");
    sending = false; dock.setBusy(false);
  }

  setHandler(send);
  if (conv) await open(conv).catch(newChat); else empty();
  const pend = takePending(), pre = sessionStorage.getItem("fungo:prefill");
  sessionStorage.removeItem("fungo:prefill");
  if (pend) send(pend);
  else if (pre) send({ text: pre, images: [] });
}
