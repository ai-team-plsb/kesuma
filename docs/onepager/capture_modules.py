"""Capture a clean screenshot of each solution's working area (end of its demo) for the one-pager.

    .venv\\Scripts\\python docs\\onepager\\capture_modules.py [--base http://127.0.0.1:8001]
"""
import argparse
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "shots")
# slug -> text that marks the top of the part worth showing
START = {
    "pembantu": "Bual dengan KESUMA AI",
    "aduan": "Aduan anda diterima",
    "semak-hak": "Anda dilindungi",
    "kerjaya": "Keputusan anda",
    "tanya-data": "Saya faham",
    "amaran-awal": "Peta amaran mengikut negeri",
}
p = argparse.ArgumentParser()
p.add_argument("--base", default="http://127.0.0.1:8001")
a = p.parse_args()
os.makedirs(OUT, exist_ok=True)

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    for slug, marker in START.items():
        pg = b.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=2)
        pg.goto(f"{a.base}/kesuma-ai/{slug}?demo=1&motion=0", wait_until="load")
        pg.wait_for_selector(".kai-demo-bar.done", timeout=60000)
        pg.wait_for_timeout(1200)
        # hide the site's floating widgets and the demo strip: they are not part of the product
        pg.add_style_tag(content=".kai-fab,.kai-panel,#accessibility-links,.mod_jmg_sidebar_wrapper,.sp-scroll-up,.kai-demo-bar{display:none!important}")
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(400)
        el = pg.get_by_text(marker, exact=False).first
        box = el.bounding_box()
        top = pg.evaluate("(y) => y + window.scrollY", box["y"]) - 24
        pg.screenshot(path=os.path.join(OUT, f"{slug}.png"), full_page=True,
                      clip={"x": 40, "y": top, "width": 1200, "height": 750})
        print("saved", slug, "from y", int(top))
        pg.close()
    b.close()
