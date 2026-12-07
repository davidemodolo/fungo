// Tiny DOM helpers. All text goes through textContent: no HTML injection from model or email content.
export function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === false || v == null) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "value") el.value = v;
    else if (v === true) el.setAttribute(k, "");
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

// Line icons on a 24 px grid, drawn with the current text color. Each entry is a list of SVG elements.
const P = (d) => ["path", { d }];
const ICONS = {
  home: [P("M4 10.2 12 4l8 6.2V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z")],
  chat: [P("M5 5.5h14a1.5 1.5 0 0 1 1.5 1.5v8.5a1.5 1.5 0 0 1-1.5 1.5H10l-4.5 3.5V17H5a1.5 1.5 0 0 1-1.5-1.5V7A1.5 1.5 0 0 1 5 5.5z")],
  menu: [["circle", { cx: 7.5, cy: 7.5, r: 2 }], ["circle", { cx: 16.5, cy: 7.5, r: 2 }], ["circle", { cx: 7.5, cy: 16.5, r: 2 }], ["circle", { cx: 16.5, cy: 16.5, r: 2 }]],
  up: [P("M12 19V5M6 11l6-6 6 6")],
  mic: [["rect", { x: 9, y: 3.5, width: 6, height: 11, rx: 3 }], P("M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21")],
  stop: [["rect", { x: 7, y: 7, width: 10, height: 10, rx: 2, fill: "currentColor" }]],
  camera: [P("M4 8.5h3.2L9 6h6l1.8 2.5H20v10.5H4z"), ["circle", { cx: 12, cy: 13.5, r: 3.2 }]],
  x: [P("M6.5 6.5l11 11M17.5 6.5l-11 11")],
  plus: [P("M12 5.5v13M5.5 12h13")],
  clock: [["circle", { cx: 12, cy: 12, r: 8.5 }], P("M12 7.5V12l3 2")],
  check: [P("M5.5 12.5l4.2 4.2 8.8-9.4")],
  chevron: [P("M9.5 6l6 6-6 6")],
  thumb: [P("M7.5 10.5V20H5a1 1 0 0 1-1-1v-7.5a1 1 0 0 1 1-1zM7.5 10.5 11 4.2a1.8 1.8 0 0 1 3.3 1.3L13.6 9H18a2 2 0 0 1 2 2.4l-1.3 6.8A2.2 2.2 0 0 1 16.5 20H7.5")],
  mail: [["rect", { x: 3.5, y: 5.5, width: 17, height: 13, rx: 2 }], P("M4 7l8 6 8-6")],
  notes: [P("M7 4.5h10a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H7A1.5 1.5 0 0 1 5.5 18V6A1.5 1.5 0 0 1 7 4.5zM8.5 9h7M8.5 12h7M8.5 15h4")],
  folder: [P("M3.5 7.5a1.5 1.5 0 0 1 1.5-1.5h4l2 2h8a1.5 1.5 0 0 1 1.5 1.5V17a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 17z")],
  search: [["circle", { cx: 11, cy: 11, r: 6 }], P("M15.5 15.5 20 20")],
  globe: [["circle", { cx: 12, cy: 12, r: 8.5 }], P("M3.5 12h17M12 3.5c2.5 2.6 3.5 5.4 3.5 8.5s-1 5.9-3.5 8.5c-2.5-2.6-3.5-5.4-3.5-8.5s1-5.9 3.5-8.5z")],
  shield: [P("M12 3.5l7 2.6v5.6c0 4.2-2.9 7.6-7 8.8-4.1-1.2-7-4.6-7-8.8V6.1z"), P("M9 12l2.2 2.2L15.2 10")],
  spark: [P("M12 3.5c.7 4.3 3.2 6.8 7.5 7.5-4.3.7-6.8 3.2-7.5 7.5-.7-4.3-3.2-6.8-7.5-7.5 4.3-.7 6.8-3.2 7.5-7.5z")],
  apps: [["rect", { x: 4.5, y: 4.5, width: 6, height: 6, rx: 1.8 }], ["rect", { x: 13.5, y: 4.5, width: 6, height: 6, rx: 1.8 }], ["rect", { x: 4.5, y: 13.5, width: 6, height: 6, rx: 1.8 }], ["rect", { x: 13.5, y: 13.5, width: 6, height: 6, rx: 1.8 }]],
  pulse: [P("M3.5 12h4l2-5 4 10 2-5h5")],
  gear: [["circle", { cx: 12, cy: 12, r: 3 }], P("M12 3.5v2.2M12 18.3v2.2M3.5 12h2.2M18.3 12h2.2M6 6l1.6 1.6M16.4 16.4 18 18M6 18l1.6-1.6M16.4 7.6 18 6")],
  play: [P("M8 5.5v13l10.5-6.5z")],
  pause: [P("M8.5 5.5v13M15.5 5.5v13")],
  next: [P("M6.5 6l8 6-8 6zM17.5 5.5v13")],
  prev: [P("M17.5 6l-8 6 8 6zM6.5 5.5v13")],
  music: [P("M9 17.5V6.5l10-2v11"), ["circle", { cx: 6.8, cy: 17.5, r: 2.3 }], ["circle", { cx: 16.8, cy: 15.5, r: 2.3 }]],
  out: [P("M14 4.5h4a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5h-4M10 8l-4 4 4 4M6 12h9")],
};
const NS = "http://www.w3.org/2000/svg";
export function icon(name, size = 20) {
  const svg = document.createElementNS(NS, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: size, height: size, fill: "none", stroke: "currentColor",
    "stroke-width": 1.6, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", class: "icon" })) svg.setAttribute(k, v);
  for (const [tag, attrs] of ICONS[name] || []) {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    svg.append(el);
  }
  return svg;
}

// Round, translucent icon button (the corner buttons of the app).
export const roundBtn = (name, label, onClick, cls = "") =>
  h("button", { type: "button", class: `round ${cls}`, "aria-label": label, title: label, onClick }, icon(name, 18));

// The soft blob that stands for the assistant. Variants: idle (grey shell, cyan core), dream (iridescent), warm.
export const orb = (variant = "idle", size = 160) =>
  h("div", { class: `orb orb-${variant}`, style: `--size:${size}px`, "aria-hidden": "true" }, h("i"), h("i"), h("i"));

// App tile: small rounded square with the app glyph, shown at the top left of a card.
const TILES = { mail: ["mail", "t-mail"], notes: ["notes", "t-notes"], files: ["folder", "t-files"],
  search: ["search", "t-web"], fetch: ["globe", "t-web"], spotify: ["music", "t-music"], approval: ["shield", "t-dark"], fungo: ["spark", "t-dark"] };
export function tile(kind) {
  if (kind === "calendar") {
    const d = new Date();
    return h("span", { class: "tile t-cal", "aria-hidden": "true" },
      h("small", {}, d.toLocaleDateString(undefined, { weekday: "short" })), h("b", {}, d.getDate()));
  }
  const [ico, cls] = TILES[kind] || TILES.fungo;
  return h("span", { class: `tile ${cls}`, "aria-hidden": "true" }, icon(ico, 17));
}
export const PRETTY = { mail: "Email", calendar: "Calendar", notes: "Notes", files: "Files", search: "Web search", fetch: "Web pages", spotify: "Spotify" };

// Segmented pill control. options: [[value, label]]. Calls onChange(value).
export function segmented(label, options, value, onChange) {
  const box = h("div", { class: "seg", role: "radiogroup", "aria-label": label });
  const draw = (v) => box.querySelectorAll("button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.v === v)));
  for (const [v, l] of options) {
    box.append(h("button", { type: "button", role: "radio", "data-v": v, "aria-checked": String(v === value),
      onClick: () => { draw(v); onChange(v); } }, l));
  }
  return box;
}

// Bottom sheet on phones, centered panel on wide screens. Uses <dialog> for focus handling and Esc.
export function sheet(title, build) {
  const body = h("div", { class: "sheet-body" });
  const close = () => dlg.close();   // the page is usable at once; the fade out is CSS (.sheet)
  const dlg = h("dialog", { class: "sheet", "aria-label": title },
    h("div", { class: "sheet-head" }, h("h2", {}, title), roundBtn("x", "Close", close)), body);
  // However it closes (button, Esc, backdrop): out of reach and of the accessibility tree at once,
  // removed once the fade is over.
  dlg.addEventListener("close", () => { dlg.inert = true; setTimeout(() => dlg.remove(), 400); }, { once: true });
  dlg.addEventListener("click", (e) => { if (e.target === dlg) close(); });
  document.body.append(dlg);
  dlg.showModal();
  Promise.resolve(build(body, close)).catch((e) => body.append(h("p", { class: "err" }, e.message)));
  return close;
}

export function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 3200);
}

export function ago(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}
export const clock = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
export function dayLabel(ts) {
  const d = new Date(ts * 1000), today = new Date(), y = new Date();
  y.setDate(today.getDate() - 1);
  if (d.toDateString() === today.toDateString()) return "Today";
  if (d.toDateString() === y.toDateString()) return "Yesterday";
  return d.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });
}

// Minimal, safe formatting for chat: **bold**, `code`, line breaks. Everything is escaped by textContent.
export function formatText(text) {
  const frag = document.createDocumentFragment();
  const parts = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  for (const p of parts) {
    if (p.startsWith("**") && p.endsWith("**") && p.length > 4) frag.append(h("strong", {}, p.slice(2, -2)));
    else if (p.startsWith("`") && p.endsWith("`") && p.length > 2) frag.append(h("code", {}, p.slice(1, -1)));
    else frag.append(document.createTextNode(p));
  }
  return frag;
}

// Card text: **bold** plus app tags like [mail] drawn as small inline icons. Never HTML.
const APP_TAG = /(\[(?:mail|calendar|notes|files|web)\])/g;
export function richText(text, { tags = true } = {}) {
  const frag = document.createDocumentFragment();
  for (const part of String(text).split(APP_TAG)) {
    const m = part.match(/^\[(\w+)\]$/);
    if (m) { if (tags) frag.append(h("span", { class: "tag-app" }, tile(m[1] === "web" ? "search" : m[1]))); }
    else frag.append(formatText(part));
  }
  return frag;
}

// Round initials, coloured from the name so the same person always looks the same.
export function avatars(names) {
  const hue = (n) => [...n].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7);
  return h("ul", { class: "people", "aria-label": `With ${names.join(", ")}` }, names.map((n) =>
    h("li", {}, h("span", { class: "avatar", style: `--h:${hue(n)}`, "aria-hidden": "true" }, n.trim()[0]?.toUpperCase() || "?"),
      h("small", { "aria-hidden": "true" }, n.split(" ")[0]))));
}

// Small side by side figures ("October / $31.50 back").
export const facts = (list) => h("div", { class: "facts" }, list.map((f) => h("div", { class: "fact" }, h("small", {}, f.label), h("b", {}, f.value))));

let fieldCount = 0;
// Label and control are linked by id, so screen readers announce the label and a tap on it focuses the field.
export const field = (label, input, hint) => {
  input.id ||= `f${++fieldCount}`;
  return h("div", { class: "field" }, h("label", { for: input.id }, label), input, hint ? h("p", { class: "hint" }, hint) : null);
};

// Switch row: a checkbox styled as a toggle, with its label on the left.
export const toggle = (label, checked, onChange) =>
  h("label", { class: "switch" }, h("span", {}, label),
    h("input", { type: "checkbox", role: "switch", checked, onChange: (e) => onChange(e.target.checked) }));

// For screens that reload while open (server events, back to the app): fetch() gets the data,
// render(data) draws it, but only when it differs from what is on screen, so a reload that brings
// nothing new keeps what the user opened or scrolled. Overlapping reloads: the last one wins.
export function changes(fetch, render) {
  let shown = "", seq = 0;
  return async (force = false) => {
    const my = ++seq;
    const data = await fetch();
    const key = JSON.stringify(data);
    if (my !== seq || (key === shown && !force)) return;
    shown = key;
    render(data);
  };
}
