#!/usr/bin/env python3
"""Drives the docs site's live demo in a real browser, served under a sub-path like GitHub Pages.

Run:  make docs-test   (builds site/ first). Screenshots go to eval/results/demo/."""

from __future__ import annotations

import functools
import http.server
import re
import sys
import tempfile
import threading
from pathlib import Path

from harness import ROOT, browser_path, check, failures
from playwright.sync_api import expect, sync_playwright

OUT = ROOT / "eval/results/demo"
# The sign in password the docs give (docs/try.md); fungo-demo.js must accept it.
DOCS_PASSWORD = re.search(r"sign in password is `([^`]+)`", (ROOT / "docs/try.md").read_text()).group(1)


def serve(site: Path) -> tuple[str, http.server.ThreadingHTTPServer]:
    """Serve site/ as /fungo/, the way https://<user>.github.io/fungo/ does."""
    root = Path(tempfile.mkdtemp())
    (root / "fungo").symlink_to(site.resolve())
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}/fungo/", srv


def main() -> int:
    site = ROOT / "site"
    if not (site / "demo/fungo-demo.js").exists():
        sys.exit("site/demo is missing: run make docs first")
    OUT.mkdir(parents=True, exist_ok=True)
    base, srv = serve(site)
    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=browser_path(), headless=True)
        # Reduced motion: Home cards float forever otherwise, and Playwright clicks only still elements.
        page = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                             reduced_motion="reduce").new_page()
        # Only errors of this site count: the theme also asks api.github.com about the repository.
        ours = lambda url: url.startswith(base)  # noqa: E731
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and ours(m.location.get("url", "")) else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 and ours(r.url) else None)

        print("Docs site")
        page.goto(base)
        expect(page.locator("article h1")).to_contain_text("Fungo")
        page.locator("article").get_by_role("link", name="Try the demo").first.click()
        expect(page.locator(".hello h1")).to_be_visible(timeout=10000)
        check("the docs link opens the demo under the sub-path", page.url.startswith(base + "demo/"))

        print("Home")
        expect(page.locator(".card.approval")).to_have_count(1)
        check("Home shows the pending approval and the cards", page.locator(".card").count() >= 6)
        expect(page.locator(".card.music")).to_be_visible()
        check("the Spotify player shows what is playing", "Slow Tide" in page.locator(".card.music").inner_text())
        page.locator(".card.music").get_by_role("button", name="Next").click()
        expect(page.locator(".card.music")).to_contain_text("Paper Lanterns")
        check("skipping a song works", True)
        page.screenshot(path=OUT / "01-home.png")

        print("A card, the chat and an approval")
        page.get_by_role("button", name="Reply that 11:00 works").click()
        approval = page.locator(".inline-approval")
        expect(approval.get_by_role("button", name="Approve")).to_be_visible(timeout=15000)
        check("the card's suggestion prepares an email to approve", "giulia.neri@example.com" in approval.inner_text())
        approval.get_by_role("button", name="Approve").click()
        expect(approval.locator(".state.s-executed")).to_be_visible()
        page.screenshot(path=OUT / "02-chat.png")
        page.get_by_role("button", name="Home").click()
        expect(page.locator(".hello h1")).to_be_visible()
        check("the answered card left Home", "Giulia Neri" not in page.locator(".flow").inner_text())

        print("Live update from a background job")
        page.goto(base + "demo/#/activity")
        page.get_by_role("button", name="Look for news").click()
        expect(page.get_by_text("Done").first).to_be_visible(timeout=10000)
        page.get_by_role("button", name="Home").click()
        expect(page.locator(".flow")).to_contain_text("Paolo Ferri", timeout=10000)
        check("a card found in the background appears on Home by itself", True)

        print("Chat answers")
        page.get_by_role("button", name="Chat").click()
        msg = page.get_by_role("textbox", name="Message", exact=True)
        msg.fill("What is on my calendar tomorrow?")
        page.get_by_role("button", name="Send").click()
        expect(page.locator(".msg.assistant").last).to_contain_text("dentist", timeout=15000)
        expect(page.locator(".msg.assistant").last.locator(".pill")).to_have_count(2)   # the calendar tool, then where it ran
        check("the calendar question is answered with its tool and where it ran", True)

        print("Memory, apps, settings")
        page.goto(base + "demo/#/dream")
        page.get_by_role("button", name="Dream now").click()
        expect(page.locator(".dream-text")).to_contain_text("builder needs on Monday", timeout=10000)
        check("Dream now updates the page without a reload", True)
        page.goto(base + "demo/#/apps")
        expect(page.locator(".accounts")).to_contain_text("alex@example.com")
        page.get_by_role("radiogroup", name="Files permission").get_by_role("radio", name="Ask first").click()
        expect(page.get_by_text("Saved").first).to_be_visible()
        check("apps and permissions work", True)
        page.goto(base + "demo/#/settings")
        expect(page.get_by_role("button", name="Save settings")).to_be_visible()
        check("settings open", True)

        print("Sign out and in")
        page.get_by_role("button", name="Menu").click()
        page.locator("dialog.sheet[open]").get_by_role("button", name="Sign out").click()
        password = page.get_by_label("Password")
        password.fill(DOCS_PASSWORD)
        page.get_by_role("button", name="Sign in").click()
        expect(page.locator(".hello h1")).to_be_visible(timeout=10000)
        check("the password given in the docs signs in", True)

        print("First run wizard")
        page.get_by_role("button", name="First run").click()
        expect(page.get_by_role("heading", name=re.compile("Welcome", re.I))).to_be_visible(timeout=10000)
        page.screenshot(path=OUT / "03-wizard.png")
        page.get_by_role("button", name="Start").click()
        page.get_by_label("Password", exact=True).fill("short")
        page.get_by_label("Repeat password").fill("short")
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_text("at least 8 characters").last).to_be_visible()
        page.get_by_label("Password", exact=True).fill("my-own-password")
        page.get_by_label("Repeat password").fill("my-own-password")
        finish = page.get_by_role("button", name="Finish setup")
        while not finish.is_visible():
            page.get_by_role("button", name="Continue").click()
        finish.click()
        page.get_by_role("button", name="Open Fungo").click(timeout=15000)
        expect(page.locator(".hello h1")).to_be_visible(timeout=15000)
        check("the wizard refuses a short password and finishes with a valid one", True)

        check("no JavaScript errors in the console", not errors, "; ".join(errors)[:300])
        b.close()
    srv.shutdown()
    print(f"\n{len(failures)} failed" if failures else "\nall demo checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
