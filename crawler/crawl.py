"""Mirror www.mohr.gov.my into data/mirror (resumable).

Every response is stored byte-for-byte; URLs are rewritten only when served (app/mirror.py).

    python crawler/crawl.py pages            # BFS over HTML pages, collects asset/document URLs
    python crawler/crawl.py assets           # CSS/JS/images/fonts (+ url()/@import inside CSS)
    python crawler/crawl.py docs [--max-mb N] # PDF/Office/media files
    python crawler/crawl.py fetch URL...     # fetch specific URLs (used by tools/complete_assets.py)
    python crawler/crawl.py stats
"""
import hashlib
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, unquote, urljoin, urlsplit

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIRROR = os.path.join(ROOT, "data", "mirror")
FILES = os.path.join(MIRROR, "files")
MANIFEST = os.path.join(MIRROR, "manifest.json")
STATE = os.path.join(MIRROR, "state.json")
HOST = "www.mohr.gov.my"
HOSTS = {"www.mohr.gov.my", "mohr.gov.my", "www.mohr.gov.my:443", "mohr.gov.my:443"}
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
DOC_EXT = {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "pps", "ppsx", "zip", "rar", "7z",
           "mp4", "mp3", "avi", "mov", "wmv", "m4v", "webm", "wav", "csv", "odt", "ods", "rtf"}
PAGE_EXT = {"", "html", "htm", "php"}
SKIP = re.compile(r"/administrator/|option=com_(users|search|finder|mailto|ajax)|task=|"
                  r"print=1|tmpl=component|format=(feed|raw|json)|/cdn-cgi/|logout|"
                  r"/index\.php/[^?]*/index\.php/", re.I)
DELAY = float(os.environ.get("CRAWL_DELAY", "1.5"))  # seconds between requests; the site's firewall blocks bursts
MAX_PAGES = 8000

_lock = threading.Lock()
_last = [0.0]
session = requests.Session()
session.headers.update({"User-Agent": UA, "Accept-Language": "ms-MY,ms;q=0.9,en;q=0.8"})


def norm(url):
    """Canonical key for a same-host URL: https, www host, consistent percent-encoding, no fragment."""
    p = urlsplit(url)
    path = quote(unquote(p.path or "/"), safe="/:@!$&'()*+,;=-._~")
    q = quote(unquote(p.query), safe="=&;:@!$'()*+,/?-._~") if p.query else ""
    return f"https://{HOST}{path}" + (f"?{q}" if q else "")


def same_host(url):
    p = urlsplit(url)
    return p.scheme in ("http", "https", "") and p.netloc.lower() in HOSTS


def kind(url):
    path = urlsplit(url).path
    last = path.rsplit("/", 1)[-1]
    ext = last.rsplit(".", 1)[-1].lower() if "." in last else ""
    if ext in DOC_EXT:
        return "doc"
    if ext in PAGE_EXT or path.endswith("/"):
        return "page"
    return "asset"


def load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
    os.replace(tmp, path)


manifest = load(MANIFEST, {})
state = load(STATE, {"pages": [], "assets": [], "docs": [], "sizes": {}})


def wait_turn():
    with _lock:
        now = time.time()
        sleep = _last[0] + DELAY - now
        _last[0] = max(now, _last[0] + DELAY)
    if sleep > 0:
        time.sleep(sleep)


def store(key, resp, body):
    ext = os.path.splitext(urlsplit(key).path)[1][:8] or ".bin"
    if kind(key) == "page" and "html" in resp.headers.get("Content-Type", ""):
        ext = ".html"
    h = hashlib.sha1(key.encode()).hexdigest()
    rel = f"{h[:2]}/{h}{ext}"
    os.makedirs(os.path.join(FILES, h[:2]), exist_ok=True)
    with open(os.path.join(FILES, rel), "wb") as f:
        f.write(body)
    return rel


def fetch_wayback(key):
    """Latest Internet Archive capture of a URL, original bytes (used while the live site blocks us)."""
    try:
        r = requests.get(f"https://web.archive.org/web/2026id_/{key}", timeout=90,
                         headers={"User-Agent": UA}, allow_redirects=True)
    except requests.RequestException as ex:
        print("  wayback failed", key, ex.__class__.__name__, flush=True)
        return {"s": "error"}, None
    if r.status_code != 200:
        return {"s": "error", "wb": r.status_code}, None
    ct = r.headers.get("Content-Type", "")
    e = {"s": 200, "ct": ct, "n": len(r.content), "src": r.url}
    e["f"] = store(key, r, r.content)
    return e, r.content


def fetch(url, max_bytes=None):
    """Fetch one URL into the mirror. Returns (entry, body or None)."""
    key = norm(url)
    if key in manifest and manifest[key].get("s") != "error":
        e = manifest[key]
        body = None
        if e.get("f"):
            with open(os.path.join(FILES, e["f"]), "rb") as f:
                body = f.read()
        return e, body
    if os.environ.get("CRAWL_SOURCE") == "wayback":
        time.sleep(0.5)
        e, body = fetch_wayback(key)
        manifest[key] = e
        return e, body
    for attempt in range(8):
        wait_turn()
        try:
            r = session.get(key, allow_redirects=False, timeout=90, stream=True)
            if max_bytes and int(r.headers.get("Content-Length") or 0) > max_bytes:
                r.close()
                e = {"s": "skipped-size", "n": int(r.headers["Content-Length"])}
                manifest[key] = e
                return e, None
            body = r.content
            break
        except requests.RequestException as ex:
            # The site's firewall drops the TLS connection when it sees too many requests:
            # slow down for good and wait for the block to lift.
            with _lock:
                global DELAY
                DELAY = min(DELAY * 1.5, 8.0)
            pause = min(60 * 2 ** attempt, 900)
            print(f"  blocked/failed ({ex.__class__.__name__}) {key} - waiting {pause}s, delay now {DELAY:.1f}s",
                  flush=True)
            time.sleep(pause)
    else:
        e = {"s": "error"}
        manifest[key] = e
        return e, None
    e = {"s": r.status_code, "ct": r.headers.get("Content-Type", ""), "n": len(body)}
    if r.is_redirect or r.status_code in (301, 302, 303, 307, 308):
        e["loc"] = urljoin(key, r.headers.get("Location", "/"))
    else:
        e["f"] = store(key, r, body)
    if r.headers.get("Last-Modified"):
        e["lm"] = r.headers["Last-Modified"]
    manifest[key] = e
    return e, body


URL_IN_TEXT = re.compile(r"""(?:https?:)?//(?:www\.)?mohr\.gov\.my(?::443)?(/[^\s"'<>()\\`]*)""", re.I)
ATTR = re.compile(r"""\b(href|src|srcset|data-[\w-]+|poster|content|action|background)\s*=\s*["']([^"']+)["']""", re.I)
CSS_URL = re.compile(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)|@import\s+['"]([^'"]+)['"]""", re.I)
LOOKS_LIKE_FILE = re.compile(r"^(https?:)?//|^/|\.(png|jpe?g|gif|svg|webp|ico|pdf|css|js|mp4|woff2?|ttf|html?)(\?|$)", re.I)


def extract_html(base, html):
    out = set()
    for m in ATTR.finditer(html):
        name, value = m.group(1).lower(), m.group(2).replace("&amp;", "&").strip()
        parts = [p.strip().split(" ")[0] for p in value.split(",")] if name == "srcset" else [value]
        for v in parts:
            if not v or v.startswith(("#", "javascript:", "mailto:", "tel:", "data:", "{")):
                continue
            if name in ("href", "src", "srcset", "poster", "action", "background") or LOOKS_LIKE_FILE.search(v):
                out.add(urljoin(base, v))
    for m in URL_IN_TEXT.finditer(html):
        out.add("https://" + HOST + m.group(1).replace("&amp;", "&"))
    for m in CSS_URL.finditer(html):
        v = (m.group(1) or m.group(2) or "").strip()
        if v and not v.startswith("data:"):
            out.add(urljoin(base, v.replace("&amp;", "&")))
    return {u.split("#")[0] for u in out if same_host(u)}


def extract_css(base, css):
    out = set()
    for m in CSS_URL.finditer(css):
        v = (m.group(1) or m.group(2) or "").strip()
        if v and not v.startswith(("data:", "#")):
            u = urljoin(base, v).split("#")[0]
            if same_host(u):
                out.add(u)
    return out


def enqueue(urls):
    added = 0
    for u in urls:
        key = norm(u)
        if SKIP.search(key):
            continue
        bucket = {"page": "pages", "asset": "assets", "doc": "docs"}[kind(key)]
        if key not in seen[bucket]:
            seen[bucket].add(key)
            state[bucket].append(key)
            added += 1
    return added


seen = {b: set(state[b]) for b in ("pages", "assets", "docs")}


def checkpoint():
    with _lock:
        save(MANIFEST, manifest)
        save(STATE, state)


def crawl_pages():
    if not state["pages"]:
        enqueue([f"https://{HOST}/"])
    i = 0
    while i < len(state["pages"]) and i < MAX_PAGES:
        url = state["pages"][i]
        i += 1
        done = url in manifest
        e, body = fetch(url)
        if not done:
            print(f"[{i}/{len(state['pages'])}] {e.get('s')} {url}", flush=True)
        if e.get("loc") and same_host(e["loc"]):
            enqueue([e["loc"]])
        if body and "html" in e.get("ct", ""):
            enqueue(extract_html(url, body.decode("utf-8", "replace")))
        if i % 25 == 0:
            checkpoint()
    checkpoint()


def crawl_assets():
    i = 0
    while i < len(state["assets"]):
        batch = state["assets"][i:i + 32]
        i += len(batch)
        with ThreadPoolExecutor(4) as ex:
            results = list(ex.map(lambda u: (u, u in manifest, *fetch(u)), batch))
        for url, done, e, body in results:
            if not done:
                print(f"[{i}/{len(state['assets'])}] {e.get('s')} {url}", flush=True)
            if e.get("loc") and same_host(e["loc"]):
                enqueue([e["loc"]])
            if body and ("css" in e.get("ct", "") or url.split("?")[0].endswith(".css")):
                enqueue(extract_css(url, body.decode("utf-8", "replace")))
        checkpoint()


def crawl_docs(max_mb):
    i = 0
    while i < len(state["docs"]):
        batch = state["docs"][i:i + 16]
        i += len(batch)
        with ThreadPoolExecutor(3) as ex:
            results = list(ex.map(lambda u: (u, u in manifest, *fetch(u, max_mb * 1024 * 1024)), batch))
        for url, done, e, _ in results:
            if not done:
                print(f"[{i}/{len(state['docs'])}] {e.get('s')} {e.get('n', 0) // 1024}KB {url}", flush=True)
            if e.get("loc") and same_host(e["loc"]):
                enqueue([e["loc"]])
        checkpoint()


KEY_PAGES = [
    "/", "/index.php", "/index.php/ms/",
    "/index.php/pertanyaan/soalan-lazim",
    "/index.php/pertanyaan/maklumbalas-aduan",
    "/index.php/pertanyaan/peta-laman",
    "/index.php/info-korporat/jabatan-agensi",
    "/index.php/info-korporat/profile-korporat",
    "/index.php/sumber/statistik-pekerjaan-perburuhan",
    "/index.php/media-berita/kenyataan-media",
    "/aktapekerjagig2025/",
    "/tpg/",
]


def crawl_site():
    """Key pages only (the UI the prototype needs) plus every asset they load."""
    assets = set()
    for p in KEY_PAGES:
        e, body = fetch(f"https://{HOST}{p}")
        print(e.get("s"), e.get("src", "live"), p, flush=True)
        if e.get("loc") and same_host(e["loc"]):
            e, body = fetch(e["loc"])
        if body and "html" in e.get("ct", ""):
            assets |= {u for u in extract_html(f"https://{HOST}{p}", body.decode("utf-8", "replace"))
                       if kind(norm(u)) == "asset"}
    todo, done = sorted(assets), set()
    while todo:
        url = todo.pop()
        if url in done:
            continue
        done.add(url)
        e, body = fetch(url)
        print(e.get("s"), e.get("n", 0) // 1024, "KB", url, flush=True)
        if body and ("css" in e.get("ct", "") or url.split("?")[0].endswith(".css")):
            todo += [u for u in extract_css(url, body.decode("utf-8", "replace")) if u not in done]
        if len(done) % 20 == 0:
            checkpoint()
    checkpoint()


def stats():
    from collections import Counter
    c = Counter()
    size = Counter()
    for k, e in manifest.items():
        c[(kind(k), str(e.get("s")))] += 1
        size[kind(k)] += e.get("n", 0) if e.get("f") else 0
    for k, v in sorted(c.items()):
        print(k, v)
    print({k: f"{v / 1e6:.1f} MB" for k, v in size.items()})
    print({b: f"{sum(1 for u in state[b] if u in manifest)}/{len(state[b])}" for b in ("pages", "assets", "docs")})


if __name__ == "__main__":
    os.makedirs(FILES, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "pages"
    if cmd == "site":
        crawl_site()
    elif cmd == "pages":
        crawl_pages()
    elif cmd == "assets":
        crawl_assets()
    elif cmd == "docs":
        mb = int(sys.argv[sys.argv.index("--max-mb") + 1]) if "--max-mb" in sys.argv else 200
        crawl_docs(mb)
    elif cmd == "fetch":
        for u in sys.argv[2:]:
            e, body = fetch(u)
            print(e.get("s"), norm(u))
            if body and "html" in e.get("ct", ""):
                enqueue(extract_html(u, body.decode("utf-8", "replace")))
            elif body and "css" in e.get("ct", ""):
                enqueue(extract_css(u, body.decode("utf-8", "replace")))
        checkpoint()
    elif cmd == "stats":
        stats()
