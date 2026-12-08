"""Tests for feature 6 (early-warning). Usage: .venv\\Scripts\\python tools\\test_warning.py [http://127.0.0.1:8106]"""
import json
import os
import sys
import tempfile
from datetime import date, datetime

import requests
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8106").rstrip("/")
RUNTIME = os.path.join(ROOT, "data", "runtime", "complaints.jsonl")
MS = "Amaran: 23 aduan gaji tidak dibayar terhadap 4 majikan berkaitan di Johor dalam 14 hari. Petunjuk buruh paksa dikesan."
EN = "Alert: 23 unpaid-wage complaints against 4 related employers in Johor in 14 days. Possible forced-labour indicators detected."
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {extra}" if extra and not cond else ""))
    if not cond:
        fails.append(name)


def get(path):
    r = requests.get(BASE + path, timeout=20)
    r.raise_for_status()
    return r.json()


def johor(alerts):
    return next((a for a in alerts if a["type"] == "kluster-gaji" and a["state"] == "Johor"), None)


# 1. generator is reproducible
from app.data.warning import generate  # noqa: E402
a1 = json.dumps(generate.build(date(2026, 3, 1)), sort_keys=True)
a2 = json.dumps(generate.build(date(2026, 3, 1)), sort_keys=True)
check("generator reproducible (same end date => identical data)", a1 == a2)
check("generator differs for another end date", a1 != json.dumps(generate.build(date(2026, 3, 2)), sort_keys=True))
with tempfile.TemporaryDirectory() as d:
    generate.write(d, date(2026, 3, 1))
    names = sorted(os.listdir(d))
check("generator writes 5 json files + meta", names == ["accidents.json", "complaints.json", "employers.json", "meta.json", "sentiment.json"], str(names))

# 2. Johor alert from analytics
al = get("/api/warning/alerts")["alerts"]
j = johor(al)
check("Johor cluster alert found", j is not None)
c = j["counts"]
check("23 complaints / 4 related employers / 14 days", (c["complaints"], c["employers"], j["days"]) == (23, 4, 14), str((c, j["days"])))
check("alert sentences exact (BM + EN)", j["title_ms"] == MS and j["title_en"] == EN, j["title_ms"])
check("forced-labour indicators include documents, threats, debt", {"documents", "threats", "debt"} <= {i["id"] for i in j["indicators"]})
check("Johor alert ranks first, severity tinggi", al[0]["id"] == j["id"] and j["severity"] == "tinggi")
check("other planted patterns present (accident cluster, sector rise)", {"kemalangan", "sektor-gaji"} <= {a["type"] for a in al})
check("only one alert claims forced labour", sum(a["forced_labour"] for a in al) == 1)
d = get(f"/api/warning/alert/{j['id']}")
check("detail: 23 complaints, 4 employers, links by director/address/parent",
      len(d["complaints"]) == 23 and len(d["employers"]) == 4 and {"director", "address", "parent"} <= {k["type"] for k in d["links"]})
check("alert 404 for unknown id", requests.get(BASE + "/api/warning/alert/nope").status_code == 404)

# 3. overview + filters
o = get("/api/warning/overview?days=14")
check("overview: 16 states, hotspot in Johor", len(o["states"]) == 16 and any(h["state"] == "Johor" for h in o["hotspots"]))
check("Johor state level tinggi", next(s for s in o["states"] if s["name"] == "Johor")["level"] == "tinggi")
check("filter state=Selangor changes complaint total", get("/api/warning/overview?days=14&state=Selangor")["kpis"]["complaints"]["value"] < o["kpis"]["complaints"]["value"])
check("filter agency=jkkp keeps accidents", get("/api/warning/overview?agency=jkkp")["kpis"]["accidents"]["value"] > 0)

# 4. rankings sorted, with reasons
for ag in ("jtk", "jkkp"):
    r = get(f"/api/warning/ranking?agency={ag}")["ranking"]
    scores = [x["score"] for x in r]
    check(f"ranking {ag} sorted desc with reasons", len(r) >= 5 and scores == sorted(scores, reverse=True) and all(x["reasons"] for x in r))
    check(f"ranking {ag} reasons add up to score", all(abs(min(100, round(sum(q["points"] for q in x["reasons"]))) - x["score"]) <= 1 for x in r))
rj = get("/api/warning/ranking?agency=jtk")["ranking"]
check("JTK top 4 are the Johor group", {x["employer_id"] for x in rj[:4]} == set(j["employer_ids"]) and all(x["level"] == "tinggi" for x in rj[:4]))
check("JKKP top is the construction group", get("/api/warning/ranking?agency=jkkp")["ranking"][0]["employer"].startswith("Bina Kukuh"))
check("ranking rejects bad agency", requests.get(BASE + "/api/warning/ranking?agency=x").status_code == 400)

# 5. new complaint from Smart complaints appears (backup + restore)
os.makedirs(os.path.dirname(RUNTIME), exist_ok=True)
orig = open(RUNTIME, "rb").read() if os.path.exists(RUNTIME) else None
try:
    line = {"ref": "TEST-WARN-1", "created": datetime.now().astimezone().isoformat(timespec="seconds"), "lang": "ms",
            "text": "Gaji 3 bulan belum dibayar dan pasport ditahan.", "category": "Gaji tidak dibayar", "agency": "jtksm", "urgency": "tinggi",
            "state": "Johor", "sector": "Perkhidmatan", "employer": "SINAR MUTIARA PEMBINAAN SDN. BHD.", "facts": {}}
    with open(RUNTIME, "ab") as f:
        f.write((b"\n" if orig and not orig.endswith(b"\n") else b"") + json.dumps(line).encode() + b"\n")
    j2 = johor(get("/api/warning/alerts")["alerts"])
    check("new complaint merged: 24 complaints, 1 baru, still 4 employers", j2["counts"]["complaints"] == 24 and j2["counts"]["new"] == 1 and j2["counts"]["employers"] == 4, str(j2["counts"]))
    d2 = get(f"/api/warning/alert/{j2['id']}")
    check("detail marks it baru", any(c["new"] and c["id"] == "TEST-WARN-1" for c in d2["complaints"]))
    check("overview counts new complaint", get("/api/warning/overview")["kpis"]["new_complaints"] >= 1)
    with open(RUNTIME, "ab") as f:
        f.write(b"not json\n")
    check("bad line in runtime file is ignored", requests.get(BASE + "/api/warning/overview").status_code == 200)
finally:
    if orig is None:
        os.remove(RUNTIME)
    else:
        open(RUNTIME, "wb").write(orig)
check("runtime file restored", johor(get("/api/warning/alerts")["alerts"])["counts"]["complaints"] == 23)

# 6. browser: demo page, normal page, mobile
IGNORE = ("waves.gif",)
with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    pg = br.new_page(viewport={"width": 1280, "height": 800})
    errs = []
    pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errs.append(m.text))
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("response", lambda r: r.status >= 400 and not any(i in r.url for i in IGNORE) and errs.append(f"{r.status} {r.url}"))
    pg.goto(BASE + "/kesuma-ai/amaran-awal?demo=1")
    pg.wait_for_selector(".kai-demo-bar", timeout=15000)
    check("demo: progress bar shown, single hero demo button", pg.locator(".kai-demo-btn").count() == 1 and pg.locator("#wr-replay").count() == 0)
    pg.screenshot(path=os.path.join(ROOT, "data", "shots", "warning_demo_start.png"))
    pg.wait_for_selector("body[data-demo=done]", timeout=30000)
    check("demo: BM alert exact", pg.inner_text("#wr-banner-ms") == MS, pg.inner_text("#wr-banner-ms"))
    check("demo: EN line exact", pg.inner_text("#wr-banner-en") == EN)
    check("demo: Johor lit up", "lv-tinggi" in pg.get_attribute("path[data-state=Johor]", "class"))
    check("demo: hotspot markers drawn", pg.locator("#wr-hotspots .hs").count() >= 3)
    check("demo: Johor workplaces highlighted in ranking", pg.locator("#wr-table tr.hl").count() == 4)
    check("demo: ranking shows top 5 with Lihat semua", pg.locator("#wr-table tbody tr").count() == 5 and pg.is_visible("#wr-rank-all"))
    check("demo: bar says done", "selesai" in pg.inner_text(".kai-demo-bar").lower())
    check("KPI strip: 6 equal stats in one row", pg.locator("#wr-kpis .kai-stat").count() == 6 and pg.evaluate("new Set([...document.querySelectorAll('#wr-kpis .kai-stat')].map(e => e.offsetTop)).size") == 1)
    check("map is large (>= 400 px tall, >= 55% of content width)", pg.evaluate("(() => { const r = document.querySelector('#wr-map svg').getBoundingClientRect(); return r.height >= 400 && r.width >= 0.55 * document.querySelector('#wr').getBoundingClientRect().width; })()"))
    check("hotspot labels drawn for alerting states", pg.locator("#wr-hotspots text.lbl").count() >= 3)
    check("trend charts in one row", pg.evaluate("new Set([...document.querySelectorAll('.wr-chart')].map(e => e.offsetTop)).size") == 1)
    pg.screenshot(path=os.path.join(ROOT, "data", "shots", "warning_demo_end.png"))
    pg.evaluate("window.scrollTo(0, document.querySelector('#wr-map').getBoundingClientRect().top + scrollY - 200)")
    pg.locator("path[data-state=Johor]").dispatch_event("mousemove", {"clientX": 600, "clientY": 500})
    check("tooltip on hover", "Johor" in pg.inner_text("#wr-tip") and pg.is_visible("#wr-tip"))
    pg.click("#wr-banner-open")
    pg.wait_for_selector("#wr-d-body .wr-cl", timeout=5000)
    check("drawer lists complaints and related employers", pg.locator("#wr-d-body .wr-cl").count() >= 23 and pg.locator("#wr-d-body .wr-emp").count() == 4)
    pg.screenshot(path=os.path.join(ROOT, "data", "shots", "warning_drawer.png"))
    pg.keyboard.press("Escape")
    pg.click("#wr-rank-all")
    check("Lihat semua expands the ranking", pg.locator("#wr-table tbody tr").count() > 5)
    pg.locator("#wr-table details summary").first.click()
    check("Lihat sebab opens full points", pg.locator("#wr-table details[open] li").count() >= 3)
    pg.locator("button:has-text('Jana arahan pemeriksaan')").first.click()
    check("inspection draft generated", "Sinar Mutiara" in pg.inner_text("#wr-draft-text"))
    pg.locator("path[data-state=Selangor]").dispatch_event("click")
    pg.wait_for_function("document.querySelector('#f-state').value==='Selangor'")
    check("map click sets state filter", True)
    pg.select_option("#f-days", "30")
    pg.wait_for_timeout(800)
    pg.goto(BASE + "/kesuma-ai/amaran-awal")
    pg.wait_for_selector("#wr-table tbody tr.hl, #wr-table tbody tr", timeout=15000)
    check("normal page shows banner without demo", pg.inner_text("#wr-banner-ms") == MS)
    pg.screenshot(path=os.path.join(ROOT, "data", "shots", "warning_desktop.png"), full_page=True)
    m = br.new_page(viewport={"width": 390, "height": 800})
    m.on("pageerror", lambda e: errs.append(str(e)))
    m.goto(BASE + "/kesuma-ai/amaran-awal?demo=1")
    m.wait_for_selector(".kai-demo-bar", timeout=15000)
    m.screenshot(path=os.path.join(ROOT, "data", "shots", "warning_mobile_demo_start.png"))
    m.goto(BASE + "/kesuma-ai/amaran-awal")
    m.wait_for_selector("#wr-table tbody tr", timeout=15000)
    m.wait_for_timeout(1500)
    check("mobile: no horizontal overflow", m.evaluate("document.documentElement.scrollWidth <= 392"), str(m.evaluate("document.documentElement.scrollWidth")))
    m.screenshot(path=os.path.join(ROOT, "data", "shots", "warning_mobile.png"), full_page=True)
    small = m.evaluate("[...document.querySelectorAll('.wr button, .wr select, .wr summary, .wr .kai-chip')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 43).map(e => e.tagName + ':' + e.textContent.trim().slice(0, 20))")
    check("mobile: tap targets >= 44 px", not small, str(small[:6]))
    check("mobile: KPI 2 columns", m.evaluate("new Set([...document.querySelectorAll('#wr-kpis .kai-stat')].map(e => e.offsetLeft)).size") == 2)
    m.goto(BASE + "/kesuma-ai/amaran-awal?demo=1")
    m.wait_for_selector("body[data-demo=done]", timeout=30000)
    check("mobile demo: no overflow, banner exact", m.evaluate("document.documentElement.scrollWidth <= 392") and m.inner_text("#wr-banner-ms") == MS)
    m.screenshot(path=os.path.join(ROOT, "data", "shots", "warning_mobile_demo_end.png"))
    br.close()
check("no console errors / failed requests", not errs, "; ".join(errs[:5]))

print("\nFAILED: " + ", ".join(fails) if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)
