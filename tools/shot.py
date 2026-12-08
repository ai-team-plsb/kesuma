"""Screenshot a page in headless Microsoft Edge and report console errors and failed requests.

    .venv\\Scripts\\python tools\\shot.py URL OUT.png [--width 1440] [--height 900] [--full] [--wait 1500]
"""
import argparse

from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("url")
p.add_argument("out")
p.add_argument("--width", type=int, default=1440)
p.add_argument("--height", type=int, default=900)
p.add_argument("--full", action="store_true")
p.add_argument("--wait", type=int, default=1500, help="extra ms after load")
a = p.parse_args()

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": a.width, "height": a.height})
    errors, failed = [], []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("requestfailed", lambda r: failed.append(f"{r.failure} {r.url}"))
    page.on("response", lambda r: r.status >= 400 and failed.append(f"{r.status} {r.url}"))
    page.goto(a.url, wait_until="load", timeout=90000)
    page.wait_for_timeout(a.wait)
    page.screenshot(path=a.out, full_page=a.full)
    print("saved", a.out)
    for e in errors[:20]:
        print("console:", e[:300])
    for f in failed[:40]:
        print("failed:", f[:300])
    browser.close()
