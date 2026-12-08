"""Tests for the assistant. Usage: .venv\\Scripts\\python tools\\test_assistant.py http://127.0.0.1:8101"""
import sys

import requests
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8101").rstrip("/")
EXPECT = ["passport", "unpaid_wages", "min_wage", "dismissal", "accident"]
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


samples = requests.get(BASE + "/api/assistant/samples").json()
for lang, lst in samples["samples"].items():
    for exp, text in zip(EXPECT, lst):
        r = requests.post(BASE + "/api/assistant/ask", json={"text": text}).json()
        check(r["topic"] == exp and r["detected_lang"] == lang and r["lang"] == lang and r["citations"] or exp == "x",
              f"{lang} {exp} -> {r['topic']} ({r['detected_lang']}, conf {r['confidence']})")
r = requests.post(BASE + "/api/assistant/ask", json={"text": samples["demo"]["text"], "lang": "bn"}).json()
check(r["topic"] == "passport" and r["citations"][0]["section"] == "ধারা 12(1)(f)" and "Any person who" in r["citations"][0]["quote"], "demo case: Bengali passport, s.12(1)(f) quoted")
check(r["agencies"] and r["agencies"][0]["id"] == "jtksm" and r["handoff_url"].startswith("/kesuma-ai/aduan?text="), "demo case: JTKSM and hand-off")
r = requests.post(BASE + "/api/assistant/ask", json={"text": "asdf qwer"}).json()
check(r["topic"] is None and r["answer"]["summary"], "no-match gives polite answer")
check(requests.post(BASE + "/api/assistant/ask", json={"text": "x", "lang": "xx"}).status_code == 400, "bad lang rejected")

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)

    def page_for(url, w=1280, h=800):
        p = b.new_page(viewport={"width": w, "height": h})
        errs = []
        p.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errs.append(m.text))
        p.on("pageerror", lambda e: errs.append(str(e)))
        p.on("response", lambda r: r.status >= 400 and "favicon" not in r.url and errs.append(f"{r.status} {r.url}"))  # favicon 404 comes from the shared shell
        p.goto(url, wait_until="load", timeout=60000)
        p.wait_for_function("document.body.dataset.assistant === 'ready'", timeout=15000)
        return p, errs

    def no_overflow(p):
        # the site's own sidebar widget overflows by 15 px at desktop widths; only check our own elements
        return p.evaluate("[...document.querySelectorAll('.as-wrap, .as-wrap *')].every(e => e.closest('.kai-scroll-x') && e !== e.closest('.kai-scroll-x') || e.getBoundingClientRect().right <= window.innerWidth + 1)")

    for w, h, tag in ((1280, 800, "1280"), (390, 844, "390")):
        p, errs = page_for(BASE + "/kesuma-ai/pembantu", w, h)
        check(p.locator(".as-sug").count() >= 4, f"{tag} start: suggestion cards shown")
        check("whatsapp" not in p.content().lower(), f"{tag} start: no WhatsApp on page")
        check(no_overflow(p), f"{tag} start: no horizontal overflow")
        check(abs(p.locator(".as-foot").bounding_box()["y"] + p.locator(".as-foot").bounding_box()["height"] - (p.locator(".as-card").bounding_box()["y"] + p.locator(".as-card").bounding_box()["height"])) < 2, f"{tag} start: composer pinned at bottom of chat panel")
        p.screenshot(path=f"data/shots/assistant_start_{tag}.png")
        p.locator(".as-sug").first.click()
        p.wait_for_selector(".kai-msg.bot .kai-cite", timeout=15000)
        check(p.locator("#as-chips").is_visible() and p.locator(".as-sug").count() == 0, f"{tag}: chip row replaces cards after first message")
        check(no_overflow(p), f"{tag} answer: no horizontal overflow")
        check(not errs, f"{tag}: no console errors {errs}")
        p.close()

        p, errs = page_for(BASE + "/kesuma-ai/pembantu?demo=1", w, h)
        p.wait_for_function("document.body.dataset.demo === 'done'", timeout=40000)
        check(p.locator(".kai-msg.user .as-transcript").inner_text().startswith("আমার মালিক"), f"{tag} demo: transcript shown")
        check("Passports Act 1966" in p.locator(".kai-msg.bot .kai-cite").first.inner_text(), f"{tag} demo: Passports Act citation")
        check("JTKSM" in p.locator(".kai-msg.bot .as-agency").first.inner_text() and p.locator(".as-agency a[href^='tel:']").count() >= 1 and p.locator(".as-agency a[href^='mailto:']").count() >= 1, f"{tag} demo: JTKSM card with tel/mailto")
        check(p.locator(".kai-demo-bar.done").count() == 1, f"{tag} demo: demo bar finished")
        check(no_overflow(p), f"{tag} demo: no horizontal overflow")
        check(not errs, f"{tag} demo: no console errors {errs}")
        p.wait_for_timeout(600)
        p.screenshot(path=f"data/shots/assistant_demo_{tag}.png")
        p.close()

    p, errs = page_for(BASE + "/kesuma-ai/pembantu?embed=1", 410, 640)
    check(p.locator(".kai-hero").is_hidden() and p.locator(".as-side").is_hidden(), "embed: no hero, no right column")
    p.screenshot(path="data/shots/assistant_embed_start_410x640.png")
    p.fill("#as-input", "Gaji saya tak masuk dah 3 bulan")
    p.click("#as-send")
    p.wait_for_selector(".kai-msg.bot .kai-cite", timeout=15000)
    check(p.locator(".as-bubble .as-sum").last.inner_text().startswith("Majikan mesti bayar gaji"), "embed: BM answer")
    check(no_overflow(p), "embed: no horizontal overflow")
    check(not errs, f"embed: no console errors {errs}")
    p.wait_for_timeout(700)
    p.screenshot(path="data/shots/assistant_embed_410x640.png")
    p.close()
    b.close()

print("FAILED" if fails else "ALL PASSED", len(fails))
sys.exit(1 if fails else 0)





