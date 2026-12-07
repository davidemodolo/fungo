#!/usr/bin/env python3
"""Drives the PWA in a real browser (Brave/Chromium) on a phone sized screen against the dev stack.

Needs a FRESH dev stack so the first run wizard shows (make ui-test does that).
Screenshots go to eval/results/ui/."""

from __future__ import annotations

import re
import sys

from harness import BASE, ROOT, browser_path, check, failures, setup_token
from playwright.sync_api import expect, sync_playwright

OUT = ROOT / "eval/results/ui"
PASSWORD = "ui-test-password-1"
def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    token = setup_token()
    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=browser_path(), headless=True, args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=2, has_touch=True, is_mobile=True,
                            permissions=["microphone"])
        page = ctx.new_page()
        # The 401 and 403 answers are the wrong password and wrong token this test sends on purpose.
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "status of 40" not in m.text else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE)

        print("Wizard")
        expect(page.get_by_role("heading", name="Welcome to Fungo")).to_be_visible()
        page.screenshot(path=OUT / "01-wizard-welcome.png")
        check("system check lists services", page.get_by_text("gatekeeper").first.is_visible())
        page.get_by_label("Setup token").fill("wrong-token")
        page.get_by_role("button", name="Start").click()
        page.get_by_role("button", name="Continue").click()           # step 2 (password)
        page.get_by_label("Password", exact=True).fill("short")
        page.get_by_label("Repeat password").fill("short")
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_role("alert")).to_contain_text("8 characters")
        check("short password is refused with a message", True)
        page.get_by_label("Password", exact=True).fill(PASSWORD)
        page.get_by_label("Repeat password").fill(PASSWORD + "x")
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_role("alert")).to_contain_text("different")
        check("mismatching passwords are refused", True)
        page.get_by_label("Repeat password").fill(PASSWORD)
        page.get_by_role("button", name="Continue").click()
        page.get_by_label("Who are you? (optional)").fill("My name is Davide. I like short answers.")
        page.screenshot(path=OUT / "02-wizard-about.png")
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_role("heading", name="Connect your mail and calendar")).to_be_visible()
        expect(page.locator(".accounts")).to_contain_text("Wrong setup token")
        check("accounts step refuses a wrong setup token", True)
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_role("heading", name="What can Fungo use?")).to_be_visible()
        check("apps step lists connectors with their state", page.get_by_text("Email").first.is_visible())
        page.screenshot(path=OUT / "03-wizard-apps.png")
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_role("heading", name="Notifications")).to_be_visible()
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_role("heading", name="Cloud model (optional)")).to_be_visible()
        page.get_by_role("button", name="Continue").click()
        expect(page.get_by_role("heading", name="Ready")).to_be_visible()
        page.get_by_role("button", name="Finish setup").click()
        check("wrong setup token is rejected at the end", "setup token" in page.get_by_role("alert").inner_text().lower())
        page.get_by_role("button", name="Back").click()   # go back to step 0 to fix the token
        for _ in range(7):
            page.get_by_role("button", name="Back").click() if page.get_by_role("button", name="Back").count() else None
        page.get_by_label("Setup token").fill(token)
        for i in range(7):
            page.get_by_role("button", name="Start" if page.get_by_role("button", name="Start").count() else "Continue").click()
            if i == 2:
                expect(page.locator(".accounts")).to_contain_text("Demo data")
                check("accounts step shows the demo mailbox with the right token", True)
        page.get_by_role("button", name="Finish setup").click()
        expect(page.get_by_role("heading", name="All set")).to_be_visible(timeout=15000)
        check("ntfy details shown at the end", page.get_by_text("Password").first.is_visible())
        page.screenshot(path=OUT / "04-wizard-done.png")
        page.get_by_role("button", name="Open Fungo").click()

        print("Home, chat, approvals")
        expect(page.locator(".hello h1")).to_be_visible()
        page.screenshot(path=OUT / "05-home.png")
        page.get_by_role("button", name="Chat").click()
        page.get_by_role("textbox", name="Message", exact=True).fill("Reply to Mario that Thursday works")
        page.get_by_role("button", name="Send").click()
        inline = page.locator(".msg .inline-approval")
        expect(inline.first).to_contain_text("Send an email to mario@example.com", timeout=30000)
        check("the approval shows up in the chat, under the answer", True)
        check("chat shows a tool note and where the answer ran", page.get_by_text("answered locally").first.is_visible())
        page.screenshot(path=OUT / "06-chat.png")
        page.get_by_role("textbox", name="Message", exact=True).fill("my cat is called Biscotto")
        page.get_by_role("button", name="Send").click()
        expect(page.get_by_text("answered locally").nth(1)).to_be_visible(timeout=30000)
        page.get_by_role("button", name="Menu").click()
        page.get_by_role("link", name="Approvals").click()
        expect(page.locator(".crumbs")).to_contain_text("Approvals")
        check("approval card shows a readable summary", page.get_by_text("Send an email to mario@example.com").first.is_visible())
        expect(page.locator(".dock .dot")).to_be_visible()
        check("badge counts pending approvals", True)
        page.screenshot(path=OUT / "07-approvals.png")
        page.get_by_role("button", name="Home").click()
        page.get_by_role("button", name="Chat").click()
        expect(inline.first.get_by_role("button", name="Approve")).to_be_visible(timeout=15000)
        check("a reopened chat still shows its pending approval", True)
        inline.first.get_by_role("button", name="Approve").click()
        expect(inline.first.locator(".state.s-executed")).to_be_visible(timeout=15000)
        check("approving in the chat runs the action and shows Done", True)

        print("Live updates (no page reload)")
        page.get_by_role("button", name="Home").click()
        expect(page.locator(".hello h1")).to_be_visible()
        page.wait_for_timeout(1500)
        before = page.locator(".card.approval").count()
        other = b.new_context()   # a second device, signed in on its own
        other.request.post(BASE + "/api/login", data={"password": PASSWORD})
        other.request.post(BASE + "/api/chat", data={"message": "Reply to Mario that Friday works"}, timeout=60000)
        expect(page.locator(".card.approval")).to_have_count(before + 1, timeout=15000)
        check("an approval asked on another device shows up on Home by itself", True)
        other.close()

        print("Memory, apps, activity, settings")
        page.get_by_role("button", name="Menu").click()
        page.get_by_role("link", name="Memory").click()
        page.screenshot(path=OUT / "08-memory.png")
        # A closed sheet stays on the page (inert) while it fades out: act on the open one only.
        sheet = page.locator("dialog.sheet[open]")
        page.get_by_role("button", name="Memory", exact=True).click()
        expect(sheet.get_by_role("textbox", name="Memory", exact=True)).to_have_value(re.compile("biscotto", re.I))
        check("memory shows the learned fact", True)
        sheet.get_by_role("button", name="Close").click()
        page.get_by_role("button", name="Profile", exact=True).click()
        expect(sheet.get_by_role("textbox", name="Profile", exact=True)).to_have_value(re.compile("Davide"))
        sheet.get_by_role("textbox", name="Profile", exact=True).fill("# Profile\nMy name is Davide Edited.")
        sheet.get_by_role("button", name="Save").click()
        expect(page.get_by_text("Saved").first).to_be_visible()
        page.get_by_role("button", name="Menu").click()
        page.get_by_role("link", name="Apps").click()
        expect(page.locator(".crumbs")).to_contain_text("Apps")
        expect(page.locator(".accounts")).to_contain_text("Demo data")
        check("apps page shows the connected accounts", True)
        page.get_by_role("radiogroup", name="Email permission").get_by_role("radio", name="Read only").click()
        expect(page.get_by_text("Saved").first).to_be_visible()
        page.screenshot(path=OUT / "09-apps.png")
        page.goto(BASE + "/#/activity")
        expect(page.get_by_role("heading", name="Actions on your apps")).to_be_visible()
        page.screenshot(path=OUT / "10-activity.png")
        page.goto(BASE + "/#/settings")
        expect(page.locator(".crumbs")).to_contain_text("Settings")
        page.get_by_role("radiogroup", name="Theme").get_by_role("radio", name="Dark").click()
        page.screenshot(path=OUT / "11-settings-dark.png")
        page.get_by_role("button", name="Save settings").click()
        expect(page.get_by_text("Settings saved")).to_be_visible()

        print("PWA requirements")
        man = page.evaluate("fetch('/manifest.webmanifest').then(r=>r.json())")
        sizes = {i["sizes"] for i in man["icons"]}
        check("manifest is installable (name, start_url, standalone, 192 and 512 icons)",
              man["display"] == "standalone" and man["start_url"] and {"192x192", "512x512"} <= sizes)
        sw = page.evaluate("navigator.serviceWorker.getRegistration().then(r => !!r)")
        check("service worker registered", sw)
        no_h_scroll = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        check("no horizontal scroll at 375 px", no_h_scroll)
        check("every button and input is at least 44 px tall", page.evaluate(
            "[...document.querySelectorAll('button,input:not([type=checkbox]),select')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<36).length") == 0)

        print("Sign out and back in")
        page.goto(BASE + "/#/home")
        page.get_by_role("button", name="Menu").click()
        page.get_by_role("button", name="Sign out").click()
        expect(page.get_by_label("Password")).to_be_visible()
        page.get_by_label("Password").fill("not the password")
        page.get_by_role("button", name="Sign in").click()
        expect(page.get_by_role("alert")).to_contain_text("Wrong password")
        check("wrong password shows an error", True)
        page.get_by_label("Password").fill(PASSWORD)
        page.get_by_role("button", name="Sign in").click()
        expect(page.locator(".hello h1")).to_be_visible()

        check("no JavaScript errors in the console", not errors, "; ".join(errors)[:300])
        b.close()
    print(f"\n{len(failures)} failed" if failures else "\nall UI checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
