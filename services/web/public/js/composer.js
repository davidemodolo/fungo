// The dock at the bottom of every screen: a corner button on each side and the "Ask Fungo" pill in the middle.
// The pill is the only text input of the app. On the chat screen it sends directly; elsewhere it opens the
// chat with the text (and any photo) ready to go.
import { api } from "./api.js";
import { h, icon, roundBtn, toast } from "./ui.js";

let handler = null;            // set by the chat screen while it is open
let pending = null;            // { text, images } handed to the chat screen after navigation
export const setHandler = (fn) => { handler = fn; };
export const takePending = () => { const p = pending; pending = null; return p; };

// Shrinks a photo before upload: phones take 12 MP pictures the model does not need.
async function toDataUrl(file, max = 1280) {
  const bmp = await createImageBitmap(file);
  const k = Math.min(1, max / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas"); c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", 0.85);
}

export function dock({ onLeft, onMenu }) {
  let images = [], recorder = null, analyser = null, raf = 0;
  const text = h("textarea", { rows: 1, placeholder: "Ask Fungo", "aria-label": "Message", enterkeyhint: "send",
    onInput: sync, onKeydown: (e) => { if (e.key === "Enter" && !e.shiftKey && !matchMedia("(pointer: coarse)").matches) { e.preventDefault(); submit(); } } });
  const file = h("input", { type: "file", accept: "image/*", hidden: true, onChange: async (e) => {
    for (const f of e.target.files) images.push(await toDataUrl(f));
    e.target.value = ""; sync(); text.focus(); } });
  const thumbs = h("div", { class: "thumbs" });
  const bars = h("div", { class: "wave", "aria-hidden": "true" }, Array.from({ length: 15 }, () => h("i")));
  const cam = h("button", { type: "button", class: "pill-btn", "aria-label": "Attach a photo", title: "Attach a photo", onClick: () => file.click() }, icon("camera", 19));
  const mic = h("button", { type: "button", class: "pill-btn", "aria-label": "Record a voice message", title: "Record a voice message", onClick: toggleRec }, icon("mic", 19));
  const send = h("button", { type: "submit", class: "send", "aria-label": "Send", title: "Send" }, icon("up", 18));
  const pill = h("form", { class: "ask", onSubmit: (e) => { e.preventDefault(); submit(); } }, cam, text, bars, mic, send);
  const left = h("div", { class: "dock-side" });
  const right = h("div", { class: "dock-side" }, roundBtn("menu", "Menu", onMenu, "menu-btn"), h("span", { class: "dot", hidden: true }));
  const el = h("div", { class: "dock" }, h("div", { class: "dock-inner" }, left, h("div", { class: "dock-mid" }, thumbs, pill), right), file);

  function sync() {
    text.style.height = "auto"; text.style.height = Math.min(150, text.scrollHeight) + "px";
    const has = text.value.trim() || images.length;
    pill.classList.toggle("has", Boolean(has));
    thumbs.replaceChildren(...images.map((u, i) => h("button", { type: "button", class: "thumb", "aria-label": "Remove photo",
      onClick: () => { images.splice(i, 1); sync(); } }, h("img", { src: u, alt: "" }), h("span", {}, icon("x", 12)))));
  }
  function submit() {
    const msg = text.value.trim();
    if ((!msg && !images.length) || el.classList.contains("busy")) return;
    const payload = { text: msg, images };
    text.value = ""; images = []; sync(); text.blur();
    if (handler) handler(payload);
    else { pending = payload; location.hash = "#/chat"; }
  }

  async function toggleRec() {
    if (recorder) { recorder.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks = []; recorder = new MediaRecorder(stream);
      recorder.ondataavailable = (e) => chunks.push(e.data);
      try {
        const ctx = new AudioContext(); analyser = ctx.createAnalyser(); analyser.fftSize = 64;
        ctx.createMediaStreamSource(stream).connect(analyser);
        recorder.addEventListener("stop", () => ctx.close());
      } catch { analyser = null; }
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop()); cancelAnimationFrame(raf);
        pill.classList.remove("rec"); mic.replaceChildren(icon("mic", 19)); mic.setAttribute("aria-label", "Record a voice message");
        document.body.classList.remove("listening");
        const blob = new Blob(chunks, { type: recorder.mimeType }); recorder = null;
        const fd = new FormData();
        fd.append("file", blob, "voice." + (blob.type.includes("ogg") ? "ogg" : blob.type.includes("mp4") ? "mp4" : "webm"));
        pill.classList.add("transcribing"); text.placeholder = "Transcribing";
        try { const r = await api("/api/transcribe", { method: "POST", body: fd }); text.value = (text.value + " " + r.text).trim(); sync(); text.focus(); }
        catch (e) { toast(e.message); }
        pill.classList.remove("transcribing"); text.placeholder = "Ask Fungo";
      };
      recorder.start();
      pill.classList.add("rec"); document.body.classList.add("listening");
      mic.replaceChildren(icon("stop", 19)); mic.setAttribute("aria-label", "Stop recording");
      animate();
    } catch { toast("Microphone not available. Check the browser permission."); }
  }
  function animate() {
    const data = analyser ? new Uint8Array(analyser.frequencyBinCount) : null;
    const step = (t) => {
      if (data) analyser.getByteFrequencyData(data);
      bars.querySelectorAll("i").forEach((b, i) => {
        const v = data ? data[(i + 1) % data.length] / 255 : 0.35 + 0.3 * Math.sin(t / 180 + i);
        b.style.transform = `scaleY(${0.15 + Math.min(1, v * 1.4)})`;
      });
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
  }

  return {
    el,
    setLeft(name, label, fn) { left.replaceChildren(roundBtn(name, label, fn || onLeft)); },
    setBadge(n) { const d = right.querySelector(".dot"); d.hidden = !n; d.textContent = n > 9 ? "9+" : n; },
    setBusy(b) { el.classList.toggle("busy", b); send.disabled = b; },
    fill(t) { text.value = t; sync(); text.focus(); },
  };
}
