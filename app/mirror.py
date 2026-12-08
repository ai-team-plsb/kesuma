"""Serve the local copy of www.mohr.gov.my exactly as crawled.

Only two things change on the way out:
- absolute links to www.mohr.gov.my point to this server instead;
- HTML pages get the KESUMA AI loader (/ai/kit/inject.js), which adds the menu entry and the assistant button.
Pages and documents that are not in the copy open on the live site, so no link is dead.
Missing images/CSS/JS return 404 instead, so a page load never sends a burst of requests to the live site
(its firewall blocks the IP for ~20 minutes when it sees one).
"""
import json
import os
import re
import sys

from fastapi import Request
from fastapi.responses import RedirectResponse, Response

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from crawler.crawl import FILES, MANIFEST, kind, norm  # noqa: E402

LIVE = "https://www.mohr.gov.my"
ORIGIN = re.compile(rb"(?:https?:)?//(?:www\.)?mohr\.gov\.my(?::443)?(?![\w.-])", re.I)
ORIGIN_ESCAPED = re.compile(rb"https?:\\/\\/(?:www\.)?mohr\.gov\.my(?::443)?(?![\w.-])", re.I)
TEXT_TYPES = ("text/html", "text/css", "javascript", "json", "xml")
INJECT = (b'<link rel="stylesheet" href="/ai/kit/inject.css">'
          b'<script src="/ai/kit/inject.js" defer></script>')

_manifest = {}
_mtime = [0.0]


def manifest():
    """Reload the manifest when the crawler has written a newer one."""
    try:
        m = os.path.getmtime(MANIFEST)
    except OSError:
        return _manifest
    if m != _mtime[0]:
        with open(MANIFEST, encoding="utf-8") as f:
            _manifest.clear()
            _manifest.update(json.load(f))
        _mtime[0] = m
    return _manifest


def lookup(path, query=""):
    """Manifest entry for a request path, following Joomla's trailing-slash variants."""
    m = manifest()
    key = norm(LIVE + path + (f"?{query}" if query else ""))
    if key in m and m[key].get("s") not in ("error", "skipped-size"):
        return key, m[key]
    alt = key[:-1] if key.endswith("/") and not query else (key + "/" if not query else None)
    if alt and alt in m and m[alt].get("s") not in ("error", "skipped-size"):
        return alt, m[alt]
    return key, None


def read(entry):
    with open(os.path.join(FILES, entry["f"]), "rb") as f:
        return f.read()


def localize(body, origin):
    """Point absolute www.mohr.gov.my links at this server."""
    body = ORIGIN.sub(origin.encode(), body)
    return ORIGIN_ESCAPED.sub(origin.replace("/", "\\/").encode(), body)


def page_html(path, request_origin):
    """Mirrored HTML of a page as text, or None (used by the AI page shell)."""
    _, e = lookup(path)
    if not e or not e.get("f"):
        return None
    return localize(read(e), request_origin).decode("utf-8", "replace")


def serve(request: Request):
    path = request.url.path
    query = request.url.query
    key, e = lookup(path, query)
    if e is None:
        if kind(key) == "asset":  # never let a page's missing images/CSS hit the live site in a burst
            return Response(status_code=404)
        return RedirectResponse(LIVE + path + (f"?{query}" if query else ""), status_code=302)
    origin = f"{request.url.scheme}://{request.url.netloc}"
    if e.get("loc"):
        loc = e["loc"]
        if re.match(r"https?://(www\.)?mohr\.gov\.my(:443)?(/|$)", loc, re.I):
            loc = origin + re.sub(r"^https?://[^/]+", "", loc)
        return RedirectResponse(loc, status_code=e["s"] if isinstance(e["s"], int) else 302)
    body = read(e)
    ctype = e.get("ct") or "application/octet-stream"
    if any(t in ctype for t in TEXT_TYPES):
        body = localize(body, origin)
    if "text/html" in ctype:
        i = body.rfind(b"</body>")
        body = body[:i] + INJECT + body[i:] if i >= 0 else body + INJECT
    headers = {"Cache-Control": "no-cache"}
    if e.get("lm"):
        headers["Last-Modified"] = e["lm"]
    status = e["s"] if isinstance(e["s"], int) else 200
    return Response(body, status_code=status, media_type=ctype, headers=headers)
