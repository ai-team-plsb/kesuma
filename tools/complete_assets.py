"""Load local pages in headless Edge, find the files the browser asked for that the copy lacks, fetch them (slowly).

    .venv\\Scripts\\python tools\\complete_assets.py [--base http://127.0.0.1:8000] [--rounds 3] PATH...
Default PATHs: the key pages in crawler/crawl.py. The server must be running.
"""
import argparse
import os
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from crawler import crawl  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("paths", nargs="*")
p.add_argument("--base", default="http://127.0.0.1:8000")
p.add_argument("--rounds", type=int, default=3)
a = p.parse_args()
paths = a.paths or crawl.KEY_PAGES
base_host = urlsplit(a.base).netloc

for rnd in range(1, a.rounds + 1):
    missing = set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        for width in (1440, 390):
            page = browser.new_page(viewport={"width": width, "height": 900})

            def on_response(r):
                u = urlsplit(r.url)
                if u.netloc == base_host and r.status == 404 and not u.path.startswith(("/ai/", "/api/")):
                    missing.add(f"https://{crawl.HOST}{u.path}" + (f"?{u.query}" if u.query else ""))

            page.on("response", on_response)
            for path in paths:
                try:
                    page.goto(a.base + path, wait_until="load", timeout=90000)
                    page.mouse.wheel(0, 20000)  # trigger lazy images
                    page.wait_for_timeout(2500)
                except Exception as ex:  # keep going: report and continue
                    print("load failed", path, ex.__class__.__name__)
            page.close()
        browser.close()
    todo = [u for u in sorted(missing) if crawl.norm(u) not in crawl.manifest
            or crawl.manifest[crawl.norm(u)].get("s") == "error"]
    print(f"round {rnd}: {len(missing)} missing, {len(todo)} to fetch")
    if not todo:
        break
    for u in todo:
        e, body = crawl.fetch(u)
        print(" ", e.get("s"), u)
        if body and "css" in e.get("ct", ""):
            for dep in crawl.extract_css(u, body.decode("utf-8", "replace")):
                if crawl.norm(dep) not in crawl.manifest:
                    print("   ", crawl.fetch(dep)[0].get("s"), dep)
    crawl.checkpoint()
