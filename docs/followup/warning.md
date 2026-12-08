# Follow-up: warning (/kesuma-ai/amaran-awal), UI/UX v2

User request for all solutions: "improve the UI/UX".

FIRST read the section "UI/UX v2 rules" at the end of `docs/BRIEF.md` and the updated `app/static/kit/kit.css` and
`kit.js` (new: heroDemo, demoBar, kai-stats, kai-more, kai-scroll-x, a switcher bar under the hero, sans headings).
Port 8000 is the user's demo server: do not stop it. Use your port 8106 and stop your server when you finish. Another
worker's test may write `data/runtime/complaints.jsonl` at the same time; if your runtime-merge check flakes, re-run
once.

My review (screenshots in `data/shots/review/amaran-awal_*`): the demo moment is "a map of Malaysia lights up", but the
map is small inside its panel with lots of white space; the KPI strip is 6 cards plus an odd second row of 2; the
ranking shows 15 dense rows with long reasons; text is small for a projector. Fix:

1. Make the map the hero of the page: larger (about 60% width on desktop, at least ~420 px tall, the map filling the
   panel), hotspot labels for alerting states and a clear legend; the top alert pinned beside or over the map
   (severity, the sentence, counts, indicator chips, "Lihat butiran" opens the drawer).
2. KPI strip: one row of 6 equal `kai-stats` on desktop (2 columns on phones); merge or drop the extra two.
3. Alert feed: shorter cards (sentence + counts + chips); the top alert visually distinct.
4. Ranking: show the top 5 per agency with "Lihat semua (n)"; each row: rank, workplace, score bar, a one-line reason
   summary, "Lihat sebab" (`kai-more plain`) for the full points, and a smaller action button.
5. Trend charts: three in a row with clear titles and readable axis labels; one column on phones.
6. Base text 15-16 px; avoid 12 px text except tiny labels. Use `KAI.heroDemo` for the demo button (remove other replay
   buttons) and `KAI.demoBar` during the demo; scroll to the map, then the alert, then the ranking with `KAI.scrollTo`.
7. Mobile 390 px: no overflow, 44 px tap targets. Keep the analytics, data, labels ("Data sintetik untuk demo",
   "Dalaman") and API. Update `tools/test_warning.py` for the new UI, run it, and check screenshots at 1280x800 and
   390 px (start and end of demo). Fix what looks wrong.

Report briefly: what changed, test output tail, screenshot paths.
