// Home card for what is playing on Spotify (ADR 0012): one compact row tinted with the colour of
// the cover, like a widget. Hidden when Spotify is not connected or no device is playing.
// Refreshes every 15 seconds while Home is on screen. The buttons go through the gatekeeper like
// any other action.
import { api } from "../api.js";
import { h, icon, tile, toast } from "../ui.js";

// relayout() is called when the card appears or disappears (a device started or stopped).
export function player(main, relayout) {
  const cover = h("div", { class: "cover" });
  const title = h("b", {}), sub = h("small", {});
  const playBtn = h("button", { class: "mbtn main", type: "button" });
  const nextBtn = h("button", { class: "mbtn", type: "button", "aria-label": "Next", title: "Next", onClick: () => control("next_track") }, icon("next", 16));
  const el = h("article", { class: "card music", "aria-label": "Now playing on Spotify" },
    cover, h("div", { class: "meta" }, title, sub), playBtn, nextBtn);
  playBtn.addEventListener("click", () => control(state.playing ? "pause" : "play"));

  let state = {}, poll = null, lastImage = "";
  const self = { el, active: false, refresh };

  function paint() {
    const it = state.item || {};
    title.textContent = it.name || "";
    sub.textContent = it.artists || it.show || it.owner || "";
    el.title = state.device ? `Playing on ${state.device}` : "";
    if (it.image !== lastImage) {
      lastImage = it.image;
      if (it.image) {
        const img = h("img", { src: it.image, alt: "" });
        img.addEventListener("load", () => tint(img));
        cover.replaceChildren(img);
      } else { cover.replaceChildren(tile("spotify")); el.style.removeProperty("--tint"); }
    }
    const label = state.playing ? "Pause" : "Play";
    playBtn.replaceChildren(icon(state.playing ? "pause" : "play", 16));
    playBtn.setAttribute("aria-label", label); playBtn.title = label;
    el.classList.toggle("paused", !state.playing);
  }

  // The card takes the colour of the cover, darkened so white text stays readable. The cover comes
  // from our own origin (core proxies it), so the canvas can read it.
  function tint(img) {
    try {
      const c = document.createElement("canvas"); c.width = c.height = 12;
      const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(img, 0, 0, 12, 12);
      const d = g.getImageData(0, 0, 12, 12).data;
      let r = 0, gr = 0, b = 0, w = 0;
      for (let i = 0; i < d.length; i += 4) {
        const mx = Math.max(d[i], d[i + 1], d[i + 2]), mn = Math.min(d[i], d[i + 1], d[i + 2]);
        const weight = 1 + (mx - mn) / 32;  // colourful pixels count more than grey ones
        r += d[i] * weight; gr += d[i + 1] * weight; b += d[i + 2] * weight; w += weight;
      }
      const [hh, s] = hsl(r / w, gr / w, b / w);
      el.style.setProperty("--tint", `hsl(${Math.round(hh)} ${Math.round(Math.min(s, 0.55) * 100)}% 27%)`);
    } catch { el.style.removeProperty("--tint"); }
  }

  function stop() { clearInterval(poll); poll = null; }

  // Returns true when the card appeared or disappeared.
  async function refresh() {
    // The first call runs before the router puts Home on screen; later ones stop once it is gone.
    if (poll && !main.isConnected) { stop(); return false; }
    let s;
    try { s = await api("/api/spotify/now"); } catch { s = { connected: false }; }
    const was = self.active;
    state = s; self.active = !!(s.connected && s.active);
    if (self.active) paint();
    if (!s.connected) { stop(); return was; }
    poll ??= setInterval(async () => { if (!main.isConnected) stop(); else if (!document.hidden && (await refresh())) relayout(); }, 15000);
    return was !== self.active;
  }

  async function control(action) {
    try {
      const r = await api(`/api/spotify/${action}`, { method: "POST" });
      if (r.status === "pending_confirmation") toast("Waiting for your approval");
      else if (r.status === "blocked") toast(r.message || "Not allowed");
    } catch (x) { toast(x.message); }
    // Spotify takes a moment to report the new state.
    setTimeout(async () => { if (await refresh()) relayout(); }, 700);
  }

  return self;
}

function hsl(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  if (!d) return [0, 0, l];
  const s = d / (1 - Math.abs(2 * l - 1));
  const hh = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [(hh * 60 + 360) % 360, s, l];
}
