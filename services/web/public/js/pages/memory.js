// Memory, shown as Fungo's dream: the last nightly consolidation in the middle, the editable files one tap away.
import { api } from "../api.js";
import { h, icon, orb, sheet, toast, changes } from "../ui.js";

const FILES = [
  ["profile", "Profile", "Who you are. Fungo reads this in every conversation."],
  ["instructions", "Instructions", "How Fungo should behave."],
  ["memory", "Memory", "Facts Fungo has learned, one bullet per fact. Edit or delete any line."],
];

// DREAMS.md is a list of "## YYYY-MM-DD HH:MM" sections, newest last.
function parseDreams(md) {
  const out = [];
  for (const part of md.split(/^## /m).slice(1)) {
    const [head, ...rest] = part.split("\n");
    const text = rest.join("\n").trim();
    const added = text.match(/Added (\d+) facts?\.?$/);
    out.push({ when: head.trim(), text: text.replace(/\n?Added \d+ facts?\.?$/, "").trim(), added: added ? Number(added[1]) : null });
  }
  return out.reverse();
}
const nice = (when) => {
  const d = new Date(when.replace(" ", "T"));
  return isNaN(d) ? when : d.toLocaleDateString([], { day: "numeric", month: "long", year: "numeric" });
};

function editor(key, title, hint) {
  sheet(title, async (body, close) => {
    const ta = h("textarea", { "aria-label": title, class: "editor", spellcheck: "false" }, (await api(`/api/memory/${key}`)).text);
    body.append(h("p", { class: "hint" }, hint), ta,
      h("div", { class: "sheet-actions" }, h("button", { class: "btn primary wide", onClick: async () => {
        await api(`/api/memory/${key}`, { method: "PUT", body: { text: ta.value } });
        toast("Saved. The previous version is kept as a backup."); close();
      } }, "Save")));
  });
}

function search() {
  sheet("Search memory", (body) => {
    const q = h("input", { type: "search", placeholder: "A name, a place, a preference", "aria-label": "Search memory" });
    const res = h("div", { class: "results" });
    body.append(h("form", { class: "searchbar", onSubmit: async (e) => {
      e.preventDefault(); if (!q.value.trim()) return;
      const hits = await api(`/api/memory-search?q=${encodeURIComponent(q.value)}`);
      res.replaceChildren(...(hits.length ? hits.map((m) => h("div", { class: "hit" }, h("p", {}, m.chunk), h("small", {}, m.path)))
        : [h("p", { class: "empty" }, "Nothing found.")]));
    } }, icon("search", 18), q), res);
    setTimeout(() => q.focus());
  });
}

export async function dream(main) {
  const stage = h("div", {}), diary = h("div", {});
  const dreamBtn = h("button", { class: "btn soft", onClick: async () => {
    dreamBtn.disabled = true; document.body.classList.add("thinking"); toast("Dreaming…");
    try { const r = await api("/api/memory/dream", { method: "POST" }); toast(r.facts ? `Kept ${r.facts} new facts` : "Nothing new to keep"); await load(); }
    catch (e) { toast(e.message); }
    document.body.classList.remove("thinking"); dreamBtn.disabled = false;
  } }, icon("spark", 16), "Dream now");
  main.append(h("div", { class: "crumbs" }, h("a", { href: "#/home" }, "Home"), h("span", {}, "Memory")), stage,
    h("div", { class: "chips" }, ...FILES.map(([k, t, hint]) => h("button", { class: "btn soft", onClick: () => editor(k, t, hint) }, t)),
      h("button", { class: "btn soft", onClick: search }, icon("search", 16), "Search"), dreamBtn), diary);
  const load = changes(async () => (await api("/api/memory/dreams")).text, (text) => {
    const [last, ...older] = parseDreams(text);
    stage.replaceChildren(h("section", { class: "dream" }, orb("dream", 210),
      last ? h("p", { class: "date" }, nice(last.when)) : null,
      h("p", { class: "dream-text" }, last ? last.text || "Consolidated the day." : "Fungo has not dreamed yet. Every night it rereads the day's conversations and keeps what is worth remembering."),
      last?.added != null ? h("p", { class: "hint" }, last.added === 1 ? "1 new fact" : `${last.added} new facts`) : null));
    diary.replaceChildren(...(older.length ? [h("section", { class: "diary" }, h("h2", {}, "Earlier dreams"),
      h("ul", {}, older.slice(0, 20).map((d) => h("li", {}, h("small", {}, nice(d.when)), h("p", {}, d.text)))))] : []));
  });
  await load();
  return load;
}
