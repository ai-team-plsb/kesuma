"""Time each ?demo=1 from page load until its demo bar says done.

    .venv\\Scripts\\python tools\\demo_timing.py [--base http://127.0.0.1:8000] [slug ...]
"""
import argparse
import time

from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("slugs", nargs="*", default=["pembantu", "aduan", "semak-hak", "kerjaya", "tanya-data", "amaran-awal"])
p.add_argument("--base", default="http://127.0.0.1:8000")
p.add_argument("--motion", action="store_true", help="time with motion on (?motion=1); automation is calm otherwise")
a = p.parse_args()
extra = "&motion=1" if a.motion else ""

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    for slug in a.slugs:
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        t0 = time.time()
        page.goto(f"{a.base}/kesuma-ai/{slug}?demo=1{extra}", wait_until="load")
        try:
            page.wait_for_selector(".kai-demo-bar.done", timeout=60000)
            print(f"{slug:12s} demo done after {time.time() - t0:5.1f} s")
        except Exception:
            print(f"{slug:12s} demo NOT done after 60 s")
        page.close()
    browser.close()
