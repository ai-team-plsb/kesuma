"""Check the static site like GitHub Pages would serve it: every demo finishes, no page errors, no missing files.

    .venv\\Scripts\\python tools\\check_static.py http://127.0.0.1:8020/kesuma
"""
import sys
import time

from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")
bad = 0
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    for slug in ["", "pembantu", "aduan", "semak-hak", "kerjaya", "tanya-data", "amaran-awal"]:
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.on("response", lambda r: r.status >= 400 and base in r.url and errs.append(f"{r.status} {r.url[len(base):][:90]}"))
        t0 = time.time()
        pg.goto(f"{base}/kesuma-ai/{slug + '/' if slug else ''}?demo=1", wait_until="load")
        status = "hub"
        if slug:
            try:
                pg.wait_for_selector(".kai-demo-bar.done", timeout=45000)
                status = f"demo done {time.time() - t0:.1f}s"
            except Exception:
                status = "DEMO NOT DONE"
                bad += 1
        errs = [e for e in errs if "favicon" not in e]
        bad += bool(errs)
        print(f"{slug or 'hub':12s} {status:18s} errors={errs[:4]}")
        pg.close()
    pg = b.new_page()
    errs = []
    pg.on("response", lambda r: r.status >= 400 and base in r.url and errs.append(f"{r.status} {r.url[len(base):][:90]}"))
    pg.goto(base + "/", wait_until="load")
    pg.wait_for_timeout(2000)
    pg.click(".kai-fab")
    pg.wait_for_timeout(3000)
    frame = pg.frame_locator(".kai-panel iframe")
    ok = frame.locator(".as-sug, .kai-chip").count() > 0
    print("home:", pg.title(), "| menu:", pg.locator(".kai-menu").count(), "| panel chat ready:", ok, "| errors:", errs[:4])
    bad += (not ok) + bool(errs)
    b.close()
print("ALL OK" if not bad else f"{bad} problem(s)")
