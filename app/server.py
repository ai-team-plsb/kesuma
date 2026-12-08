"""KESUMA AI prototype: local copy of www.mohr.gov.my + six AI solutions.

    .venv\\Scripts\\python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
"""
import importlib
import logging
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import mirror, shell

HERE = os.path.dirname(os.path.abspath(__file__))
log = logging.getLogger("kesuma")

# slug -> (page title, fragment file in app/pages, API module in app/features)
PAGES = {
    "": ("KESUMA AI", "hub", None),
    "pembantu": ("KESUMA AI - Pembantu Suara Pelbagai Bahasa", "assistant", "assistant"),
    "aduan": ("Aduan Pintar", "complaints", "complaints"),
    "semak-hak": ("Semak Hak Saya", "rights", "rights"),
    "kerjaya": ("Career Copilot", "career", "career"),
    "tanya-data": ("Tanya Data", "data", "data"),
    "amaran-awal": ("Amaran Awal (Dalaman)", "warning", "warning"),
}

app = FastAPI(title="KESUMA AI prototype", docs_url="/api/docs", redoc_url=None)
app.mount("/ai", StaticFiles(directory=os.path.join(HERE, "static")), name="ai")


@app.middleware("http")
async def no_index(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Robots-Tag"] = "noindex, nofollow"  # a copy of a government site must never be indexed
    return response


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nDisallow: /\n"

for _, _, module in PAGES.values():
    if not module:
        continue
    try:
        app.include_router(importlib.import_module(f"app.features.{module}").router)
    except ModuleNotFoundError as ex:
        if ex.name != f"app.features.{module}":
            raise
        log.warning("feature %s not built yet", module)


@app.get("/api/health")
def health():
    m = mirror.manifest()
    return {"ok": True, "mirror_urls": len(m), "features": [p[2] for p in PAGES.values() if p[2]]}


@app.get("/kesuma-ai", response_class=HTMLResponse)
@app.get("/kesuma-ai/", response_class=HTMLResponse)
@app.get("/kesuma-ai/{slug}", response_class=HTMLResponse)
def ai_page(request: Request, slug: str = ""):
    if slug not in PAGES:
        raise HTTPException(404)
    title, fragment, _ = PAGES[slug]
    path = os.path.join(HERE, "pages", f"{fragment}.html")
    if not os.path.exists(path):
        raise HTTPException(404, "page not built yet")
    with open(path, encoding="utf-8") as f:
        return shell.render(request, title, f.read())


@app.exception_handler(HTTPException)
def http_error(request: Request, ex: HTTPException):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": ex.detail}, status_code=ex.status_code)
    return HTMLResponse(f"<h1>{ex.status_code}</h1><p>{ex.detail}</p>", status_code=ex.status_code)


@app.api_route("/{path:path}", methods=["GET", "HEAD"])
def site(request: Request, path: str):
    return mirror.serve(request)
