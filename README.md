# KESUMA AI prototype

A local copy of the UI of https://www.mohr.gov.my with six AI solutions built into it, for a proposal to KESUMA
(Kementerian Sumber Manusia). The "AI" runs as local rules on this PC: no AI service, no API keys, no internet
needed except for Google Fonts and the browser's own speech features.

## Run

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

This opens http://127.0.0.1:8000/kesuma-ai. Use Microsoft Edge or Google Chrome. The mic needs a browser
microphone permission. Spoken answers need a voice for that language on the device; Edge has online voices for most of them.

| # | Solution | Page | Demo (auto-plays) |
|---|---|---|---|
| 1 | Multilingual voice assistant | /kesuma-ai/pembantu | /kesuma-ai/pembantu?demo=1 (Bengali voice note about a held passport) |
| 2 | Smart complaints (SISPAA) | /kesuma-ai/aduan | /kesuma-ai/aduan?demo=1 ("Dah 3 bulan gaji tak masuk...") |
| 3 | Semak Hak Saya | /kesuma-ai/semak-hak | /kesuma-ai/semak-hak?demo=1 (food-delivery rider, PDF) |
| 4 | Career Copilot | /kesuma-ai/kerjaya | /kesuma-ai/kerjaya?demo=1 (retrenched operator, Batu Pahat) |
| 5 | Tanya Data | /kesuma-ai/tanya-data | /kesuma-ai/tanya-data?demo=1 (Sabah vs Selangor) |
| 6 | Early-warning dashboard (internal) | /kesuma-ai/amaran-awal | /kesuma-ai/amaran-awal?demo=1 (Johor alert) |

**Online demo (GitHub Pages):** https://ai-team-plsb.github.io/kesuma/kesuma-ai/ — a static copy on the `gh-pages`
branch, built by `tools/export_static.py`. Pages cannot run Python, so the AI answers there are recorded from the real
app: every "Main demo", every sample button and the voice-assistant samples work; other typed input gets the closest
recorded answer or a short "not recorded" note. To rebuild it after a change, run `tools/export_static.py`, then push
the `site/` folder to `gh-pages`.

To let colleagues review it from anywhere, run `powershell -ExecutionPolicy Bypass -File .\share.ps1`. It prints a
temporary `https://….trycloudflare.com` link (Cloudflare quick tunnel). There is no login: anyone with the link can
open it; pages are marked noindex. The link changes on each run and works while that window stays open.

Every page of the copied site gets a **KESUMA AI** menu entry and a **Tanya KESUMA AI** button (the assistant in a panel).
A complaint sent in solution 2 appears in solution 6 a moment later (badge "baru"). To start a demo fresh,
delete `data\runtime\complaints.jsonl`.

## What is real and what is sample data

- **Real:** the site UI, law text quoted by the assistant (AGC Laws of Malaysia PDFs, listed in
  `data\raw\assistant\_sources.json`), entitlement rules (Employment Act 1955, Minimum Wages Order 2024, Industrial
  Relations Act s.20, EIS Act 2017, Gig Workers Act 2025), agency contacts (`app\data\agencies.json`, each with its
  source page), SISPAA form fields (read from the public form), MASCO 2020 codes, JTM institutes and courses,
  DOSM labour statistics (OpenDOSM), ILO forced-labour indicators, state boundaries (geoBoundaries).
- **Sample, labelled on screen:** job vacancies and employers, course intake days, complaint status progress,
  and all complaints, accidents and social posts in the early-warning dashboard.

## Points to know before presenting

- DOSM publishes youth unemployment for Malaysia only, not by state. The Tanya Data demo says so, then shows
  all-ages rates by state and the national youth rate.
- Many article pages on the live mohr.gov.my show rows of "XXXX": their firewall masks a PHP warning and wipes the
  page body. The copy shows the same, because that is what the live site serves.
- Only the home page and key pages are copied. Other links open the live site.
- Keywords for 中文, தமிழ், বাংলা, नेपाली and မြန်မာ, and the translated answers, should be reviewed by native speakers.
- Every page has one "Main demo" button in its banner; each demo runs in 6-10 seconds.
- On load, the site's accessibility plugin writes inline font sizes on every heading and paragraph. On the AI pages
  `app\static\kit\kit.js` removes them once, so the pages keep their own text sizes.

## Layout

- `app\server.py`: FastAPI app; `app\mirror.py` serves the copy and adds the KESUMA AI loader; `app\shell.py`
  wraps AI pages in the site's header, menu and footer.
- `app\features\<module>.py` (API), `app\pages\<page>.html`, `app\static\<module>\` (page JS/CSS),
  `app\static\kit\` (shared UI kit), `app\data\<module>\` (data).
- `crawler\crawl.py site`: refreshes the copy. Keep it slow: the site's firewall blocks bursts for ~20 minutes.
- Tests: `.venv\Scripts\python tools\test_<module>.py http://127.0.0.1:8000` for assistant, complaints, rights,
  career, data, warning. `tools\shot.py` takes screenshots in headless Edge, `tools\review_shots.py` captures every
  page before and after its demo, and `tools\demo_timing.py` times each demo.
