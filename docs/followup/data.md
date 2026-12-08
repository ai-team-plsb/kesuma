# Follow-up: data (/kesuma-ai/tanya-data), UI/UX v2

User request for all solutions: "improve the UI/UX".

FIRST read the section "UI/UX v2 rules" at the end of `docs/BRIEF.md` and the updated `app/static/kit/kit.css` and
`kit.js` (new: heroDemo, demoBar, kai-stats, kai-more, kai-scroll-x, a switcher bar under the hero, sans headings).
Port 8000 is the user's demo server: do not stop it. Use your port 8105 and stop your server when you finish.

My review (screenshots in `data/shots/review/tanya-data_*`): the page works; make it read like a polished analytics
answer. Fix:

1. Question box like a search bar: large input, mic inside it on the right, the "Tanya" primary button; the
   voice-language select small. A "Cuba tanya" label with 5-6 suggestion chips in a `kai-scroll-x` row (the rest
   behind "Lagi soalan" in a `kai-more plain`). Use `KAI.heroDemo` for the demo button and `KAI.demoBar` during the
   demo (typing, understanding, chart).
2. Answer: a chart title and subtitle above the chart (metric, places, years, unit, e.g. "Kadar pengangguran (semua
   umur), Sabah dan Selangor, 2022-2025 (%)"), then a `kai-stats` row of key numbers computed from the returned data
   (e.g. Sabah 2025, Selangor 2025, the difference in percentage points; for trends the first vs last value and the
   change).
3. Keep the honest fallback note as `kai-note warn`, placed above the chart so it is read first.
4. Explanation card: the two sentences, then small actions under it: "Lihat jadual", "Muat turun CSV", "Dengar". The
   sources line goes under the chart in a smaller muted style.
5. Mobile 390 px: single column, no overflow, chart readable, 44 px tap targets.
6. Keep the parser, data and API. Update `tools/test_data.py` for the new UI (and assert every number in the new stats
   exists in the data), run it, and check screenshots at 1280x800 and 390 px (start and end of demo). Fix what looks
   wrong.

Report briefly: what changed, test output tail, screenshot paths.
