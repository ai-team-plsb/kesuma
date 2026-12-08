"""Tests for Aduan Pintar. usage: .venv\\Scripts\\python tools\\test_complaints.py http://127.0.0.1:8102"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8102").rstrip("/")
TODAY = "2026-12-07"
# text, expected category, expected agency, expected urgency (None = do not check)
CASES = [
    ("Dah 3 bulan gaji tak masuk, majikan tak jawab call", "gaji_tidak_dibayar", "jtksm", "tinggi"),
    ("Gaji saya tak masuk sebulan", "gaji_tidak_dibayar", "jtksm", "sederhana"),
    ("My employer hasn't paid my wages for 2 weeks and won't answer calls", "gaji_tidak_dibayar", "jtksm", "biasa"),
    ("Gaji tak masuk 2 bulan di Kota Kinabalu, Maju Jaya Sdn Bhd, RM4500, kami 20 orang pekerja", "gaji_tidak_dibayar", "jtksbh", "tinggi"),
    ("OT tak dibayar, kerja 12 jam sehari di Kuching", "kerja_lebih_masa", "jtkswk", "biasa"),
    ("Majikan potong gaji saya RM300 tanpa sebab", "potongan_gaji", "jtksm", "biasa"),
    ("Gaji saya RM1200 sebulan sahaja", "gaji_minimum", "jtksm", "biasa"),
    ("Dah 5 hari tak dapat cuti sakit padahal ada MC", "cuti", "jtksm", "biasa"),
    ("Kilang tutup, tak dapat faedah pemberhentian", "faedah_penamatan", "jtksm", "biasa"),
    ("My boss holds my passport and won't let me leave", "pasport_buruh_paksa", "jtksm", "tinggi"),
    ("Asrama pekerja sesak dan tiada air", "perumahan_pekerja", "jtksm", "biasa"),
    ("Supervisor saya ganggu saya secara seksual dan sentuh badan saya", "gangguan_seksual", "jtksm", "tinggi"),
    ("Kena buang kerja semalam tanpa notis", "buang_kerja", "jppm", "sederhana"),
    ("Kena paksa resign pada 15 November 2026", "buang_kerja", "jppm", "sederhana"),
    ("Terjatuh dari scaffold di tapak bina di Shah Alam, kaki patah", "kemalangan_kerja", "jkkp", "tinggi"),
    ("Nak tuntut pampasan PERKESO selepas kemalangan kerja", "tuntutan_kecederaan", "perkeso", "tinggi"),
    ("Majikan tak caruman PERKESO saya walaupun gaji dipotong", "caruman_perkeso", "perkeso", "biasa"),
    ("Saya hilang kerja, nak claim SIP", "sip_hilang_kerja", "perkeso", "biasa"),
    ("Grab deactivate akaun saya tanpa sebab", "pekerja_gig_platform", "tpg", "biasa"),
    ("Syarikat halang kami menubuhkan kesatuan sekerja", "kesatuan_sekerja", "jheks", "biasa"),
    ("老板拖欠我三个月工资", "gaji_tidak_dibayar", "jtksm", "tinggi"),
    ("আমার মালিক ৩ মাস ধরে বেতন দিচ্ছে না", "gaji_tidak_dibayar", "jtksm", "tinggi"),
    ("मेरो मालिकले ३ महिनादेखि तलब दिएको छैन", "gaji_tidak_dibayar", "jtksm", "tinggi"),
    ("3 மாதமாக சம்பளம் தரவில்லை", "gaji_tidak_dibayar", "jtksm", "tinggi"),
    ("ကျွန်တော့်လစာ ၃ လ မပေးဘူး", "gaji_tidak_dibayar", "jtksm", "tinggi"),
]
LANG_OF = {"老板": "zh", "আমার": "bn", "मेरो": "ne", "மாத": "ta", "ကျွန်": "my"}
fails = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  {info}" if not ok else ""))
    if not ok:
        fails.append(name)


with sync_playwright() as p:
    api = p.request.new_context(base_url=BASE)
    # --- analyse cases
    for text, cat, ag, urg in CASES:
        r = api.post("/api/complaints/analyse", data={"text": text, "today": TODAY})
        j = r.json() if r.ok else {}
        got = (j.get("category"), j.get("agency"), j.get("urgency"))
        check(f"analyse [{j.get('lang')}] {text[:40]}", got == (cat, ag, urg), f"got {got} want {(cat, ag, urg)}")
    # --- details of the demo case
    j = api.post("/api/complaints/analyse", data={"text": "Dah 3 bulan gaji tak masuk, majikan tak jawab call"}).json()
    check("demo duration 3 bulan", (j["facts"]["duration"] or {}).get("days") == 90, j["facts"]["duration"])
    check("demo contact attempt noted", bool(j["facts"]["contact_attempts"]))
    check("demo form filled", all(j["form"].get(k) for k in ("cpTyp", "cpSubject", "cpDetail", "cpExpResult", "cpTarget1", "cpTarget2")))
    check("demo documents listed", len(j["documents"]) >= 4 and all(d["name"] and d["why"] for d in j["documents"]))
    check("demo next_steps have JTKSM phone", any("03-8000 8000" in s for s in j["next_steps"]))
    for k, lg in LANG_OF.items():
        t = next(c[0] for c in CASES if k in c[0])
        check(f"language {lg}", api.post("/api/complaints/analyse", data={"text": t}).json()["lang"] == lg)
    j = api.post("/api/complaints/analyse", data={"text": "Maju Jaya Sdn Bhd tak bayar gaji RM4,500 sejak 3 minggu lalu di Ipoh", "today": TODAY}).json()
    check("extract employer/amount/state", (j["facts"]["employer"], j["facts"]["amount_rm"], j["facts"]["state"]) == ("Maju Jaya Sdn Bhd", 4500.0, "Perak"), j["facts"])
    j = api.post("/api/complaints/analyse", data={"text": "Kena buang kerja pada 1/11/2026", "today": TODAY}).json()
    check("dismissal 60-day window (36 days left)", j["days_left"] == 60 - 36, j["days_left"])
    check("empty text rejected", api.post("/api/complaints/analyse", data={"text": " "}).status == 400)
    check("submit rejects bad analysis", api.post("/api/complaints/submit", data={"form": {"cpDetail": "x"}, "analysis": {}}).status == 400)
    # --- agencies.json filled
    for aid in ("jtksm", "jtksbh", "jtkswk", "jppm", "jkkp", "perkeso", "jheks", "tpg"):
        a = api.get(f"/api/complaints/agency/{aid}").json()
        check(f"agency {aid} has phone + source", bool(a["phone"] and a["source"]), a)
    # --- submit + status
    an = api.post("/api/complaints/analyse", data={"text": "Dah 3 bulan gaji tak masuk, majikan tak jawab call"}).json()
    s = api.post("/api/complaints/submit", data={"form": an["form"], "analysis": an})
    sj = s.json()
    import re
    check("submit returns ref", s.ok and bool(re.fullmatch(r"KESUMA-\d{4}-\d{6}", sj.get("ref", ""))), sj)
    s2 = api.post("/api/complaints/submit", data={"form": an["form"], "analysis": an}).json()
    check("refs are sequential", int(s2["ref"][-6:]) == int(sj["ref"][-6:]) + 1, (sj["ref"], s2["ref"]))
    st = api.get(f"/api/complaints/status/{sj['ref']}").json()
    check("status simulated, first step done", st["simulated"] and st["steps"][0]["state"] in ("done", "now") and st["current"] in ("diterima", "disemak"), st["current"])
    check("status unknown ref 404", api.get("/api/complaints/status/KESUMA-2026-999999").status == 404)
    check("status bad ref 400", api.get("/api/complaints/status/abc").status == 400)

    # --- UI: demo page
    browser = p.chromium.launch(channel="msedge", headless=True)
    try:
        for label, vp in (("desktop", {"width": 1280, "height": 800}), ("mobile", {"width": 390, "height": 844})):
            page = browser.new_page(viewport=vp)
            errors = []
            # "Failed to load resource" for the mirrored site's own assets (e.g. a missing .gif in the shell) is not ours: check /ai and /api responses instead
            page.on("console", lambda m, e=errors: e.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
            page.on("response", lambda r, e=errors: e.append(f"{r.status} {r.url}") if r.status >= 400 and ("/ai/" in r.url or "/api/" in r.url) else None)
            page.on("pageerror", lambda x, e=errors: e.append(str(x)))
            page.on("requestfailed", lambda r, e=errors: e.append("requestfailed " + r.url))
            page.goto(f"{BASE}/kesuma-ai/aduan")
            page.wait_for_selector("#cmp-text")
            page.screenshot(path=f"data/shots/complaints_start_{label}.png")
            check(f"start [{label}] one demo button in hero, no other", page.locator(".kai-hero .kai-demo-btn").count() == 1 and page.locator("#cmp-demo").count() == 0)
            page.goto(f"{BASE}/kesuma-ai/aduan?demo=1")
            page.wait_for_selector("#cmp-refnum", timeout=30000)
            ref = page.inner_text("#cmp-refnum")
            check(f"demo [{label}] reference shown", bool(re.fullmatch(r"KESUMA-\d{4}-\d{6}", ref)), ref)
            check(f"demo [{label}] routed to JTKSM", "JTKSM" in page.inner_text("#cmp-agency"))
            check(f"demo [{label}] no stray 'null' text", "null" not in page.inner_text("#cmp-agency"))
            check(f"demo [{label}] form filled", "gaji" in page.input_value("#f-cpSubject").lower() and page.input_value("#f-cpTyp") == "Aduan")

            check(f"demo [{label}] first status update", "diterima" in page.inner_text("#cmp-track").lower())
            check(f"demo [{label}] stepper on step 3", "now" in (page.locator("#cmp-stepper li").nth(2).get_attribute("class") or "") and page.locator("#cmp-stepper li.done").count() == 2)
            check(f"demo [{label}] copy button", page.locator("#cmp-copy").count() == 1)
            check(f"demo [{label}] demo bar done", page.locator(".kai-demo-bar.done").count() == 1)
            check(f"demo [{label}] step 2 view collapsed", page.locator("#cmp-result").is_hidden())
            check(f"demo [{label}] no horizontal overflow", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
            page.screenshot(path=f"data/shots/complaints_demo_{label}.png")
            page.screenshot(path=f"data/shots/complaints_demo_{label}_full.png", full_page=True)
            check(f"demo [{label}] no console errors", not errors, errors)
            page.close()
        # hand-off from assistant + status lookup
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(f"{BASE}/kesuma-ai/aduan?text=Kena%20buang%20kerja%20semalam&lang=ms")
        page.wait_for_selector("#cmp-agency h3", timeout=15000)
        check("hand-off ?text= analyses (JPPM)", "JPPM" in page.inner_text("#cmp-agency"))
        page.wait_for_function("document.querySelector(\"#send-ready\") || !document.querySelector(\"#cmp-send\").disabled", timeout=20000)
        check("step 2: documents 0/n count", re.search(r"0/\d dokumen", page.inner_text("#cmp-docs")) is not None)
        check("step 2: no raw file input visible", page.locator("#cmp-docs input[type=file]:visible").count() == 0)
        check("step 2: submit enabled when form ready", page.is_enabled("#cmp-send"))
        check("step 2: Perlu diisi marks", page.locator(".cmp-need").count() >= 1)
        check("step 2: agency select not truncated (full width)", page.evaluate("(()=>{const s=document.querySelector(\"#f-cpTarget1\"),w=s.closest(\".kai-field\");return s.getBoundingClientRect().width>=w.getBoundingClientRect().width-2})()"))
        page.screenshot(path="data/shots/complaints_step2_desktop.png", full_page=True)
        page.fill("#cmp-ref", sj["ref"])
        page.click("#cmp-check")
        page.wait_for_selector("#cmp-check-out .kai-timeline", timeout=10000)
        check("Semak status by reference", sj["ref"] in page.inner_text("#cmp-check-out"))
        page.close()
    finally:
        browser.close()
        api.dispose()

print("\n%d failed" % len(fails) if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)


