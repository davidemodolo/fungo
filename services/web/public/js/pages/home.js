// Home: what Fungo surfaced on its own, as floating cards. Approvals waiting for you come first.
// Two kinds of card: "notes" are one glanceable line (low priority, nothing to do) that open on
// tap; "action" cards (priority 2 and up, or with suggested prompts) show their buttons.
import { api } from "../api.js";
import { h, ago, toast, tile, icon, orb, richText, avatars, facts, changes, PRETTY } from "../ui.js";
import { approvalCard } from "./actions.js";
import { player } from "./player.js";

const isNote = (c) => c.priority <= 1 && !c.suggested_prompts.length;
const greeting = () => { const hr = new Date().getHours(); return hr < 5 ? "Good night" : hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening"; };

// The layout is organic rather than a grid: columns are centred on their own, so each starts at a
// different height; cards keep their own width and lean towards the middle of the page; what needs
// you (approvals, urgent cards) sits in the middle column.
export async function home(main, { dock }) {
  const flow = h("section", { class: "flow" });
  const summary = h("span", { class: "summary" });
  main.append(h("header", { class: "hello" },
    h("h1", {}, greeting()),
    h("p", { class: "date" }, new Date().toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" }), summary)), flow);

  let first = [], rest = [];
  // What is playing on Spotify, if connected: one more floating card, refreshed on its own.
  const music = player(main, () => load());
  const cols = () => (innerWidth >= 1040 ? 3 : innerWidth >= 680 ? 2 : 1);
  let shown = 0;
  function lay(force, tries = 0) {
    const n = cols();
    if (n === shown && !force) return;
    // Heights are known only once the page is on screen; the router attaches it after this runs.
    if (!flow.isConnected) { if (tries < 60) requestAnimationFrame(() => lay(true, tries + 1)); return; }
    shown = n;
    const columns = Array.from({ length: n }, () => h("div", { class: "col" }));
    flow.replaceChildren(...columns);
    const middle = columns[Math.floor((n - 1) / 2)];
    first.forEach((c) => middle.append(c));
    for (const c of rest) columns.reduce((x, y) => (y.offsetHeight < x.offsetHeight ? y : x)).append(c);
  }
  const onResize = () => (main.isConnected ? lay(false) : removeEventListener("resize", onResize));
  addEventListener("resize", onResize);

  // Cards, approvals and whether music is playing; drawn again only when one of them changed.
  const load = changes(async () => {
    const [cards, acts] = await Promise.all([api("/api/cards"), api("/api/actions?status=pending"), music.refresh()]);
    return { cards, pending: acts.filter((a) => a.status === "pending"), music: music.active };
  }, ({ cards, pending }) => {
    const fresh = cards.filter((c) => c.status === "new").length;
    summary.textContent = pending.length || cards.length
      ? " · " + ([pending.length ? `${pending.length} waiting for your approval` : "", fresh ? `${fresh} new` : ""].filter(Boolean).join(", ") || "all caught up")
      : "";
    if (!pending.length && !cards.length && !music.active) {
      first = []; rest = []; shown = 0;
      flow.replaceChildren(h("div", { class: "empty-home" }, orb("idle", 150),
        h("p", {}, "Nothing needs you right now."),
        h("p", { class: "hint" }, "Fungo keeps an eye on your mail and calendar, and puts anything worth your time here.")));
      return;
    }
    const urgent = (c) => !isNote(c) && c.priority >= 3;
    first = [...pending.map((a) => approvalCard(a, load)), ...cards.filter(urgent).map(card)];
    rest = [...(music.active ? [music.el] : []), ...cards.filter((c) => !urgent(c)).map(card)];
    main.classList.toggle("few", pending.length + cards.length <= 9);
    lay(true);
  });

  function card(c) {
    const src = c.sources?.[0] || "fungo";
    const done = async (path, body, msg) => { await api(path, { method: "POST", body }); if (msg) toast(msg); load(); };
    const ask = async (p) => {
      const r = await api(`/api/cards/${c.id}/ask`, { method: "POST" });
      sessionStorage.setItem("fungo:conv", r.conversation_id);
      if (p) sessionStorage.setItem("fungo:prefill", p);
      location.hash = "#/chat";
    };
    const why = c.why ? h("p", { class: "why", hidden: true }, c.why) : null;
    const extras = [c.people?.length > 1 ? avatars(c.people) : null, c.facts?.length ? facts(c.facts) : null];
    const foot = h("footer", { class: "card-foot" },
      why ? h("button", { class: "link", "aria-expanded": "false", onClick: (e) => {
        why.hidden = !why.hidden; e.currentTarget.setAttribute("aria-expanded", String(!why.hidden)); } }, "Why this?") : null,
      h("button", { class: "link", onClick: () => ask(null) }, "Ask about it"),
      h("span", { class: "grow" }),
      h("button", { class: "icon-btn", "aria-label": "Useful", title: "Useful", "aria-pressed": String(c.feedback === "useful"),
        onClick: () => done(`/api/cards/${c.id}/feedback`, { feedback: "useful" }, "Thanks, noted") }, icon("thumb", 17)),
      h("button", { class: "icon-btn flip", "aria-label": "Not useful", title: "Not useful", "aria-pressed": String(c.feedback === "not_useful"),
        onClick: () => { const note = prompt("What was wrong? (optional)") ?? ""; done(`/api/cards/${c.id}/feedback`, { feedback: "not_useful", note }, "Noted, Fungo will learn from it"); } }, icon("thumb", 17)),
      h("button", { class: "icon-btn", "aria-label": "Archive", title: "Archive", onClick: () => done(`/api/cards/${c.id}/dismiss`) }, icon("x", 17)));
    if (c.status === "new") api(`/api/cards/${c.id}/seen`, { method: "POST" }).catch(() => {});

    if (isNote(c)) {
      // One line at a glance; the details and the feedback buttons open on tap.
      const more = h("div", { class: "note-more", hidden: true }, c.body ? h("p", { class: "body" }, c.body) : null, why, foot);
      const line = h("button", { class: "note-line", "aria-expanded": "false", onClick: () => {
        more.hidden = !more.hidden; line.setAttribute("aria-expanded", String(!more.hidden)); } },
        h("span", { class: "note-text" }, richText(c.title)));
      return h("article", { class: `card note ${c.status === "new" ? "fresh" : ""}` }, line, ...extras.filter(Boolean), more);
    }
    const [first, ...others] = c.suggested_prompts.slice(0, 3);
    // The feedback row opens on tap, so a card at rest shows only what it is about.
    const toggle = (e) => {
      if (e.target.closest("button, a, input, textarea")) return;
      if (e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return;
      if (e.type === "keydown") e.preventDefault();
      const open = e.currentTarget.classList.toggle("open");
      e.currentTarget.setAttribute("aria-expanded", String(open));
    };
    return h("article", { class: `card p${c.priority} ${c.status === "new" ? "fresh" : ""}`, tabindex: "0", "aria-expanded": "false",
      onClick: toggle, onKeydown: toggle },
      h("header", { class: "card-head" }, tile(src),
        h("div", { class: "grow" }, h("h3", {}, richText(c.title, { tags: false })),
          h("p", { class: "sub" }, c.priority === 3 ? h("span", { class: "urgent" }, "Urgent") : null,
            `${PRETTY[src] || "Fungo"} · ${ago(c.created_at)}`))),
      c.body ? h("p", { class: "body" }, richText(c.body)) : null,
      ...extras, why,
      first ? h("div", { class: "card-actions" },
        h("button", { class: "btn soft wide", onClick: () => ask(first) }, first),
        others.length ? h("div", { class: "more-prompts" }, others.map((p) => h("button", { class: "link", onClick: () => ask(p) }, p))) : null) : null,
      foot);
  }
  await load();
  return load;
}
