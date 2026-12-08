"""Render onepager-v2.html to a 16:9 landscape PNG (3840 x 2160 px)."""
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=3)
    pg.goto("file:///" + os.path.join(HERE, "onepager-v2.html").replace("\\", "/"), wait_until="networkidle")
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(500)
    print("content size:", pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]"))
    out = os.path.join(HERE, "KESUMA-AI-one-pager-v2.png")
    pg.screenshot(path=out)
    print("saved", out)
    b.close()
