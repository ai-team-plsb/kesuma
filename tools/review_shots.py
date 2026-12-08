"""Capture every KESUMA AI page for a UI review: before and after its demo, desktop and mobile.

    .venv\\Scripts\\python tools\\review_shots.py [--base http://127.0.0.1:8000] [--out data\\shots\\review] [slug ...]
Writes <slug>_<state>_<width>.png (full page; desktop shots are also saved at half size as *_half.png).
"""
import argparse
import os

import pymupdf
from playwright.sync_api import sync_playwright

SLUGS = ["", "pembantu", "aduan", "semak-hak", "kerjaya", "tanya-data", "amaran-awal"]
p = argparse.ArgumentParser()
p.add_argument("slugs", nargs="*")
p.add_argument("--base", default="http://127.0.0.1:8000")
p.add_argument("--out", default=os.path.join("data", "shots", "review"))
p.add_argument("--wait", type=int, default=17000, help="ms to let a demo finish")
a = p.parse_args()
os.makedirs(a.out, exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    for slug in (a.slugs or SLUGS):
        name = slug or "hub"
        for width, height in ((1280, 800), (390, 844)):
            for state, query in (("start", ""), ("demo", "?demo=1")):
                if not slug and state == "demo":
                    continue
                page = browser.new_page(viewport={"width": width, "height": height})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: m.type == "error" and errors.append(m.text))
                page.goto(f"{a.base}/kesuma-ai/{slug}{query}".replace("/kesuma-ai/?", "/kesuma-ai?"), wait_until="load")
                page.wait_for_timeout(a.wait if state == "demo" else 1500)
                path = os.path.join(a.out, f"{name}_{state}_{width}.png")
                page.screenshot(path=path, full_page=True)
                if width > 600:
                    pix = pymupdf.Pixmap(path)
                    pix.shrink(1)
                    pix.save(path.replace(".png", "_half.png"))
                print(path, "errors:", errors[:3])
                page.close()
    browser.close()
