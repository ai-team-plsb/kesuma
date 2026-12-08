"""Tests for Semak Hak Saya. Usage: python tools/test_rights.py http://127.0.0.1:8103"""
import datetime as dt
import sys

import pymupdf
import requests
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8103").rstrip("/")
fails = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))
    if not cond:
        fails.append(name)


def api(answers):
    r = requests.post(f"{BASE}/api/rights/check", json={"answers": answers}, timeout=10)
    return r


def sections(res):
    return {s["id"]: s for s in res["sections"]}


# 1. rider
r = api({"work_type": "gig", "platform": "delivery", "nationality": "citizen", "state": "Selangor"})
j = r.json()
s = sections(j)
check("rider: 200 and gig headline", r.status_code == 200 and "Pekerja Gig" in j["profile"]["headline"])
check("rider: gig status ok, PERKESO and filing sections", s["gig_status"]["status"] == "ok" and "gig_social" in s and "gig_file" in s)
check("rider: contacts include tpg and perkeso", {c["id"] for c in j["contacts"]} >= {"tpg", "perkeso"})
check("rider: every section has basis with url", all(x["basis"] and all(b["url"].startswith("http") for b in x["basis"]) for x in j["sections"]))

# 2. factory worker RM1,500
r = api({"work_type": "employee", "nationality": "citizen", "state": "Selangor", "monthly_pay": 1500, "years": 3, "hours_week": 48, "age": 30})
j = r.json()
s = sections(j)
check("factory: minimum wage warn, short RM200", s["min_wage"]["status"] == "warn" and s["min_wage"]["numbers"]["kurang_sebulan"] == 200)
check("factory: hourly 7.21, OT 10.82", s["overtime"]["numbers"]["kadar_sejam"] == 7.21 and s["overtime"]["numbers"]["lebih_masa_hari_biasa_sejam"] == 10.82)
check("factory: leave 12 / sick 18 (2-5 years)", s["leave"]["numbers"]["cuti_tahunan_hari"] == 12 and s["leave"]["numbers"]["cuti_sakit_hari"] == 18)
check("factory: 48h week flagged", s["overtime"]["status"] == "warn")

# 3. dismissed 40 days ago
d = (dt.date.today() - dt.timedelta(days=40)).isoformat()
r = api({"work_type": "employee", "nationality": "citizen", "state": "Johor", "monthly_pay": 2500, "years": 1, "hours_week": 45, "age": 40, "ended_on": d})
j = r.json()
check("dismissed 40d: 20 days left", j["deadlines"] and j["deadlines"][0]["days_left"] == 20, str(j.get("deadlines")))
check("dismissed 40d: JPPM first contact", j["contacts"][0]["id"] == "jppm")
d = (dt.date.today() - dt.timedelta(days=70)).isoformat()
check("dismissed 70d: expired", api({"work_type": "employee", "state": "Johor", "monthly_pay": 2500, "ended_on": d}).json()["deadlines"][0]["days_left"] == -10)

# 4. Sabah
j = api({"work_type": "employee", "nationality": "citizen", "state": "Sabah", "monthly_pay": 2500, "years": 1, "age": 30}).json()
s = sections(j)
check("sabah: Ordinan Buruh Sabah, no EA overtime figures", "Sabah" in s["coverage"]["title"] and "overtime" not in s)
check("sabah: JTK Sabah contact", j["contacts"][0]["id"] == "jtksbh")

# 5. validation
check("bad work_type -> 422", api({"work_type": "x"}).status_code == 422)
check("future date -> 422", api({"work_type": "employee", "ended_on": "2999-01-01"}).status_code == 422)

# 6. PDF
r = requests.post(f"{BASE}/api/rights/pdf", json={"answers": {"work_type": "gig", "platform": "delivery", "nationality": "citizen", "state": "Selangor"}}, timeout=20)
doc = pymupdf.open("pdf", r.content)
check("pdf: valid, one A4 page", r.headers["content-type"] == "application/pdf" and len(doc) == 1 and abs(doc[0].rect.width - 595) < 2, f"{len(doc)} pages")
check("pdf: has KESUMA header and disclaimer", "KESUMA" in doc[0].get_text() and "bukan nasihat guaman" in doc[0].get_text())
doc[0].get_pixmap(dpi=100).save("data/shots/rights_pdf_rider.png")
doc.close()
r = requests.post(f"{BASE}/api/rights/pdf", json={"answers": {"work_type": "employee", "nationality": "citizen", "state": "Selangor", "monthly_pay": 1500, "years": 3, "hours_week": 48, "age": 30, "ended_on": (dt.date.today() - dt.timedelta(days=40)).isoformat()}}, timeout=20)
check("pdf: longest case (employee, dismissed) is one page", len(pymupdf.open("pdf", r.content)) == 1)

# 7. browser: demo and UI
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: m.type == "error" and "404" not in m.text and errs.append(m.text))
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(f"{BASE}/kesuma-ai/semak-hak", wait_until="load")
    check("start: hero demo button, side note, progress text", page.locator(".kai-demo-btn").count() == 1 and page.locator(".rt-side li").count() == 3 and page.inner_text("#rt-step") == "Soalan 1")
    check("start: option tiles have icons", page.locator(".rt-opt .ic").count() == 4)
    page.screenshot(path="data/shots/rights_start_1280.png")
    page.click(".kai-demo-btn")
    page.wait_for_selector(".rt-opt.on", timeout=8000)
    check("demo: a selection becomes visible", True)
    check("demo: demo bar visible", page.locator(".kai-demo-bar").count() == 1)
    page.wait_for_selector("#rt-head", timeout=25000)
    page.wait_for_selector(".kai-demo-bar.done", timeout=5000)
    head = page.inner_text("#rt-head")
    check("demo: verdict says Akta Pekerja Gig 2025", "Akta Pekerja Gig 2025" in page.inner_text(".rt-verdict"))
    check("demo: 4 key numbers incl. 1.25%", page.locator(".rt-stats .kai-stat").count() == 4 and "1.25%" in head)
    check("demo: PDF, aduan, mula semula in headline card", all(x in head for x in ("Muat turun PDF", "Buat aduan", "Mula semula")))
    txt = page.inner_text("#rt-result")
    check("demo: PERKESO protection and Tribunal route shown", "PERKESO" in txt and "Tribunal Pekerja Gig" in txt and "Pendamai JPPM" in txt)
    check("demo: route has 5 steps", page.locator(".rt-stepper li").count() == 5)
    check("demo: cards collapse details, short text <= 3 lines", page.locator(".rt-card details.kai-more").count() >= 5 and page.evaluate(
        "[...document.querySelectorAll('.rt-short')].every(e => e.getBoundingClientRect().height <= 3 * parseFloat(getComputedStyle(e).lineHeight) + 2)"))
    check("demo: contact cards with tel/mailto", page.locator('.rt-contact a[href^="tel:"]').count() >= 1 and page.locator('.rt-contact a[href^="mailto:"]').count() >= 1)
    page.screenshot(path="data/shots/rights_demo_1280.png", full_page=True)
    page.evaluate("window.scrollTo(0,0)")
    with page.expect_download(timeout=20000) as dl:
        page.click("#rt-pdf")
    check("demo: PDF download works", len(pymupdf.open(dl.value.path())) == 1)
    check("demo: complaint link", "/kesuma-ai/aduan?text=" in page.get_attribute("#rt-complain", "href"))
    check("demo: no console errors", not errs, "; ".join(errs[:3]))
    page.goto(f"{BASE}/kesuma-ai/semak-hak?demo=1", wait_until="load")
    page.wait_for_selector(".kai-demo-bar.done", timeout=25000)
    check("?demo=1 auto-runs to the result", page.locator("#rt-head").count() == 1)
    # manual flow: employee dismissed 40 days ago
    page.goto(f"{BASE}/kesuma-ai/semak-hak", wait_until="load")
    for q in ("employee", "citizen", "Selangor"):
        page.click(f'.rt-opt[data-v="{q}"]')
    page.fill("#rt-pay", "1500")
    page.click("text=Seterusnya")
    for q in ("1", "48", "30"):
        page.click(f'.rt-opt[data-v="{q}"]')
    page.click('.rt-opt[data-v="yes"]')
    page.fill("#rt-date", (dt.date.today() - dt.timedelta(days=40)).isoformat())
    page.click("text=Seterusnya")
    page.wait_for_selector("#rt-deadline", timeout=10000)
    check("manual: deadline banner shows 20", page.inner_text("#rt-deadline").startswith("20"), page.inner_text("#rt-deadline")[:30])
    check("manual: minimum wage warning card", page.locator('.rt-card.warn[data-id="min_wage"]').count() == 1)
    check("manual: dismissal route (4 steps) and red stat", page.locator(".rt-stepper li").count() == 4 and page.locator(".rt-stats .kai-stat.red").count() >= 1)
    page.screenshot(path="data/shots/rights_employee_1280.png", full_page=True)
    mctx = b.new_context(viewport={"width": 390, "height": 800})
    m = mctx.new_page()
    m.goto(f"{BASE}/kesuma-ai/semak-hak", wait_until="load")
    check("mobile start: no overflow, option tiles >= 44px", m.evaluate("document.documentElement.scrollWidth <= 392") and m.evaluate(
        "[...document.querySelectorAll('.rt-opt')].every(e => e.getBoundingClientRect().height >= 44)"))
    m.screenshot(path="data/shots/rights_start_390.png")
    m.goto(f"{BASE}/kesuma-ai/semak-hak?demo=1", wait_until="load")
    m.wait_for_selector(".kai-demo-bar.done", timeout=25000)
    m.wait_for_timeout(900)
    check("mobile result: no horizontal overflow", m.evaluate("document.documentElement.scrollWidth <= 392"))
    small = m.evaluate("[...document.querySelectorAll('#rt-result .kai-btn, #rt-result summary')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 43).length")
    check("mobile result: tap targets >= 44px", small == 0, str(small))
    m.screenshot(path="data/shots/rights_demo_390.png", full_page=True)
    b.close()

print("\nFAILED: " + ", ".join(fails) if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)
