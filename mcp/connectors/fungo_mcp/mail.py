"""Generic IMAP/SMTP mail connector (Gmail, iCloud, Fastmail... with an app password).

Credentials come from the account connected in the app (encrypted file, see common.py) or, for
older setups, from the environment. They are never logged."""

from __future__ import annotations

import email
import imaplib
import os
import smtplib
from email.header import decode_header, make_header
from email.message import EmailMessage

from .common import NotConnected, credentials, make_server

mcp = make_server("mail")


def _acct() -> dict:
    c = credentials("mail")
    if not c and os.environ.get("IMAP_HOST"):
        c = {"imap_host": os.environ["IMAP_HOST"], "imap_port": int(os.environ.get("IMAP_PORT", "993")),
             "smtp_host": os.environ.get("SMTP_HOST", ""), "smtp_port": int(os.environ.get("SMTP_PORT", "465")),
             "smtp_security": "ssl", "user": os.environ.get("MAIL_USER", ""),
             "password": os.environ.get("MAIL_PASSWORD", "")}
    if not c:
        raise NotConnected("Mail is not connected yet. Connect it in Menu, Apps.")
    return c


def _imap() -> imaplib.IMAP4_SSL:
    a = _acct()
    c = imaplib.IMAP4_SSL(a["imap_host"], int(a.get("imap_port", 993)), timeout=30)
    c.login(a["user"], a["password"])
    return c


def _h(v: str | None) -> str:
    return str(make_header(decode_header(v or "")))


def _body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        return ""
    return (msg.get_payload(decode=True) or b"").decode(msg.get_content_charset() or "utf-8", "replace")


@mcp.tool()
def search_messages(query: str = "", unread_only: bool = False, limit: int = 20) -> list[dict]:
    """Search the inbox. Empty query lists the latest messages."""
    c = _imap()
    try:
        c.select("INBOX", readonly=True)
        crit = ["UNSEEN"] if unread_only else ["ALL"]
        if query:
            crit += ["TEXT", f'"{query}"']
        _, data = c.search(None, *crit)
        ids = data[0].split()[-limit:][::-1]
        out = []
        for i in ids:
            _, d = c.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            m = email.message_from_bytes(d[0][1])
            out.append({"id": i.decode(), "from": _h(m["From"]), "subject": _h(m["Subject"]),
                        "date": m["Date"]})
        return out
    finally:
        c.logout()


@mcp.tool()
def get_message(id: str) -> dict:
    """Read one message in full."""
    c = _imap()
    try:
        c.select("INBOX", readonly=True)
        _, d = c.fetch(id, "(BODY.PEEK[])")
        m = email.message_from_bytes(d[0][1])
        return {"id": id, "from": _h(m["From"]), "to": _h(m["To"]), "subject": _h(m["Subject"]),
                "date": m["Date"], "body": _body(m)[:20000]}
    finally:
        c.logout()


@mcp.tool()
def send_message(to: str, subject: str, body: str) -> dict:
    """Send an email."""
    a = _acct()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = a.get("address") or a["user"], to, subject
    msg.set_content(body)
    port = int(a.get("smtp_port", 465))
    if a.get("smtp_security", "ssl") == "starttls":
        with smtplib.SMTP(a["smtp_host"], port, timeout=30) as s:
            s.starttls()
            s.login(a["user"], a["password"])
            s.send_message(msg)
    else:
        with smtplib.SMTP_SSL(a["smtp_host"], port, timeout=30) as s:
            s.login(a["user"], a["password"])
            s.send_message(msg)
    return {"sent": True}


@mcp.tool()
def check_connection() -> dict:
    """Log in to the mailbox and count the messages, without reading any."""
    c = _imap()
    try:
        _, data = c.select("INBOX", readonly=True)
        return {"ok": True, "messages": int(data[0] or 0)}
    finally:
        c.logout()


@mcp.tool()
def move_message(id: str, folder: str) -> dict:
    """Move a message to another folder."""
    c = _imap()
    try:
        c.select("INBOX")
        c.copy(id, folder)
        c.store(id, "+FLAGS", "\\Deleted")
        c.expunge()
        return {"moved": True}
    finally:
        c.logout()


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
