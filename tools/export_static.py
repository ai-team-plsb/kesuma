"""Build a static copy of the prototype for GitHub Pages (no Python server needed there).

    .venv\\Scripts\\python tools\\export_static.py [--base /kesuma/] [--out site]

1. Starts the app on a spare port.
2. Plays every page's demo and clicks its sample chips in headless Edge, recording each /api/ call and its answer
   into site/ai/recordings/<module>.json. On Pages, app/static/kit/static-api.js answers from these recordings.
3. Writes every mirrored page and file, every KESUMA AI page and the /ai/ static files, with root links moved
   under --base (a project site lives at https://<owner>.github.io/<repo>/).
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit

import requests
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app.server import PAGES  # noqa: E402
from crawler.crawl import kind, manifest  # noqa: E402

PORT = 8010
ORIGIN = f"http://127.0.0.1:{PORT}"
CHIPS = ".kai-main [class*=chip]:not(.kai-switcher *), .kai-main [class*=sug], .kai-main [class*=sample], .kai-main [data-q], .kai-main [data-text]"
TEXT_TYPES = ("text/html", "text/css", "javascript", "json", "svg")


def norm_body(raw, ctype):
    """Same key as normBody() in static-api.js."""
    if not raw:
        return ""
    if "multipart/form-data" in (ctype or ""):
        boundary = ctype.split("boundary=")[-1]
        out = {}
        for part in raw.split("--" + boundary):
            m = re.search(r'name="([^"]+)"(?:; filename="([^"]*)")?\r?\n(?:.*\r?\n)*?\r?\n(.*)', part, re.S)
            if m:
                out[m.group(1)] = f"file:{m.group(2)}" if m.group(2) is not None else m.group(3).rstrip("\r\n")
        return json.dumps({k: out[k] for k in sorted(out)}, ensure_ascii=False, separators=(",", ":"))
    try:
        o = json.loads(raw)
    except ValueError:
        return raw
    if not isinstance(o, dict):
        return raw
    return json.dumps({k: o[k] for k in sorted(o) if o[k] not in (None, "")}, ensure_ascii=False, separators=(",", ":"))


def record(slugs):
    recs = {}

    def on_done(req):
        u = urlsplit(req.url)
        if u.netloc != f"127.0.0.1:{PORT}" or not u.path.startswith("/api/"):
            return
        try:
            resp = req.response()
            body = resp.body()
        except Exception:  # aborted while the page moved on
            return
        path = u.path + (f"?{u.query}" if u.query else "")
        ct = resp.headers.get("content-type", "application/json")
        nb = norm_body(req.post_data or "", req.headers.get("content-type", ""))
        rec = {"key": f"{req.method} {path} {nb}", "method": req.method, "path": path, "reqBody": nb,
               "status": resp.status, "ct": ct}
        if any(t in ct for t in ("json", "text")):
            rec["body"] = body.decode("utf-8", "replace")
        else:
            rec["b64"] = base64.b64encode(body).decode()
        mod = u.path.split("/")[2]
        recs.setdefault(mod, {}).setdefault(rec["key"], rec)

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
        ctx.on("requestfinished", on_done)
        for slug in slugs:
            pg = ctx.new_page()
            for q in ("", "?embed=1"):
                pg.goto(f"{ORIGIN}/kesuma-ai/{slug}{q}", wait_until="networkidle")
            pg.goto(f"{ORIGIN}/kesuma-ai/{slug}?demo=1&motion=0", wait_until="load")
            try:
                pg.wait_for_selector(".kai-demo-bar.done", timeout=60000)
                pg.wait_for_timeout(4500)  # first status polls, late fetches
            except Exception:
                print("  demo did not finish:", slug)
            # every sample chip, each on a fresh page
            pg.goto(f"{ORIGIN}/kesuma-ai/{slug}", wait_until="networkidle")
            n = pg.locator(CHIPS).count()
            for i in range(n):
                pg.goto(f"{ORIGIN}/kesuma-ai/{slug}", wait_until="networkidle")
                chip = pg.locator(CHIPS).nth(i)
                try:
                    if chip.is_visible():
                        chip.click(timeout=3000)
                        pg.wait_for_load_state("networkidle", timeout=15000)
                        pg.wait_for_timeout(900)
                        # chips that only fill a box: press the page's main button too
                        btn = pg.locator(".kai-main button.kai-btn:not(.ghost):not(.kai-demo-btn)").first
                        if btn.count() and btn.is_enabled():
                            btn.click(timeout=3000)
                            pg.wait_for_load_state("networkidle", timeout=15000)
                            pg.wait_for_timeout(900)
                except Exception:
                    pass
            pg.close()
            print(f"recorded {slug}: {sum(len(v) for v in recs.values())} calls so far")
        b.close()

    def direct(path, payload):
        r = requests.post(ORIGIN + path, json=payload, timeout=60)
        nb = norm_body(json.dumps(payload, ensure_ascii=False), "application/json")
        rec = {"key": f"POST {path} {nb}", "method": "POST", "path": path, "reqBody": nb,
               "status": r.status_code, "ct": r.headers.get("content-type", "")}
        if "json" in rec["ct"]:
            rec["body"] = r.text
        else:
            rec["b64"] = base64.b64encode(r.content).decode()
        recs.setdefault(path.split("/")[2], {}).setdefault(rec["key"], rec)

    # every assistant sample, in auto mode and with its language chosen
    samples = requests.get(ORIGIN + "/api/assistant/samples", timeout=30).json().get("samples", {})
    for lang, texts in samples.items():
        for t in texts:
            direct("/api/assistant/ask", {"text": t})
            direct("/api/assistant/ask", {"text": t, "lang": lang})
    # the PDF for every rights answer set the browser sent
    for rec in list(recs.get("rights", {}).values()):
        if rec["path"] == "/api/rights/check":
            direct("/api/rights/pdf", json.loads(rec["reqBody"]))
    return recs


def out_path(out, url_path, is_html):
    p = unquote(url_path).lstrip("/")
    if is_html:
        p = (p.rstrip("/") + "/index.html") if p else "index.html"
    return os.path.join(out, *p.split("/"))


def rewrite(text, base, prefixes):
    text = text.replace(ORIGIN + "/", base).replace(ORIGIN, base.rstrip("/"))
    pat = r"""(["'`(=]\s*)/((?:%s)(?=[/"'`?#)\s]|$))""" % "|".join(re.escape(p) for p in prefixes)
    text = re.sub(pat, lambda m: m.group(1) + base + m.group(2), text)
    text = re.sub(r"""(href=["'])/(["'#])""", lambda m: m.group(1) + base + m.group(2), text)
    # the floating assistant panel loads its own embedded page
    return text.replace(base + "kesuma-ai/pembantu?embed=1", base + "kesuma-ai/pembantu/embed/?embed=1")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/kesuma/")
    ap.add_argument("--out", default=os.path.join(ROOT, "site"))
    a = ap.parse_args()
    base, out = a.base, a.out

    rt = os.path.join(ROOT, "data", "runtime", "complaints.jsonl")
    if os.path.exists(rt):
        os.remove(rt)
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1", "--port", str(PORT)],
                              cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                requests.get(ORIGIN + "/api/health", timeout=2)
                break
            except requests.RequestException:
                time.sleep(1)
        slugs = [s for s in PAGES if s]
        recs = record(slugs)

        if os.path.exists(out):
            shutil.rmtree(out)
        os.makedirs(out)
        # every top-level folder a root link can point at
        prefixes = {"ai", "api", "kesuma-ai"}
        prefixes |= {urlsplit(k).path.lstrip("/").split("/")[0] for k in manifest if urlsplit(k).path.strip("/")}
        prefixes = sorted((p for p in prefixes if p), key=len, reverse=True)

        files = 0
        for k, e in manifest.items():
            if not e.get("f") or e.get("s") != 200:
                continue
            u = urlsplit(k)
            if u.query and kind(k) == "page":
                continue  # Pages cannot tell ?query pages apart
            is_html = "text/html" in (e.get("ct") or "")
            r = requests.get(ORIGIN + u.path + (f"?{u.query}" if u.query else ""), timeout=60)
            if r.status_code != 200:
                continue
            body = r.content
            if any(t in (e.get("ct") or "") for t in TEXT_TYPES):
                body = rewrite(body.decode("utf-8", "replace"), base, prefixes).encode("utf-8")
            dest = out_path(out, u.path, is_html)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if not os.path.exists(dest):
                with open(dest, "wb") as f:
                    f.write(body)
                files += 1

        shim = (f"<script>window.KAI_STATIC_BASE={json.dumps(base)}</script>"
                f"<script src='{base}ai/kit/static-api.js'></script>")
        pages = [("/kesuma-ai", "kesuma-ai/index.html", "")] + \
                [(f"/kesuma-ai/{s}", f"kesuma-ai/{s}/index.html", "") for s in slugs] + \
                [("/kesuma-ai/pembantu?embed=1", "kesuma-ai/pembantu/embed/index.html", "")]
        for src, dest, _ in pages:
            html = requests.get(ORIGIN + src, timeout=60).text
            html = rewrite(html, base, prefixes).replace("<head>", "<head>" + shim, 1)
            p = os.path.join(out, *dest.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(html)

        static = os.path.join(ROOT, "app", "static")
        for d, _, names in os.walk(static):
            for n in names:
                srcf = os.path.join(d, n)
                dest = os.path.join(out, "ai", os.path.relpath(srcf, static))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                if n.endswith((".js", ".css", ".html")) and "vendor" not in d and n != "static-api.js":
                    with open(srcf, encoding="utf-8") as f:
                        txt = rewrite(f.read(), base, prefixes)
                    with open(dest, "w", encoding="utf-8") as f:
                        f.write(txt)
                else:
                    shutil.copyfile(srcf, dest)

        rec_dir = os.path.join(out, "ai", "recordings")
        os.makedirs(rec_dir, exist_ok=True)
        for mod, items in recs.items():
            with open(os.path.join(rec_dir, f"{mod}.json"), "w", encoding="utf-8") as f:
                json.dump(list(items.values()), f, ensure_ascii=False)

        # unknown pages: AI paths go to the hub, site paths to the live ministry site
        with open(os.path.join(out, "404.html"), "w", encoding="utf-8") as f:
            f.write(f"""<!doctype html><meta charset="utf-8"><title>KESUMA AI</title><script>
var b={json.dumps(base)},p=location.pathname.indexOf(b)===0?location.pathname.slice(b.length):location.pathname.slice(1);
location.replace(/^kesuma-ai/.test(p)?b+"kesuma-ai/":"https://www.mohr.gov.my/"+p+location.search);</script>""")
        open(os.path.join(out, ".nojekyll"), "w").close()
        with open(os.path.join(out, "robots.txt"), "w") as f:
            f.write("User-agent: *\nDisallow: /\n")
        print(f"site written to {out}: {files} mirrored files, {len(pages)} AI pages, "
              f"{sum(len(v) for v in recs.values())} recorded API calls in {sorted(recs)}")
    finally:
        server.terminate()
        if os.path.exists(rt):
            os.remove(rt)


if __name__ == "__main__":
    main()
