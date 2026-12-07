"""Connecting mail and calendar from the app: provider presets, validation, connection test.

Only open standards here (IMAP/SMTP, CalDAV, iCal) with an app password, so anyone can connect
without creating a developer project. Credentials go to the vault (vault.py, ADR 0010)."""

from __future__ import annotations

import re
from typing import Any

from .gk import Gatekeeper
from .vault import Vault

# Shown by the app as is: one source of truth for hosts, ports and instructions.
PRESETS: dict[str, dict[str, Any]] = {
    "gmail": {
        "label": "Gmail",
        "mail": {"imap_host": "imap.gmail.com", "imap_port": 993, "smtp_host": "smtp.gmail.com",
                 "smtp_port": 465, "smtp_security": "ssl"},
        "password_url": "https://myaccount.google.com/apppasswords",
        "password_help": "Turn on 2-Step Verification in your Google account, then create an app "
                         "password called Fungo and paste it here.",
        "calendar": "ics",
        "calendar_help": "Open Google Calendar on a computer: Settings, pick your calendar, copy the "
                         "\"Secret address in iCal format\". Fungo can read it but cannot add events.",
    },
    "icloud": {
        "label": "iCloud",
        "mail": {"imap_host": "imap.mail.me.com", "imap_port": 993, "smtp_host": "smtp.mail.me.com",
                 "smtp_port": 587, "smtp_security": "starttls"},
        "password_url": "https://account.apple.com",
        "password_help": "On account.apple.com open Sign-In and Security, App-Specific Passwords, "
                         "create one called Fungo and paste it here.",
        "calendar": "caldav",
        "caldav_url": "https://caldav.icloud.com",
    },
    "fastmail": {
        "label": "Fastmail",
        "mail": {"imap_host": "imap.fastmail.com", "imap_port": 993, "smtp_host": "smtp.fastmail.com",
                 "smtp_port": 465, "smtp_security": "ssl"},
        "password_url": "https://www.fastmail.help/hc/en-us/search?query=app%20password",
        "password_help": "In Fastmail open Settings, Privacy & Security, App passwords, create one "
                         "with access to mail and calendars, and paste it here.",
        "calendar": "caldav",
        "caldav_url": "https://caldav.fastmail.com/",
    },
    "other": {
        "label": "Other",
        "mail": {},
        "password_url": "",
        "password_help": "Use an app password if your provider offers one. The server names are in "
                         "your provider's help pages (look for IMAP and SMTP).",
        "calendar": "caldav",
    },
}

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
HOST = re.compile(r"^[A-Za-z0-9.-]{3,253}$")


class AccountError(ValueError):
    """Shown to the user as is."""


def _port(v: Any, default: int) -> int:
    try:
        p = int(v or default)
    except (TypeError, ValueError):
        raise AccountError("The port must be a number.") from None
    if not 1 <= p <= 65535:
        raise AccountError("The port must be between 1 and 65535.")
    return p


def _url(v: Any, what: str) -> str:
    u = str(v or "").strip()
    if u.startswith("webcal://"):
        u = "https://" + u[len("webcal://"):]
    if not re.match(r"^https://[^\s]+$", u):
        raise AccountError(f"The {what} must start with https://")
    return u


def build_mail(body: dict[str, Any]) -> dict[str, Any]:
    provider = body.get("provider", "other")
    if provider not in PRESETS:
        raise AccountError("Unknown provider.")
    address = str(body.get("address", "")).strip()
    if not EMAIL.match(address):
        raise AccountError("That does not look like an email address.")
    password = str(body.get("password", ""))
    if provider != "other":
        password = password.replace(" ", "")  # app passwords are shown in groups of four
    if not password:
        raise AccountError("The app password is missing.")
    acct = {"provider": provider, "address": address, "user": address, "password": password,
            **PRESETS[provider]["mail"]}
    if provider == "other":
        for k in ("imap_host", "smtp_host"):
            h = str(body.get(k, "")).strip()
            if not HOST.match(h):
                raise AccountError("Fill in the IMAP and SMTP servers (for example imap.example.com).")
            acct[k] = h
        acct["imap_port"] = _port(body.get("imap_port"), 993)
        acct["smtp_port"] = _port(body.get("smtp_port"), 465)
        acct["smtp_security"] = "starttls" if body.get("smtp_security") == "starttls" else "ssl"
        acct["user"] = str(body.get("user") or address).strip()
    return acct


def build_calendar(body: dict[str, Any]) -> dict[str, Any]:
    provider = body.get("provider", "other")
    if provider not in PRESETS:
        raise AccountError("Unknown provider.")
    kind = body.get("kind") or PRESETS[provider]["calendar"]
    if kind == "ics":
        return {"provider": provider, "kind": "ics", "ics_url": _url(body.get("ics_url"), "iCal address")}
    if kind != "caldav":
        raise AccountError("Unknown calendar type.")
    url = PRESETS[provider].get("caldav_url") or _url(body.get("url"), "CalDAV address")
    user = str(body.get("user", "")).strip()
    password = str(body.get("password", ""))
    if provider != "other":
        password = password.replace(" ", "")
    if not user or not password:
        raise AccountError("Fill in the user name and the app password.")
    return {"provider": provider, "kind": "caldav", "url": url, "user": user, "password": password,
            "calendar": str(body.get("calendar", "")).strip()[:100]}


def public(name: str, acct: dict[str, Any]) -> dict[str, Any]:
    """What the app may see: never the password or the secret iCal address."""
    if not acct:
        return {"connected": False}
    out: dict[str, Any] = {"connected": True, "provider": acct.get("provider", "other")}
    if name == "mail":
        out["address"] = acct.get("address") or acct.get("user", "")
    else:
        out["kind"] = acct.get("kind")
        out["user"] = acct.get("user", "")
        out["can_create_events"] = acct.get("kind") == "caldav"
    return out


def tool_error(res: dict[str, Any]) -> str:
    """The message of a failed gatekeeper call, without the MCP and gatekeeper prefixes."""
    text = str(res.get("result") or res.get("message") or "")
    return re.sub(r"^(connector error: )?(Error executing tool \w+: )?", "", text)


async def save_tested(vault: Vault, gk: Gatekeeper, name: str, acct: dict[str, Any]) -> str:
    """Save the account, run the connector's check_connection through the gatekeeper (read only
    endpoint) and put the previous account back if it fails. Returns the error, empty when ok."""
    previous = vault.raw(name)
    vault.put(name, acct)
    try:
        res = await gk.call("background", f"{name}__check_connection", {})
    except Exception as e:  # noqa: BLE001
        res = {"status": "error", "result": str(e)}
    if res.get("status") == "ok":
        return ""
    vault.restore(name, previous)
    return tool_error(res) or "no answer from the connector"


def _friendly(text: str) -> str:
    low = text.lower()
    if "authenticationfailed" in low or "invalid credentials" in low or "401" in low or "login failed" in low:
        return "The provider refused the login. Check the address and the app password."
    if "not connected" in low:
        return text
    if "name or service not known" in low or "nodename" in low or "getaddrinfo" in low:
        return "Fungo could not reach that server. Check the server name."
    if "timed out" in low or "timeout" in low:
        return "The server did not answer in time. Try again in a minute."
    return "The connection test failed: " + re.sub(r"\s+", " ", text)[:200]


async def connect(vault: Vault, gk: Gatekeeper, name: str, body: dict[str, Any]) -> dict[str, Any]:
    """Save, test and roll back on failure (save_tested)."""
    acct = build_mail(body) if name == "mail" else build_calendar(body)
    if err := await save_tested(vault, gk, name, acct):
        raise AccountError(_friendly(err))
    return public(name, acct)
