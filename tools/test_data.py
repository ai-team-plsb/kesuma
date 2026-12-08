"""Tanya Data tests. Usage: .venv\\Scripts\\python tools\\test_data.py [http://127.0.0.1:8105]"""
import re
import sys
from datetime import date

import requests
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8105"
LAST = date.today().year - 1
fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def numbers(a):
    vals = set()
    for ds in (a["chart"] or {}).get("datasets", []):
        vals.update(round(v, 1) for v in ds["data"] if v is not None)
    for r in a["table"]["rows"]:
        vals.update(round(v, 1) for v in r[1:] if isinstance(v, (int, float)))
    vals.update(round(h["value"], 1) for h in a.get("highlights", []))
    return vals


def expl_numbers(text):
    t = re.sub(r"\b(19|20)\d\d\b", " ", text)            # years
    t = re.sub(r"\bQ\d\b|15-24|15-30|\b\d{2}-\d{2}\b", " ", t)  # quarters, age bands
    t = re.sub(r"umur \d\d-\d\d|ages \d\d-\d\d", " ", t)
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", t)]


SMALL_JS = """[...document.querySelectorAll('#td-go,#td-mic,#td-table-btn,#td-csv,#td-speak,#td-sugg .kai-chip,#td-lang')]
  .filter(e => e.offsetParent).map(e => [e.id || e.textContent.slice(0, 20), Math.round(e.getBoundingClientRect().height)]).filter(x => x[1] < 44)"""


def check_stats(a):
    """Every stat is a number present in the data, or a difference of two such numbers."""
    have = numbers(a)
    check(2 <= len(a["stats"]) <= 5, "  %d stats" % len(a["stats"]))
    for s in a["stats"]:
        if s["kind"] == "value":
            check(round(s["value"], 1) in have or round(s["value"]) in {round(x) for x in have}, "  stat %s=%s in data" % (s["label"], s["value"]))
        else:
            r0, r1 = s["refs"]
            ok = round(r0, 1) in have and round(r1, 1) in have and abs(abs(r0 - r1) - abs(s["value"])) < 0.051
            check(ok, "  stat %s=%s derives from %s" % (s["label"], s["value"], s["refs"]))


def ask(q):
    return requests.post(BASE + "/api/data/ask", json={"q": q}, timeout=10).json()


CASES = [  # question, expected checks on understood fields
    ("Bandingkan kadar pengangguran belia Sabah dan Selangor 2022-2025", dict(metric="u_rate", states={"Sabah", "Selangor"}, intent="compare", lang="ms", y=(2022, 2025), youth=True, fallback=True)),
    ("Compare the unemployment rate in Johor and Penang 2020-2024", dict(metric="u_rate", states={"Johor", "Pulau Pinang"}, intent="compare", lang="en", y=(2020, 2024))),
    ("Aliran kadar pengangguran Selangor sejak 2019", dict(metric="u_rate", states={"Selangor"}, intent="trend", lang="ms", y=(2019, None))),
    ("Negeri mana kadar pengangguran tertinggi pada 2025?", dict(metric="u_rate", intent="ranking", lang="ms", y=(2025, 2025), top="Sabah")),
    ("Which state has the lowest unemployment rate in 2024?", dict(metric="u_rate", intent="ranking", lang="en", y=(2024, 2024))),
    ("Malaysia monthly unemployment rate 2025", dict(metric="u_rate", malaysia=True, freq="M", lang="en", y=(2025, 2025), rows=12)),
    ("Kadar penyertaan tenaga buruh Sarawak 2021-2025", dict(metric="p_rate", states={"Sarawak"}, lang="ms", y=(2021, 2025))),
    ("labour force participation rate Kelantan by sex", dict(metric="p_rate", states={"Kelantan"}, intent="compare", lang="en", by_sex=True)),
    ("Berapa bilangan penganggur Malaysia bulanan sejak 2025", dict(metric="lf_unemployed", malaysia=True, freq="M", lang="ms")),
    ("Youth unemployment rate in Malaysia since 2022", dict(metric="u_rate", youth=True, lang="en", y=(2022, None))),
    ("Bilangan bekerja di Kuala Lumpur 2020-2025", dict(metric="lf_employed", states={"W.P. Kuala Lumpur"}, lang="ms")),
    ("Kadar pengangguran mengikut umur", dict(metric="u_rate", intent="age", lang="ms")),
    ("Gaji median sektor formal Sabah tahun lepas", dict(metric="wages_median", states={"Sabah"}, lang="ms", y=(LAST, LAST))),
    ("Kadar pengangguran Malaysia dua tahun lepas", dict(metric="u_rate", malaysia=True, lang="ms", y=(date.today().year - 2, LAST))),
]


def main():
    for q, exp in CASES:
        a = ask(q)
        u = a["understood"]
        check(a["answerable"], f"answerable: {q}")
        if "metric" in exp:
            check(u["metric"] == exp["metric"], f"  metric {u['metric']}")
        if "states" in exp:
            check(set(u["states"]) == exp["states"], f"  states {u['states']}")
        if "intent" in exp:
            check(u["intent"] == exp["intent"], f"  intent {u['intent']}")
        if "lang" in exp:
            check(u["lang"] == exp["lang"], f"  lang {u['lang']}")
        if "y" in exp:
            check((u["years"]["from"], u["years"]["to"]) == exp["y"], f"  years {u['years']}")
        if exp.get("youth"):
            check(u["youth"], "  youth flag")
        if exp.get("fallback"):
            check(a.get("fallback") and any("tidak diterbitkan" in n for n in a["notes"]), "  says state youth data is not published")
        if exp.get("malaysia"):
            check(u["malaysia"], "  malaysia")
        if "freq" in exp:
            check(u["freq"] == exp["freq"], f"  freq {u['freq']}")
        if "rows" in exp:
            check(len(a["table"]["rows"]) == exp["rows"], f"  rows {len(a['table']['rows'])}")
        if exp.get("by_sex"):
            check(len(a["chart"]["datasets"]) == 2, "  two datasets (male, female)")
        if "top" in exp:
            check(a["table"]["rows"][0][0] == exp["top"], f"  top state {a['table']['rows'][0][0]}")
        check(a["chart"] is not None and a["sources"], "  chart and sources present")
        check_stats(a)
        check(a["title"] and a["subtitle"].endswith("(" + a["chart"]["unit"] + ")"), "  title/subtitle " + a["title"] + " | " + a["subtitle"])
        have, said = numbers(a), expl_numbers(a["explanation"])
        bad = [x for x in said if round(x, 1) not in have]
        check(len(said) > 0 and not bad, f"  explanation numbers in data {said} missing={bad}")
        check(a["explanation"].count(". ") <= 2, "  at most ~two sentences")

    # honest "cannot answer" cases
    a = ask("Berapa kemalangan pekerjaan di Johor pada 2024?")
    check(not a["answerable"] and a["chart"] is None and "kemalangan" in a["explanation"], "unanswerable: occupational accidents")
    a = ask("Kadar pengangguran Sabah 2031")
    check(not a["answerable"] and "belum berlaku" in a["explanation"], "unanswerable: future year")
    a = ask("hello there")
    check(not a["answerable"], "unanswerable: no metric")
    a = ask("Unemployment rate Malaysia 1995")
    check(a["answerable"] or "1995" in a["explanation"], "old year handled")

    # exact values from the official files (spot checks)
    a = ask("Kadar pengangguran Sabah dan Selangor 2025")
    row = [r for r in a["table"]["rows"] if r[0] == "2025"][0]
    check(row[1:] == [7.2, 2.0], f"Sabah/Selangor 2025 = 7.2/2.0 ({row})")

    # csv + suggestions
    r = requests.get(BASE + "/api/data/csv", params={"q": CASES[0][0]}, timeout=10)
    check(r.status_code == 200 and "Sabah" in r.text and "Sumber" in r.text, "csv download")
    check(len(requests.get(BASE + "/api/data/suggestions", timeout=10).json()["suggestions"]) >= 6, "suggestions")

    # browser: demo page
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        for w, h in ((1280, 800), (390, 844)):
            pg = b.new_page(viewport={"width": w, "height": h})
            errs = []
            pg.on("console", lambda m: m.type == "error" and "waves.gif" not in m.text and "404" not in m.text and errs.append(m.text))
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(BASE + "/kesuma-ai/tanya-data?demo=1", wait_until="load")
            pg.wait_for_timeout(1200)
            pg.screenshot(path=f"data/shots/data_v2_demo_start_{w}.png")
            check(pg.locator(".kai-hero .kai-demo-btn").count() == 1, f"hero demo button ({w}px)")
            check(pg.locator(".kai-demo-bar").count() == 1, "demo bar shown")
            pg.wait_for_selector(".kai-demo-bar.done", timeout=30000)
            check(pg.is_visible("#td-expl") and "Sabah" in pg.inner_text("#td-expl"), "demo explanation visible")
            check(pg.is_visible("#td-title") and "Kadar pengangguran" in pg.inner_text("#td-title"), "chart title: " + pg.inner_text("#td-title"))
            check("Sabah" in pg.inner_text("#td-sub") and "2022-2025" in pg.inner_text("#td-sub"), "chart subtitle: " + pg.inner_text("#td-sub"))
            n = pg.locator("#td-stats .kai-stat").count()
            check(n >= 3, "stats row")
            dom = [pg.inner_text("#td-stats .kai-stat:nth-child(%d) b" % i) for i in range(1, n + 1)]
            check(dom[:2] == ["7.2%", "2.0%"], "stats show Sabah/Selangor 2025: %s" % dom)
            check(pg.is_visible("#td-warn .kai-note.warn"), "fallback note shown as warn")
            check(pg.evaluate("document.querySelector('#td-warn').getBoundingClientRect().bottom <= document.querySelector('#td-chartwrap').getBoundingClientRect().top"), "warn note above chart")
            check(pg.evaluate("document.getElementById('td-chart').width") > 100, "chart canvas drawn")
            check(pg.locator("#td-chips .kai-chip").count() >= 4, "understood chips shown")
            check(pg.input_value("#td-q").startswith("Bandingkan"), "question typed in box")
            check(pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), f"no horizontal overflow ({w}px)")
            pg.screenshot(path=f"data/shots/data_v2_demo_end_{w}.png")
            if w == 390:
                small = pg.evaluate(SMALL_JS)
                check(not small, "tap targets >= 44px %s" % small)
            else:
                pg.click("#td-table-btn")
                check(pg.is_visible("#td-table"), "table toggle")
                pg.fill("#td-q", "Which state has the lowest unemployment rate?")
                pg.click("#td-go")
                pg.wait_for_function("document.getElementById('td-expl').innerText.includes('lowest')", timeout=10000)
                check(pg.locator("#td-stats .kai-stat").count() >= 3, "English answer shows stats")
                pg.fill("#td-q", "kemalangan pekerjaan 2024")
                pg.keyboard.press("Enter")
                pg.wait_for_function("document.getElementById('td-expl').innerText.includes('kemalangan')", timeout=10000)
                check(not pg.is_visible("#td-chartcard"), "unanswerable hides chart card")
                pg.screenshot(path="data/shots/data_v2_unanswerable_1280.png")
                pg.click("#td-sugg .kai-chip >> nth=1")
                pg.wait_for_function("document.getElementById('td-expl').innerText.includes('Sabah mencatat')", timeout=10000)
                pg.wait_for_timeout(900)
                pg.screenshot(path="data/shots/data_v2_ranking_1280.png")
                check(pg.locator("#td-sugg .kai-chip").count() == 6 and pg.locator("#td-sugg-more .kai-chip").count() >= 1, "6 chips + Lagi soalan")
            check(not errs, f"no console errors ({w}px) {errs}")
            pg.close()
        b.close()
    print("\nFAILED:" if fails else "\nALL PASSED", fails or "")
    sys.exit(1 if fails else 0)


main()
