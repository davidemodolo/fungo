import { api, AuthError } from "./api.js";
import { h, icon, sheet } from "./ui.js";
import { dock as makeDock, setHandler } from "./composer.js";
import { wizard } from "./pages/wizard.js";
import { login } from "./pages/login.js";
import { home } from "./pages/home.js";
import { chat } from "./pages/chat.js";
import { actions } from "./pages/actions.js";
import { dream } from "./pages/memory.js";
import { apps, activity, settings } from "./pages/more.js";

const root = document.getElementById("app");
const PAGES = { home, chat, actions, dream, memory: dream, apps, activity, settings };
const MENU = [
  ["actions", "Approvals", "shield", "What is waiting for you, and what ran"],
  ["dream", "Memory", "spark", "What Fungo knows about you, and its dreams"],
  ["apps", "Apps", "apps", "What Fungo can use, and how freely"],
  ["activity", "Activity", "pulse", "Actions, background jobs, model calls"],
  ["settings", "Settings", "gear", "Cloud model, notifications, appearance"],
];

let pendingCount = 0;
const dock = makeDock({ onLeft: () => {}, onMenu: openMenu });

function openMenu() {
  sheet("Fungo", (body, close) => {
    body.append(h("nav", { class: "menu", "aria-label": "Sections" }, MENU.map(([id, label, ico, hint]) =>
      h("a", { href: `#/${id}`, onClick: close }, h("span", { class: "tile t-soft" }, icon(ico, 17)),
        h("span", { class: "grow" }, h("b", {}, label), h("small", {}, hint)),
        id === "actions" && pendingCount ? h("span", { class: "count" }, pendingCount) : null, icon("chevron", 16)))),
    h("button", { class: "btn ghost wide", onClick: async () => { close(); await api("/api/logout", { method: "POST" }); done(); } },
      icon("out", 17), "Sign out"));
  });
}

async function refreshBadges() {
  try {
    const acts = await api("/api/actions?status=pending");
    pendingCount = acts.filter((a) => a.status === "pending").length;
    dock.setBadge(pendingCount);
    if (navigator.setAppBadge) navigator.setAppBadge(pendingCount).catch(() => {});
  } catch { /* signed out or offline: nothing to show */ }
}

let state = null;   // { setup_done, signed_in }
let reloadPage = null;  // what the page on screen returned: reloads its data in place
let seq = 0;        // only the latest navigation may draw, so quick clicks cannot interleave pages
async function route() {
  const my = ++seq;
  let name = (location.hash.replace(/^#\//, "") || "home").split("?")[0];
  if (!state) {
    const [s, me] = await Promise.all([api("/api/setup/status"), api("/api/me")]);
    state = { setup_done: s.setup_done, signed_in: me.signed_in, setup: s };
  }
  setHandler(null);
  document.body.classList.remove("thinking", "listening");
  const view = h("div", { class: "view" });
  let signedIn = false, reload = null;
  if (!state.setup_done) { document.body.dataset.page = "wizard"; view.append(await wizard(state.setup, done)); }
  else if (!state.signed_in) { document.body.dataset.page = "login"; view.append(await login(done)); }
  else {
    signedIn = true;
    if (!PAGES[name] || name === "more") name = "home";
    document.body.dataset.page = name;
    const main = h("main", { id: "main", class: `page page-${name}` });
    view.append(main);
    if (name === "home") dock.setLeft("chat", "Chat", () => { location.hash = "#/chat"; });
    else dock.setLeft("home", "Home", () => { location.hash = "#/home"; });
    try { reload = await PAGES[name](main, { dock, refreshBadges }); }
    catch (e) { if (!(e instanceof AuthError)) main.append(h("p", { class: "err" }, e.message)); }
  }
  if (my !== seq) return;
  root.replaceChildren(view);
  reloadPage = typeof reload === "function" ? reload : null;
  live(signedIn);
  if (signedIn) { if (!dock.el.isConnected) document.body.append(dock.el); refreshBadges(); }
  else dock.el.remove();
  window.scrollTo(0, name === "chat" ? document.body.scrollHeight : 0);
}
function done() { state = null; if (location.hash === "#/home") route(); else location.hash = "#/home"; }

// Live updates: the server says when something changed (a new card, an approval, a finished job,
// a change made on another device) and the page on screen reloads its data, no page refresh.
// Coming back to the app does the same, since a phone drops the stream in the background.
let events = null, soon = 0;
function changed() {
  clearTimeout(soon);
  soon = setTimeout(() => { if (!state?.signed_in || document.hidden) return; refreshBadges(); reloadPage?.().catch(() => {}); }, 300);
}
function live(on) {
  if (!on) { events?.close(); events = null; return; }
  if (events) return;
  events = new EventSource("/api/events");
  events.onmessage = changed;
  let reconnected = false;
  events.onopen = () => { if (reconnected) changed(); };   // catch up on what happened while away
  events.onerror = () => {
    reconnected = true;
    // A refused or failed answer (core restarting, signed out) closes it for good: try again later.
    if (events?.readyState === EventSource.CLOSED) { events = null; setTimeout(() => live(!!state?.signed_in), 5000); }
  };
}

window.addEventListener("hashchange", route);
window.addEventListener("fungo:auth", () => { if (state) { state.signed_in = false; route(); } });
window.addEventListener("fungo:changed", refreshBadges);
document.addEventListener("visibilitychange", () => { if (!document.hidden) changed(); });
route();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
