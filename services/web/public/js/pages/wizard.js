// First run wizard: shown only while setup is not done. One question per screen, on the same fog as the app.
import { api } from "../api.js";
import { h, field, orb, segmented, tile, toggle, PRETTY } from "../ui.js";
import { accountsPanel } from "../accounts.js";

const MODES = [["read_only", "Read only"], ["review", "Ask first"], ["read_write", "Free"]];
const MODE_HELP = "Read only: Fungo can look but never change anything. Ask first: changes wait for your approval. Free: changes run right away, and are still logged.";
const NAMES = ["Welcome", "Password", "About you", "Accounts", "Apps", "Notifications", "Cloud", "Ready"];
const ORBS = ["idle", "idle", "dream", "idle", "idle", "idle", "idle", "warm"];

export async function wizard(setup, onDone) {
  const data = {
    setup_token: "", password: "", password2: "", language: setup.default_language || "it",
    profile_text: "", instructions_text: "", connector_modes: {},
    cloud: { provider: "", model: "", api_key: "", base_url: "", fallback: false },
    proactive: { quiet_hours: { start: "22:00", end: "07:30" }, digest_time: "08:00", max_notifications_per_day: 6 },
  };
  let checks = null, step = 0, error = "", busy = false;
  const box = h("div", { class: "wizard" });

  try { checks = await api("/api/setup/checks"); } catch (e) { error = e.message; }

  const input = (key, obj = data, props = {}) => h("input", { value: obj[key] ?? "", ...props,
    onInput: (e) => { obj[key] = e.target.type === "number" ? Number(e.target.value) : e.target.value; } });
  const area = (key, ph) => h("textarea", { placeholder: ph, onInput: (e) => { data[key] = e.target.value; } }, data[key]);
  const nav = (next = "Continue", back = true) => h("div", { class: "wizard-nav" },
    h("button", { class: "btn primary wide", type: "submit", disabled: busy }, next),
    back && step > 0 ? h("button", { class: "btn ghost", type: "button", onClick: () => go(step - 1) }, "Back") : null);
  const go = (n) => { step = n; error = ""; draw(); };
  const status = (ok, label) => h("li", { class: "row-item" }, h("span", { class: "grow" }, label),
    h("span", { class: `state ${ok ? "s-executed" : "s-pending"}` }, ok ? "Ready" : "Starting"));

  const pages = [
    () => [
      h("h1", {}, "Welcome to Fungo"),
      h("p", { class: "lede" }, "A personal assistant that runs on your own computer. Your data stays here. Setup takes about two minutes."),
      checks ? h("ul", { class: "rows checks", "aria-label": "System check" },
        Object.entries(checks.services).map(([k, ok]) => status(ok, k))) : null,
      checks && !checks.services.sqush ? h("p", { class: "hint" },
        "The language model is still starting, it can take a couple of minutes. You can go on: Fungo will answer once it is ready.") : null,
      setup.needs_setup_token ? field("Setup token", input("setup_token", data, { autocomplete: "off", spellcheck: "false" }),
        "Printed by make init and saved as SETUP_TOKEN in the .env file. It proves you own this machine.") : null,
      nav("Start", false)],
    () => [
      h("h1", {}, "Choose a password"),
      h("p", { class: "lede" }, "You will use it to sign in from your phone and laptop. At least 8 characters."),
      field("Password", input("password", data, { type: "password", autocomplete: "new-password", required: true })),
      field("Repeat password", input("password2", data, { type: "password", autocomplete: "new-password", required: true })),
      nav()],
    () => [
      h("h1", {}, "About you"),
      h("p", { class: "lede" }, "Fungo reads this in every conversation. You can change it later in Memory."),
      field("Language", segmented("Assistant language", [["it", "Italiano"], ["en", "English"]], data.language, (v) => { data.language = v; })),
      field("Who are you? (optional)", area("profile_text", "My name is… I work as… My family…")),
      field("How should Fungo behave? (optional)", area("instructions_text", "Short answers. Be informal. Never suggest…")),
      nav()],
    () => [
      h("h1", {}, "Connect your mail and calendar"),
      h("p", { class: "lede" }, "Fungo signs in with an app password: a separate password you can revoke at any time, without giving away your real one. You can skip this and do it later from Menu, Apps."),
      accountsPanel({ token: data.setup_token, signedIn: false }),
      nav()],
    () => [
      h("h1", {}, "What can Fungo use?"),
      h("p", { class: "lede" }, MODE_HELP),
      checks?.connectors?.length ? h("div", { class: "panel" }, checks.connectors.map((c) => {
        data.connector_modes[c.name] ??= c.mode;
        const name = PRETTY[c.name] || c.name;
        return h("div", { class: "app-row" },
          h("div", { class: "app-id" }, tile(c.name), h("div", { class: "grow" }, h("b", {}, name),
            h("small", {}, h("span", { class: `status ${c.reachable ? "on" : "off"}` }), c.reachable ? "Connected" : "Not set up yet"))),
          segmented(`${name} permission`, MODES, data.connector_modes[c.name], (v) => { data.connector_modes[c.name] = v; }));
      })) : h("p", { class: "hint" }, "No apps found. Fungo works without them."),
      nav()],
    () => [
      h("h1", {}, "Notifications"),
      h("p", { class: "lede" }, "Fungo tells you about things that matter, and stays quiet at night."),
      h("div", { class: "pair" },
        field("Quiet from", input("start", data.proactive.quiet_hours, { type: "time" })),
        field("Until", input("end", data.proactive.quiet_hours, { type: "time" }))),
      h("div", { class: "pair" },
        field("Daily digest at", input("digest_time", data.proactive, { type: "time" })),
        field("Maximum notifications per day", input("max_notifications_per_day", data.proactive, { type: "number", min: 1, max: 50 }))),
      h("p", { class: "hint" }, "At the end you get the details to connect the ntfy app on your phone."),
      nav()],
    () => [
      h("h1", {}, "Cloud model (optional)"),
      h("p", { class: "lede" }, "Fungo works fully on your own computer. With an API key, chat can use a cloud model when the local one is unavailable, or when you ask for it. Background work on your mail and memory never goes to the cloud."),
      field("Provider", h("select", { onChange: (e) => { data.cloud.provider = e.target.value; } },
        [["", "None"], ...setup.providers.map((p) => [p, p]), ["custom", "Other (OpenAI compatible)"]]
          .map(([v, l]) => h("option", { value: v, selected: v === data.cloud.provider }, l)))),
      field("Model name", input("model", data.cloud, { placeholder: "for example claude-sonnet-5-5" })),
      field("API key", input("api_key", data.cloud, { type: "password", autocomplete: "off" })),
      field("Base URL (only for Other)", input("base_url", data.cloud, { placeholder: "https://…/v1" })),
      toggle("Use the cloud automatically when the local model fails", data.cloud.fallback, (v) => { data.cloud.fallback = v; }),
      nav()],
    () => [
      h("h1", {}, "Ready"),
      h("p", { class: "lede" }, "Fungo will start with these choices. You can change all of them later."),
      h("div", { class: "inset" },
        kv("Language", data.language === "it" ? "Italiano" : "English"),
        kv("Quiet hours", `${data.proactive.quiet_hours.start} to ${data.proactive.quiet_hours.end}`),
        kv("Digest", data.proactive.digest_time),
        kv("Model", data.cloud.api_key ? `Local, cloud ${data.cloud.fallback ? "as fallback" : "on request"} (${data.cloud.provider || "custom"})` : "Local only"),
        ...Object.entries(data.connector_modes).map(([k, v]) => kv(PRETTY[k] || k, MODES.find(([m]) => m === v)?.[1] || v))),
      nav(busy ? "Setting up…" : "Finish setup")],
  ];
  const kv = (k, v) => h("div", { class: "kv" }, h("span", {}, k), h("span", {}, v));

  async function submit(e) {
    e.preventDefault();
    if (step === 0 && setup.needs_setup_token && !data.setup_token) { error = "Enter the setup token."; return draw(); }
    if (step === 1) {
      if (data.password.length < 8) { error = "The password needs at least 8 characters."; return draw(); }
      if (data.password !== data.password2) { error = "The two passwords are different."; return draw(); }
    }
    if (step < pages.length - 1) return go(step + 1);
    busy = true; error = ""; draw();
    document.body.classList.add("thinking");
    const cloud = data.cloud.api_key ? { ...data.cloud } : {};
    try {
      await api("/api/setup/complete", { method: "POST", body: {
        setup_token: data.setup_token, password: data.password, language: data.language,
        profile_text: data.profile_text, instructions_text: data.instructions_text,
        cloud, proactive: data.proactive, connector_modes: data.connector_modes } });
      const ntfy = await api("/api/ntfy-info").catch(() => null);
      busy = false; finish(ntfy);
    } catch (x) { busy = false; error = x.message; document.body.classList.remove("thinking"); draw(); }
  }

  function finish(ntfy) {
    box.replaceChildren(h("div", { class: "stage" }, orb("warm", 150),
      h("h1", {}, "All set"),
      h("p", { class: "lede" }, "Fungo is ready. Say hello whenever you like."),
      ntfy ? h("div", { class: "inset" }, h("p", { class: "hint" }, "For phone notifications install the ntfy app, add this server and subscribe to the topic. You can find these again in Settings."),
        kv("Server", ntfy.server), kv("Topic", ntfy.topic), kv("User", ntfy.user), kv("Password", ntfy.password)) : null,
      h("button", { class: "btn primary wide", onClick: () => { document.body.classList.remove("thinking"); onDone(); } }, "Open Fungo")));
  }

  function draw() {
    box.replaceChildren(
      h("div", { class: "stepper", role: "progressbar", "aria-valuenow": step + 1, "aria-valuemin": 1, "aria-valuemax": NAMES.length,
        "aria-label": `Step ${step + 1} of ${NAMES.length}: ${NAMES[step]}` },
        NAMES.map((n, i) => i === step ? h("span", { class: "on" }, n) : h("i", { class: i < step ? "past" : "" }))),
      h("form", { class: "stage", onSubmit: submit }, orb(ORBS[step], 96), ...pages[step](),
        error ? h("p", { class: "err", role: "alert" }, error) : null));
    box.querySelector("input[type=password], input[autocomplete=off]")?.focus({ preventScroll: true });
  }
  draw();
  return box;
}
