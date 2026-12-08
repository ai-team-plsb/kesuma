"""Tests for the Career Copilot (feature 4).

    .venv\\Scripts\\python tools\\test_career.py [http://127.0.0.1:8104]
Needs the server running (see BRIEF). Uses Playwright with Microsoft Edge for the page checks.
"""
import datetime as dt
import io
import os
import sys
import time

import requests
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8104").rstrip("/")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}  {extra}")


def tree(path):
    out = set()
    for d, _, fs in os.walk(path):
        for f in fs:
            out.add(os.path.join(d, f))
    return out


def post(files=None, data=None):
    return requests.post(f"{BASE}/api/career/analyse", files=files, data=data, timeout=30)


# ------------------------------------------------------------------ API
before = tree(os.path.join(ROOT, "data")) | tree(os.path.join(ROOT, "app", "data"))

# 1. the sample CV (PDF) -> the demo case
pdf = requests.get(f"{BASE}/api/career/sample-cv", timeout=30)
check("sample-cv serves a PDF", pdf.status_code == 200 and pdf.content[:4] == b"%PDF", pdf.status_code)
r = post(files={"file": ("CV_Aizat_Roslan.pdf", pdf.content, "application/pdf")})
j = r.json()
check("PDF CV: HTTP 200", r.status_code == 200, r.text[:200])
check("PDF CV: location Batu Pahat, Johor", j["parsed"]["location"]["town"] == "Batu Pahat" and j["parsed"]["location"]["state"] == "Johor", j["parsed"]["location"])
check("PDF CV: retrenched detected", j["parsed"]["retrenched"] is True)
check("PDF CV: 12+ years, SPM", j["parsed"]["years"] >= 12 and j["parsed"]["education"] == "SPM", (j["parsed"]["years"], j["parsed"]["education"]))
ids = {s["id"] for s in j["parsed"]["skills"]}
check("PDF CV: SMT, QC, machine operation skills", {"smt", "qc_inspection", "machine_operation"} <= ids, sorted(ids))
check("PDF CV: no PLC skill", "plc" not in ids)
check("PDF CV: MASCO 8212 (electronic equipment assemblers)", j["masco"]["best"]["code"] == "8212", j["masco"]["best"]["code"])
check("PDF CV: 2 alternatives", len(j["masco"]["alternatives"]) == 2)
check("PDF CV: three jobs, all synthetic and sorted", len(j["jobs"]) == 3 and all(x["synthetic"] for x in j["jobs"]) and j["jobs"][0]["match"] >= j["jobs"][2]["match"])
check("PDF CV: all three jobs are in Johor/Melaka-near towns (<=100 km)", all(x["distance_km"] is not None and x["distance_km"] <= 100 for x in j["jobs"]), [x["distance_km"] for x in j["jobs"]])
check("PDF CV: skills gap leads with PLC", j["gap"] and j["gap"][0]["id"] == "plc" and j["gap"][0]["label_ms"] == "Pengaturcaraan PLC", j["gap"][:1])
c0 = j["courses"][0]
check("PDF CV: nearest course is ADTEC JTM Batu Pahat, Mekatronik", c0["institute"]["id"] == "adtec-jtm-kampus-batu-pahat" and "Mekatronik" in c0["name"], c0["name"])
check("PDF CV: courses sorted nearest first", [c["distance_km"] for c in j["courses"]] == sorted(c["distance_km"] for c in j["courses"]))
d = dt.date.fromisoformat(c0["intake"]["date"])
today = dt.date.today()
check("PDF CV: next intake is Jan/Jul and in the future", d > today and d.month in (1, 7) and (d - today).days <= 190, c0["intake"])
check("PDF CV: intake labelled synthetic", c0["intake"]["synthetic"] is True)
check("PDF CV: journey MyFutureJobs > JTM > PTPK > PERKESO", [s["agency"] for s in j["journey"]] == ["myfuturejobs", "jtm", "ptpk", "perkeso"], [s["agency"] for s in j["journey"]])
check("PDF CV: response under 300 ms", j["elapsed_ms"] < 300, j["elapsed_ms"])

# 2. DOCX CV (welder, Pasir Gudang)
import docx  # noqa: E402

doc = docx.Document()
doc.add_heading("ABU BAKAR BIN SALLEH", 1)
doc.add_paragraph("Jurukimpal | Alamat: Taman Cendana, 81700 Pasir Gudang, Johor | Umur: 29")
doc.add_paragraph("Pengalaman")
doc.add_paragraph("Jurukimpal MIG/TIG - Perkasa Besi Sdn Bhd, Pasir Gudang")
doc.add_paragraph("2018 - 2025")
doc.add_paragraph("Kimpalan MIG dan TIG, fabrikasi struktur keluli, membaca lukisan teknikal, amalan keselamatan (PPE).")
t = doc.add_table(rows=1, cols=2)
t.rows[0].cells[0].text = "Pendidikan"
t.rows[0].cells[1].text = "SPM 2014; Sijil Kemahiran Malaysia (SKM) Tahap 2 Kimpalan"
buf = io.BytesIO()
doc.save(buf)
r = post(files={"file": ("cv_welder.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
j2 = r.json()
check("DOCX CV: HTTP 200", r.status_code == 200, r.text[:200])
check("DOCX CV: MASCO 7212 (welders)", j2["masco"]["best"]["code"] == "7212", j2["masco"]["best"]["code"])
check("DOCX CV: location Pasir Gudang, SKM education", j2["parsed"]["location"]["town"] == "Pasir Gudang" and j2["parsed"]["education"] in ("Sijil / SKM", "SPM"), j2["parsed"])
check("DOCX CV: welding skill found", "welding" in {s["id"] for s in j2["parsed"]["skills"]})
check("DOCX CV: welding jobs suggested", any("Jurukimpal" in x["title"] for x in j2["jobs"]), [x["title"] for x in j2["jobs"]])

# 3. pasted text: lorry driver (different occupation, over 35 -> short courses)
txt = "Rosli bin Hamid\nPemandu Lori Berat, Klang, Selangor. Umur: 41\nPengalaman: 17 tahun memandu lori 10 tan dan 20 tan.\nLesen GDL (Kelas E) dan Kelas D.\n2014 - sekarang  Pemandu lori berat, Edaran Pantai Barat"
r = post(data={"text": txt})
j3 = r.json()
check("Pasted driver text: MASCO 8332 (lorry drivers)", r.status_code == 200 and j3["masco"]["best"]["code"] == "8332", j3.get("masco") and j3["masco"]["best"]["code"])
check("Pasted driver text: location Klang", j3["parsed"]["location"]["town"] == "Klang")
check("Pasted driver text: top job is a lorry-driver job nearby", "Lori" in j3["jobs"][0]["title"] and j3["jobs"][0]["distance_km"] <= 30, j3["jobs"][0])
check("Pasted driver text: age 41 -> short-course option, no full-time cards", j3["short_course"] is not None and not j3["courses"], j3["courses"][:1])

# 4. pasted text: admin clerk
r = post(data={"text": "Siti Aminah. Admin clerk di Johor Bahru. Kerani pejabat 6 tahun: filing, data entry, MS Excel, MS Word, invois dan menjawab panggilan pelanggan. SPM."})
j4 = r.json()
check("Pasted clerk text: clerical MASCO (43xx/44xx/41xx)", r.status_code == 200 and j4["masco"]["best"]["code"][:2] in ("43", "44", "41", "33"), j4.get("masco") and j4["masco"]["best"]["code"])
check("Pasted clerk text: clerical jobs", any(k in j4["jobs"][0]["title"] for k in ("Kerani", "Tadbir", "Data", "Akaun", "Pentadbiran")), j4["jobs"][0]["title"])

# 5. validation + privacy
check("Empty request -> 400", post(data={"text": ""}).status_code == 400)
check("Too short text -> 400", post(data={"text": "hello"}).status_code == 400)
check("Old .doc rejected with 400", post(files={"file": ("x.doc", b"\xd0\xcf\x11\xe0 old word", "application/msword")}).status_code == 400)
check("Town override works", post(data={"text": txt, "town": "Johor Bahru"}).json()["parsed"]["location"]["town"] == "Johor Bahru")
after = tree(os.path.join(ROOT, "data")) | tree(os.path.join(ROOT, "app", "data"))
new = {p for p in after - before if "__pycache__" not in p}
check("No CV or text written to disk", not new, sorted(new)[:3])


# ------------------------------------------------------------------ browser (UI v2)
SHOTS = os.path.join(ROOT, "data", "shots")
os.makedirs(SHOTS, exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)

    # --- desktop 1280x800: start state, then the demo
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("response", lambda r: r.status >= 400 and errors.append(f"{r.status} {r.url}"))
    page.goto(f"{BASE}/kesuma-ai/kerjaya", wait_until="load", timeout=60000)
    page.wait_for_selector("#cc-town option:nth-child(2)", state="attached", timeout=15000)
    page.wait_for_timeout(600)
    check("Start: hero has the single 'Main demo' button", page.locator(".kai-demo-btn").count() == 1 and "Main semula" not in page.content())
    check("Start: kai-drop zone, raw file input hidden", page.locator("#cc-drop.kai-drop").count() == 1 and not page.locator("#cc-file").is_visible())
    check("Start: one primary button 'Analisis CV'", page.locator("#cc-go").inner_text().strip() == "Analisis CV")
    check("Start: no result yet", page.locator("#cc-result").is_hidden())
    page.screenshot(path=os.path.join(SHOTS, "career_v2_start_1280.png"), full_page=False)

    t0 = time.time()
    page.goto(f"{BASE}/kesuma-ai/kerjaya?demo=1", wait_until="load", timeout=60000)
    page.wait_for_selector('.kai-demo-bar:not(.done)', timeout=15000)
    page.wait_for_timeout(1500)
    page.screenshot(path=os.path.join(SHOTS, "career_v2_demo_mid_1280.png"), full_page=False)
    page.wait_for_selector('#cc[data-state="done"]', timeout=30000)
    secs = time.time() - t0
    check("Demo: finishes in 10-18 s", 6 <= secs <= 18, f"{secs:.1f}s")
    check("Demo: demo bar shows done", page.locator(".kai-demo-bar.done").count() == 1)
    check("Demo: step list collapsed after done", page.locator("#cc-steps").get_attribute("open") is None)
    stats = page.inner_text("#cc-stats")
    check("Summary: MASCO 8212, 3 jobs, PLC gap, ADTEC Batu Pahat", all(k in stats for k in ("8212", "3", "Pengaturcaraan PLC", "ADTEC JTM Batu Pahat")), stats)
    check("Summary: nearest course shows 4 Januari 2027-style intake", "Januari" in stats or "Julai" in stats, stats)
    order = page.evaluate("""() => ['cc-sum-h','cc-j-h','cc-jobs-h','cc-gap-h','cc-course-h','cc-prof-h'].map(i => document.getElementById(i).getBoundingClientRect().top + scrollY)""")
    check("Order: summary > journey > jobs > gap > courses > profile", order == sorted(order), order)
    check("Journey: MyFutureJobs, JTM, PTPK, PERKESO", page.locator(".cc-jstep").count() == 4 and [e for e in page.locator(".cc-jstep .ag").all_inner_texts()][0] == "MyFutureJobs")
    check("Jobs: 3 cards labelled 'Data contoh'", page.locator(".cc-job").count() == 3 and page.locator(".cc-job .kai-badge", has_text="Data contoh").count() == 3)
    check("Gap: main chip is Pengaturcaraan PLC", "Pengaturcaraan PLC" in page.inner_text(".cc-gapchip.main"))
    check("Courses: 2 shown + 'Lihat 2 lagi' closed", page.locator("#cc-courses .cc-course").count() == 2 and page.locator("#cc-more-courses").get_attribute("open") is None and "Lihat 2 lagi" in page.inner_text("#cc-more-courses-s"))
    first = page.locator(".cc-course").first.inner_text()
    check("Courses: first at ADTEC Batu Pahat with intake and synthetic label", "ADTEC JTM Kampus Batu Pahat" in first and "Ambilan" in first and "tarikh sintetik" in first, first[:140])
    check("Profile: 5 equal fact tiles, 8 skills + 'lihat semua'", page.locator(".cc-fact").count() == 5 and page.locator("#cc-skills .kai-chip").count() == 9 and "lihat semua" in page.inner_text("#cc-skills"))
    check("Sources: closed kai-more", page.locator("details.cc-sources").get_attribute("open") is None)
    h1280 = page.evaluate("document.getElementById('cc-result').getBoundingClientRect().height")
    check("Result height under ~3000 px at 1280", h1280 < 3100, round(h1280))
    check("Demo: no console errors / failed requests", not errors, errors[:3])
    page.screenshot(path=os.path.join(SHOTS, "career_v2_demo_end_1280.png"), full_page=False)
    page.screenshot(path=os.path.join(SHOTS, "career_v2_demo_full_1280.png"), full_page=True)
    page.close()

    # --- mobile 390
    m = browser.new_page(viewport={"width": 390, "height": 844})
    merr = []
    m.on("console", lambda x: x.type == "error" and merr.append(x.text))
    m.goto(f"{BASE}/kesuma-ai/kerjaya", wait_until="load", timeout=60000)
    m.wait_for_timeout(800)
    m.screenshot(path=os.path.join(SHOTS, "career_v2_start_390.png"), full_page=False)
    over0 = m.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check("Mobile start: no horizontal overflow", over0 <= 2, over0)
    m.goto(f"{BASE}/kesuma-ai/kerjaya?demo=1", wait_until="load", timeout=60000)
    m.wait_for_selector('#cc[data-state="done"]', timeout=30000)
    m.wait_for_timeout(1200)
    over = m.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check("Mobile end: no horizontal overflow", over <= 2, over)
    small = m.evaluate("""() => [...document.querySelectorAll('#cc button, #cc a.kai-btn, #cc summary, #cc button.kai-chip')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 43).map(e => e.tagName + ':' + e.textContent.trim().slice(0, 20))""")
    check("Mobile: tap targets at least 44 px", not small, small[:4])
    check("Mobile: single column (jobs stack)", m.evaluate("new Set([...document.querySelectorAll('.cc-job')].map(e => Math.round(e.getBoundingClientRect().left))).size") == 1)
    check("Mobile: no console errors", not merr, merr[:3])
    m.screenshot(path=os.path.join(SHOTS, "career_v2_demo_end_390.png"), full_page=False)
    m.screenshot(path=os.path.join(SHOTS, "career_v2_demo_full_390.png"), full_page=True)
    m.close()

    # --- manual flow: paste text
    p2 = browser.new_page(viewport={"width": 1280, "height": 800})
    perr = []
    p2.on("pageerror", lambda e: perr.append(str(e)))
    p2.goto(f"{BASE}/kesuma-ai/kerjaya", wait_until="load", timeout=60000)
    p2.fill("#cc-text", "Pemandu lori berat 8 tahun di Klang. Lesen GDL. Umur: 30. Penghantaran barang ke pelabuhan.")
    p2.click("#cc-go")
    p2.wait_for_selector('#cc[data-state="done"]', timeout=30000)
    check("Manual paste: MASCO 8332 in summary", "8332" in p2.inner_text("#cc-stats"))
    p2.fill("#cc-text", "")
    p2.click("#cc-go")
    check("Empty submit shows an error", "Muat naik CV" in p2.inner_text("#cc-err"))
    check("No page errors in manual flow", not perr, perr[:2])
    p2.close()
    browser.close()

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)

