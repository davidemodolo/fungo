// Connecting mail and calendar with an app password (IMAP/SMTP, CalDAV or an iCal address).
// Used by the first run wizard (with the setup token) and by Menu, Apps. Hosts, ports and the
// provider instructions come from the server (/api/accounts presets).
import { api } from "./api.js";
import { h, field, segmented, sheet, tile, toast, toggle } from "./ui.js";

const PROVIDERS = ["gmail", "icloud", "fastmail", "other"];

export function accountsPanel({ token = "", signedIn = true } = {}) {
  const box = h("div", { class: "panel accounts", "aria-label": "Accounts" });
  const headers = token ? { "x-setup-token": token } : {};
  const call = (path, opts = {}) => api(path, { ...opts, headers });

  async function draw() {
    let st;
    try { st = await call("/api/accounts"); } catch (e) { box.replaceChildren(h("p", { class: "err" }, e.message)); return; }
    const row = (name, label, info, open) => {
      const a = st[name];
      const detail = st.demo ? "Demo data of the test stack"
        : a.connected ? (name === "mail" ? a.address : `${a.user || "iCal address"}${a.can_create_events ? "" : " · read only"}`)
        : a.broken ? "Connect it again: the saved login cannot be read" : info;
      return h("div", { class: "app-row" },
        h("div", { class: "app-id" }, tile(name),
          h("div", { class: "grow" }, h("b", {}, label),
            h("small", {}, h("span", { class: `status ${st.demo || a.connected ? "on" : "off"}` }), detail))),
        st.demo ? null : h("div", { class: "row-actions" },
          signedIn && a.connected ? h("button", { class: "link", type: "button", onClick: async () => {
            await api(`/api/accounts/${name}`, { method: "DELETE" }); toast(`${label} disconnected`); draw(); } }, "Disconnect") : null,
          h("button", { class: `btn ${a.connected ? "soft" : "primary"} small`, type: "button",
            "aria-label": `${a.connected ? "Change" : "Connect"} ${label.toLowerCase()}`, onClick: () => open(st) },
            a.connected ? "Change" : "Connect")));
    };
    box.replaceChildren(...[
      row("mail", "Email", "Not connected", mailSheet),
      row("calendar", "Calendar", "Not connected", (s) => calendarSheet(s)),
      st.vault_ready || st.demo ? null : h("p", { class: "err" }, "SECRETS_KEY is missing in .env: run make init, then make up.")].filter(Boolean));
  }

  // One provider picker, then only the fields that provider needs.
  function mailSheet(st) {
    const v = { provider: "gmail", address: "", password: "", imap_host: "", imap_port: 993, smtp_host: "", smtp_port: 465,
      smtp_security: "ssl", user: "", same_calendar: true };
    sheet("Connect email", (body, close) => {
      const form = h("form", { class: "stack" });
      const inp = (k, props = {}) => h("input", { value: v[k] ?? "", ...props, onInput: (e) => { v[k] = e.target.value; } });
      const paint = (err = "", busy = false) => {
        const p = st.presets[v.provider];
        const caldav = p.calendar === "caldav" && v.provider !== "other";
        form.replaceChildren(...[
          segmented("Email provider", PROVIDERS.map((k) => [k, st.presets[k].label]), v.provider, (x) => { v.provider = x; paint(); }),
          field("Email address", inp("address", { type: "email", autocomplete: "email", required: true })),
          field("App password", inp("password", { type: "password", autocomplete: "off", required: true }), p.password_help),
          p.password_url ? h("a", { class: "ext", href: p.password_url, target: "_blank", rel: "noopener noreferrer" }, "Create an app password") : null,
          ...(v.provider === "other" ? [
            h("div", { class: "pair" }, field("IMAP server", inp("imap_host", { placeholder: "imap.example.com" })), field("Port", inp("imap_port", { type: "number" }))),
            h("div", { class: "pair" }, field("SMTP server", inp("smtp_host", { placeholder: "smtp.example.com" })), field("Port", inp("smtp_port", { type: "number" }))),
            field("Sending security", segmented("Sending security", [["ssl", "SSL"], ["starttls", "STARTTLS"]], v.smtp_security, (x) => { v.smtp_security = x; })),
            field("User name (if not the address)", inp("user", { autocomplete: "off" }))] : []),
          caldav ? toggle("Connect the calendar of this account too", v.same_calendar, (x) => { v.same_calendar = x; }) : null,
          err ? h("p", { class: "err", role: "alert" }, err) : null,
          h("button", { class: "btn primary wide", type: "submit", disabled: busy }, busy ? "Checking the connection…" : "Connect")].filter(Boolean));
      };
      form.addEventListener("submit", async (e) => {
        e.preventDefault(); paint("", true);
        try {
          await call("/api/accounts/mail", { method: "PUT", body: v });
          const p = st.presets[v.provider];
          let note = "Email connected";
          if (v.same_calendar && p.calendar === "caldav" && v.provider !== "other") {
            try { await call("/api/accounts/calendar", { method: "PUT", body: { provider: v.provider, user: v.address, password: v.password } }); note = "Email and calendar connected"; }
            catch (x) { note = `Email connected. Calendar: ${x.message}`; }
          }
          toast(note); close(); draw();
        } catch (x) { paint(x.message); }
      });
      paint(); body.append(form);
    });
  }

  function calendarSheet(st) {
    const v = { provider: "gmail", ics_url: "", url: "", user: "", password: "", kind: "" };
    sheet("Connect calendar", (body, close) => {
      const form = h("form", { class: "stack" });
      const inp = (k, props = {}) => h("input", { value: v[k] ?? "", ...props, onInput: (e) => { v[k] = e.target.value; } });
      const paint = (err = "", busy = false) => {
        const p = st.presets[v.provider];
        const kind = v.kind || p.calendar;
        form.replaceChildren(...[
          segmented("Calendar provider", PROVIDERS.map((k) => [k, st.presets[k].label]), v.provider, (x) => { v.provider = x; v.kind = ""; paint(); }),
          v.provider === "other" ? field("Type", segmented("Calendar type", [["caldav", "CalDAV (read and write)"], ["ics", "iCal address (read only)"]], kind, (x) => { v.kind = x; paint(); })) : null,
          ...(kind === "ics" ? [
            p.calendar_help ? h("p", { class: "hint" }, p.calendar_help) : null,
            field("Secret address in iCal format", inp("ics_url", { type: "url", autocomplete: "off", placeholder: "https://…/basic.ics" }))] : [
            v.provider === "other" ? field("CalDAV address", inp("url", { type: "url", placeholder: "https://cloud.example.com/remote.php/dav" })) : null,
            field("User name", inp("user", { autocomplete: "username" }), "Usually your email address."),
            field("App password", inp("password", { type: "password", autocomplete: "off" }), p.password_help),
            p.password_url ? h("a", { class: "ext", href: p.password_url, target: "_blank", rel: "noopener noreferrer" }, "Create an app password") : null]),
          err ? h("p", { class: "err", role: "alert" }, err) : null,
          h("button", { class: "btn primary wide", type: "submit", disabled: busy }, busy ? "Checking the connection…" : "Connect")].filter(Boolean));
      };
      form.addEventListener("submit", async (e) => {
        e.preventDefault(); paint("", true);
        try { await call("/api/accounts/calendar", { method: "PUT", body: { ...v, kind: v.kind || st.presets[v.provider].calendar } }); toast("Calendar connected"); close(); draw(); }
        catch (x) { paint(x.message); }
      });
      paint(); body.append(form);
    });
  }

  draw();
  return box;
}
