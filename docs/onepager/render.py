"""Render onepager.html to a print-quality landscape PNG (A4 at 3x = 3369 x 2382 px)."""
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": 1123, "height": 794}, device_scale_factor=3)
    pg.goto("file:///" + os.path.join(HERE, "onepager.html").replace("\\", "/"), wait_until="networkidle")
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(500)
    over = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
    print("content size:", over, "(page is 1123 x 794)")
    out = os.path.join(HERE, "KESUMA-AI-one-pager.png")
    pg.screenshot(path=out)
    print("saved", out)
    b.close()
