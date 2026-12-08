# KESUMA AI prototype: shared brief for every feature worker

The user (a Solution Architect) will present six AI solutions to KESUMA (Kementerian Sumber Manusia, Malaysia's
Ministry of Human Resources) as a working prototype running on a local copy of https://www.mohr.gov.my.
It must look like part of their website and every "demo moment" must work flawlessly, offline from AI services.

Project root: `C:\Users\Ameer Fiqry\.kiro\crew\workspace\kesuma-ai` (Windows, PowerShell). Python 3.12 venv in `.venv`
with fastapi, uvicorn, requests, beautifulsoup4, lxml, pymupdf (`import pymupdf`), rank-bm25, python-docx, playwright.

## Hard rules

1. **No external AI.** No LLM APIs, no OmniRoute, no cloud AI. The "AI" is local, deterministic Python: language
   detection, keyword/phrase rules, BM25 retrieval, scoring, entity extraction, templates. Each API call < 300 ms.
2. **Voice** uses the browser's Web Speech API through the shared kit (`KAI.listen`, `KAI.speak`). Nothing else.
3. **Accuracy.** Legal facts, rates, deadlines, section numbers, agency names, phone numbers and URLs must come from an
   official source (AGC Laws of Malaysia updated texts at lom.agc.gov.my, Federal Gazette, ministry/agency websites,
   data.gov.my / OpenDOSM). Store the source URL next to each fact in your data files. Never invent law, numbers,
   contacts or URLs; if you cannot verify something, leave it out and list it in your report.
4. **Synthetic data must be labelled** in the UI ("Data contoh" / "Data sintetik untuk demo"): sample vacancies,
   complaints, course intake dates, employers. Use fictional company names for synthetic employers.
5. **www.mohr.gov.my blocks our IP for ~20 minutes after bursts of requests** (FortiWeb firewall). Do not crawl it or
   send batches. Use the local copy first: `data/mirror/manifest.json` maps URL -> entry, file under
   `data/mirror/files/<entry.f>` (raw HTML). Pages in the copy: `/`, `/index.php/pertanyaan/soalan-lazim`,
   `/index.php/pertanyaan/maklumbalas-aduan`, `/index.php/pertanyaan/peta-laman`, `/index.php/info-korporat/jabatan-agensi`,
   `/index.php/sumber/statistik-pekerjaan-perburuhan`, `/index.php/media-berita/kenyataan-media`,
   `/aktapekerjagig2025/` (Gig Workers Act 2025 microsite), `/tpg/` (Gig Workers Tribunal microsite).
   Note: many Joomla article pages on the live site are masked with "XXXX" by their firewall; that is the real site.
   If you truly need another mohr.gov.my page: at most one request every 3 s, or use the Wayback Machine
   (`https://web.archive.org/web/2026id_/<url>`). Other websites: normal polite use.
6. **Own only your files** (below). Do not edit `app/server.py`, `app/shell.py`, `app/mirror.py`, `app/static/kit/*`,
   `crawler/*` or another worker's files. Need a shared change? Describe it in your report.
7. Do not `pip install` unless essential (other workers share the venv); if you must, install one package and say so.

## How the app fits together

- `app/server.py` serves `/kesuma-ai/<slug>` from `app/pages/<fragment>.html`, wrapped by `app/shell.py` in the real
  site's header, menu and footer (from the mirrored home page). `?embed=1` returns the fragment without the site chrome.
- It auto-includes `app/features/<module>.py`, which must define `router = APIRouter(prefix="/api/<module>")`.
- Static files: `app/static/<x>` is served at `/ai/<x>`. Put page CSS/JS in `app/static/<module>/` and reference it
  from your fragment (`<link rel="stylesheet" href="/ai/<module>/<module>.css">`, `<script src="/ai/<module>/<module>.js" defer>`).
- The shared kit is already loaded in `<head>` of every AI page: `/ai/kit/kit.css` and `/ai/kit/kit.js` (`window.KAI`).
  Read both files before you start. Classes: `kai-hero`, `kai-crumbs`, `kai-proto`, `kai-wrap`, `kai-grid`, `kai-cols`
  (`wide-left`), `kai-row`, `kai-stack`, `kai-card` (`accent`), `kai-btn` (`navy`, `ghost`, `small`, `icon`,
  `recording`), `kai-field`, `kai-label`, `kai-input`, `kai-select`, `kai-textarea` (`filled`), `kai-chip` (`on`),
  `kai-badge` (`high`, `med`, `low`, `info`), `kai-note` (`warn`, `danger`), `kai-cite` (`.src`, `blockquote`),
  `kai-chat`, `kai-msg` (`user`, `bot`), `kai-typing`, `kai-steps`, `kai-timeline` (`done`, `now`), `kai-table`,
  `kai-tabs`, `kai-toast`. JS: `KAI.h(tag, attrs, ...children)`, `KAI.esc`, `KAI.api(url, data?)` (JSON or FormData),
  `KAI.detectLang`, `KAI.LANGS`, `KAI.lang(code)`, `KAI.listen({lang, onText, onEnd, onError})` -> stop(),
  `KAI.speak(text, lang)` -> false if no voice, `KAI.stopSpeaking()`, `KAI.toast(msg)`, `KAI.typeInto(el, value)`
  (animated form filling), `KAI.qs` (URLSearchParams), `KAI.embed`.
- Brand: red `#C80E2F`, dark red `#571418`, navy `#030E5D`, blue `#0B1F9E`, light `#F7F9FE`; font Source Sans Pro.
- Chart.js 4 is vendored at `/ai/vendor/chart.umd.min.js`.
- Shared data: `app/data/agencies.json` (ids: kesuma, jtksm, jtksbh, jtkswk, jppm, jkkp, perkeso, jheks, tpg, mp, jtm,
  ptpk, hrdcorp, jpk, myfuturejobs). Read it at request time. Only the complaints worker edits it.
- Runtime data written by the app goes in `data/runtime/`.

## Page conventions

- Fragment starts with a hero: `<div class="kai-hero"><div class="kai-wrap"><div class="kai-crumbs"><a href="/">Laman
  Utama</a> &rsaquo; <a href="/kesuma-ai">KESUMA AI</a> &rsaquo; PAGE</div><h1>TITLE <span class="kai-proto">Prototaip</span></h1><p>...</p></div></div>`
  then `<div class="kai-wrap">...</div>`.
- UI text in Bahasa Melayu (the site's language): short, plain words. Desktop 1440 px and mobile 390 px must both work.
- `?demo=1` auto-plays the demo moment from the proposal: visible, paced steps (typing, analysing, filling), ending in
  the full result, in under ~15 seconds. Provide a "Main semula demo" button.
- Show a short "Prototaip" note where data is synthetic, and the source + date for real data.

## Ports, modules, files

| Feature | URL | fragment | module | test port |
|---|---|---|---|---|
| 1 Multilingual voice assistant | /kesuma-ai/pembantu | assistant | assistant | 8101 |
| 2 Smart complaints | /kesuma-ai/aduan | complaints | complaints | 8102 |
| 3 Semak Hak Saya | /kesuma-ai/semak-hak | rights | rights | 8103 |
| 4 Career Copilot | /kesuma-ai/kerjaya | career | career | 8104 |
| 5 Tanya Data | /kesuma-ai/tanya-data | data | data | 8105 |
| 6 Early-warning dashboard | /kesuma-ai/amaran-awal | warning | warning | 8106 |

Your files: `app/features/<module>.py`, `app/pages/<fragment>.html`, `app/static/<module>/**`, `app/data/<module>/**`,
`data/raw/<module>/**`, `tools/test_<module>.py`, `data/shots/<module>_*`.

## Contracts between features

- Assistant -> complaints hand-off: link to `/kesuma-ai/aduan?text=<urlencoded text>&lang=<code>`; the complaints
  page auto-analyses `text` on load.
- Complaints appends every submitted complaint as one JSON line to `data/runtime/complaints.jsonl`:
  `{"ref", "created" (ISO 8601), "lang", "text", "category", "agency", "urgency", "state", "sector", "employer", "facts"}`.
  The early-warning dashboard reads that file on each request and merges it with its synthetic data (badge "baru").
- Language codes everywhere: ms, en, zh, ta, bn, ne, my.

## Testing (required)

- Start your own server in the background:
  `Start-Process .venv\Scripts\python.exe -ArgumentList "-m","uvicorn","app.server:app","--host","127.0.0.1","--port","<port>" -WindowStyle Hidden -PassThru`
  and stop it (Stop-Process) when you finish.
- `.venv\Scripts\python tools\shot.py <url> data\shots\<module>_<name>.png [--full] [--width 390]` screenshots in
  headless Edge and prints console errors and failed requests. Look at your screenshots (read the PNG) and fix what
  looks wrong.
- Write `tools/test_<module>.py` (Playwright sync API, `chromium.launch(channel="msedge", headless=True)`, base URL
  from argv) that checks your APIs with a few real cases (including the demo case) and loads `?demo=1`, waits for the
  final result, and asserts it is shown with no console errors. Run it and paste the output in your report.
- Close browsers when done; the machine has ~8 GB free shared by six workers.

## Report (your final message)

What works, how to demo it, test output, screenshots paths, data sources (URLs), what is synthetic, known limits,
and any change you need in shared files.

## UI/UX v2 rules (apply to every page)

The user asked for a better UI/UX across all six solutions. The audience is KESUMA officials watching a live demo on
a projector, then citizens on phones. Goal: each page tells one clear story, in order, without a wall of text.

New shared kit pieces (already in `/ai/kit/kit.css` and `kit.js`, read them):
- Headings are now Source Sans Pro (the site's section style), not the template serif.
- `kai-section-title`: uppercase section heading with the site's short blue rule.
- `kai-stats` / `kai-stat` (`red`, `green`, `dark`): big key numbers with a short label.
- `details.kai-more` (`plain`): collapsible detail ("Lihat butiran", sources, legal text, long lists).
- `KAI.heroDemo(runFn, label?)`: adds the "Main demo" button in the hero. Use it as the ONLY demo entry point;
  remove other demo/replay buttons. `?demo=1` still auto-runs the same function.
- `KAI.demoBar(parentEl, totalSteps)` -> `{step(n, text), done(text)}`: one progress strip for the demo steps.
- `kai-stepper` (`li.done`, `li.now`): horizontal steps for multi-step flows.
- `kai-drop` (`over`, `has-file`): styled drop zone; never show a raw "Choose File" input.
- `kai-scroll-x`: chip rows that scroll sideways on phones instead of wrapping into a mess or overflowing.
- `KAI.scrollTo(el)`, `KAI.sleep(ms)`, `KAI.demo` (true when `?demo=1`).
- kit.js adds a switcher bar under the hero linking all six solutions; the hero no longer has a bottom margin.
- Every element with an id, every `.kai-card` and `section` gets `scroll-margin-top: 104px`, so `KAI.scrollTo` keeps
  it clear of the site's sticky menu bar.

Rules:
1. Lead with the answer. The first thing a result shows is the headline outcome in one sentence plus 2-4 key
   numbers (`kai-stats`). Details, legal text, sources and long lists go in `kai-more` toggles.
2. No paragraph longer than 3 lines in a card. Prefer steps, chips and numbers over prose.
3. One primary (red) button per step. Secondary actions are `ghost`/`navy`. Similar actions sit in the same place on
   every page.
4. Keep pages short: no section should need more than one screen at 1280x800 unless it is the main working area.
5. The demo walks the story in order with `KAI.demoBar`, scrolls smoothly to each new part (`KAI.scrollTo`) and ends
   on the final result in view. Pace it so a presenter can talk over it (about 10-18 s total).
6. Mobile 390 px: single column, no horizontal page overflow, tap targets at least 44 px, chip rows in `kai-scroll-x`.
7. States: show loading, empty and error states in plain BM. Result regions have `aria-live="polite"`.
8. Keep everything that is already correct: data, sources, labels for synthetic data, API contracts, tests. Update
   your test file for the new UI and make it pass. Check your own screenshots at 1280 and 390 px (start state and
   end of demo) and fix what looks wrong before you report.

## Motion rules (approved by the user: "modern and classy")

Shared pieces, already built: `/ai/kit/motion.css` and `/ai/kit/motion.js` (loaded on every AI page after kit.js).
Read both before you start.
- `<html>` gets `.kai-motion` only when motion is allowed. Put every page-level CSS animation/transition under
  `.kai-motion ...` so reduced-motion devices and automated tests see the final state at once.
- `KAI.calm()` is true for reduced motion and in automated tests (`navigator.webdriver`). `?motion=1` forces motion on
  (for screenshots), `?motion=0` forces it off. Every kit helper already lands at once when calm; check `KAI.calm()`
  before any custom animation of your own.
- Tokens: `--kai-ease` (ease-out), `--kai-t1` 160ms, `--kai-t2` 280ms, `--kai-t3` 450ms, `--kai-t4` 700ms; JS `KAI.EASE`.
- Already automatic: hero lines rise on load; direct children of the main `.kai-wrap`, children of any `.kai-grid` and
  of `.kai-stats` rise in order (also when added later); `.kai-msg.user/.bot` slide in from their side; buttons lift on
  hover and press on click; stepper lines fill and ticks pop in (`li.done`); timeline dots pop; `details.kai-more`
  opens/closes smoothly and its "+" turns into "-"; the demo strip fades each step and draws a tick when done; the tab
  bar underline slides; toasts slide up.
- Helpers: `KAI.reveal(container | [els])` (fade up on scroll, then count up `.kai-stat b` / `[data-count]`),
  `KAI.countUp(el)` (only text with exactly one number; skips years/codes; put `data-count="off"` to skip),
  `KAI.stagger(nodes, {from: "up"|"left"|"right"|"scale", gap, dur, delay})` -> Promise, `KAI.highlight(el, "r, g, b")`
  (one soft glow ring), `KAI.tick(delayMs)` (SVG tick that draws itself), `KAI.roll(el, text)` (digits roll into place;
  for reference numbers and codes), `KAI.ring(pct, {size, stroke, color, label})` (ring that fills, label counts up),
  `KAI.skeleton(lines)` (shimmer placeholder while loading).

Rules:
1. Motion only where it shows something: arrival, filling, choosing, change, order. Everything else stays still.
2. Short and soft: 160-700 ms per element, staggers 40-90 ms, ease-out, move 8-16 px. No bounce, spin, confetti,
   parallax or typewriter on headings. Numbers never overshoot.
3. Only `transform` and `opacity` (SVG `stroke-dashoffset` and Chart.js animations are fine). No layout animation
   beyond the kit's fold-outs.
4. No endless loops. A decorative pulse runs at most 3 times. Allowed while a state lasts: loading shimmer, the
   recording indicator, speaking bars, then they stop.
5. One lit element at a time when the motion is about choosing (e.g. the chosen agency lights, the others dim).
6. Each demo may get at most ~2 s longer and must still finish within ~12 s with motion on.
7. Keep data, text, API, labels and tests unchanged in meaning. Automated tests run calm, so they keep reading final
   values; keep them passing.
8. Check the motion yourself: `tools\motion_shots.py <url> data\shots\motion\<module>_<name> --times 200,600,1200,2500
   --rate 0.25 [--click <selector>] [--width 390]` captures slowed frames with motion on; read the PNGs. Also
   `tools\demo_timing.py --motion <slug>` (demo time with motion on) and `--reduced` frames (must land at once).
