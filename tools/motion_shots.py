"""Capture a page mid-motion: forces motion on (?motion=1), slows CSS/Web Animations, and screenshots at set times.

    .venv\\Scripts\\python tools\\motion_shots.py URL OUTPREFIX [--times 200,500,900,1500] [--rate 0.25]
        [--width 1280] [--height 800] [--click SELECTOR] [--reduced]
--click clicks an element first (times are measured from the click). --reduced emulates prefers-reduced-motion
and does NOT force motion on, to check that every page lands at once. Prints page errors.
"""
import argparse

from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("url")
p.add_argument("out")
p.add_argument("--times", default="200,500,900,1500")
p.add_argument("--rate", type=float, default=0.25, help="animation playback rate (0.25 = 4x slower)")
p.add_argument("--width", type=int, default=1280)
p.add_argument("--height", type=int, default=800)
p.add_argument("--click")
p.add_argument("--reduced", action="store_true")
a = p.parse_args()

url = a.url
if not a.reduced:
    url += ("&" if "?" in url else "?") + "motion=1"
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": a.width, "height": a.height},
                        reduced_motion="reduce" if a.reduced else "no-preference")
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
    cdp = ctx.new_cdp_session(pg)
    cdp.send("Animation.enable")
    cdp.send("Animation.setPlaybackRate", {"playbackRate": a.rate})
    pg.goto(url, wait_until="commit")
    if a.click:
        pg.wait_for_selector(a.click)
        pg.click(a.click)
    last = 0
    for i, t in enumerate(int(x) for x in a.times.split(",")):
        pg.wait_for_timeout(max(0, t - last))
        last = t
        path = f"{a.out}_{i + 1}_{t}ms.png"
        pg.screenshot(path=path)
        print("saved", path)
    print("errors:", errors)
    b.close()
