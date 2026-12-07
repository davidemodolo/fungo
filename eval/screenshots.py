#!/usr/bin/env python3
"""Takes the README screenshots from a FRESH dev stack (fake model, fake mail and calendar).

make screenshots resets the dev stack first. Output: docs/screenshots/*.png"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/screenshots"
BASE = "http://127.0.0.1:8088"
PASSWORD = "screenshots-password-1"
PHONE = {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True}
DESKTOP = {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 1}


def browser_path() -> str:
    for name in ("brave-browser-beta", "brave-browser", "google-chrome", "chromium", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)  # type: ignore[return-value]
    sys.exit("no Chromium based browser found")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    token = subprocess.run(["docker", "compose", "--env-file", ".env", "--env-file", "dev.env", "exec", "-T", "core",
                            "printenv", "SETUP_TOKEN"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=browser_path(), headless=True)
        ctx = b.new_context(**PHONE)
        page = ctx.new_page()

        def shot(name: str, wait: int = 900) -> None:
            page.mouse.move(0, 0)
            page.wait_for_timeout(wait)
            page.screenshot(path=OUT / f"{name}.png")
            print("  ", name)

        page.goto(BASE)
        page.get_by_label("Setup token").wait_for()
        shot("wizard-welcome", 1500)
        page.get_by_label("Setup token").fill(token)
        page.get_by_role("button", name="Start").click()
        page.get_by_label("Password", exact=True).fill(PASSWORD)
        page.get_by_label("Repeat password").fill(PASSWORD)
        page.get_by_role("button", name="Continue").click()
        page.get_by_label("Who are you? (optional)").fill("My name is Davide. I live in Trento and I like short answers.")
        page.get_by_role("button", name="Continue").click()
        page.get_by_role("button", name="Continue").click()      # accounts: the demo mailbox is already there
        shot("wizard-apps")
        for _ in range(3):
            page.get_by_role("button", name="Continue").click()
        page.get_by_role("button", name="Finish setup").click()
        page.get_by_role("button", name="Open Fungo").click()

        # Let Fungo read the fixture mailbox and calendar, then ask for something that needs approval.
        # The engine reads events in batches, so run it until the whole fixture is processed.
        for job in ("collect", "process", "process", "process", "process"):
            page.evaluate(f"fetch('/api/jobs/{job}/run', {{method: 'POST'}}).then((r) => r.text())")
            page.wait_for_timeout(3000)
        page.get_by_role("button", name="Chat").click()
        msg = page.get_by_role("textbox", name="Message", exact=True)
        msg.fill("My cat is called Biscotto")
        page.get_by_role("button", name="Send").click()
        page.get_by_text("Answered locally").first.wait_for(timeout=30000)
        msg.fill("Reply to Mario that Thursday works")
        page.get_by_role("button", name="Send").click()
        page.get_by_text("waiting for your approval").first.wait_for(timeout=30000)
        shot("chat")
        page.evaluate("fetch('/api/memory/dream', {method: 'POST'})")
        page.wait_for_timeout(4000)

        page.get_by_role("button", name="Home").click()
        shot("home", 1500)
        page.get_by_role("button", name="Menu").click()
        shot("menu")
        page.get_by_role("link", name="Memory").click()
        shot("memory", 1500)
        page.goto(BASE + "/#/apps")
        shot("apps")

        dark = b.new_context(**PHONE, color_scheme="dark", storage_state=ctx.storage_state())
        page = dark.new_page()
        page.goto(BASE + "/#/home")
        shot("home-dark", 1800)

        desk = b.new_context(**DESKTOP, storage_state=ctx.storage_state())
        page = desk.new_page()
        page.goto(BASE + "/#/home")
        shot("desktop-home", 1800)
        page.goto(BASE + "/#/chat")
        shot("desktop-chat", 1500)
        b.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
