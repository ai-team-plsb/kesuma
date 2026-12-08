# Follow-up: career (/kesuma-ai/kerjaya), UI/UX v2

User request for all solutions: "improve the UI/UX".

FIRST read the section "UI/UX v2 rules" at the end of `docs/BRIEF.md` and the updated `app/static/kit/kit.css` and
`kit.js` (new: heroDemo, demoBar, kai-stats, kai-more, kai-drop, kai-scroll-x, a switcher bar under the hero, sans
headings). Port 8000 is the user's demo server: do not stop it. Use your port 8104 and stop your server when you finish.

My review (screenshots in `data/shots/review/kerjaya_*`): the result page is about 6,600 px tall and the audience gets
lost. The six profile cards stretch to the height of the longest one (the job-title list), there are four big course
cards, and the sources block is long. Fix:

1. Upload card: a `kai-drop` drop zone with an icon (no raw file input), sample CV chips, one primary "Analisis CV"
   button. Replace "Main semula demo" with `KAI.heroDemo`; use `KAI.demoBar` for the "reading your CV" steps and
   collapse the step list when done.
2. Result order: (a) a summary card: MASCO code + title, "3 kerja sepadan", "Jurang: Pengaturcaraan PLC", "Kursus
   terdekat: ADTEC JTM Batu Pahat, 4 Jan 2027" as `kai-stats` (values from the API); (b) the agency journey strip
   MyFutureJobs -> JTM -> PTPK -> SIP as the visual centre, right under it; (c) the 3 job cards; (d) the skills gap;
   (e) the top 2 courses with "Lihat 2 lagi" in a `kai-more`; (f) "Apa yang kami baca daripada CV" as one compact
   profile row (equal small fact tiles; job titles and skills as chips; show 8 skills then "lihat semua"); (g) sources
   in a closed `kai-more`.
3. Course and job cards: shorter text (3 lines max) with details in `kai-more plain`; keep the "Data contoh" and
   synthetic-date labels.
4. Mobile 390 px: single column, no overflow, 44 px tap targets.
5. Keep the data, matching, API and sources. Update `tools/test_career.py` for the new UI, run it, and check
   screenshots at 1280x800 and 390 px (start and end of demo). Aim for a result page under ~3,000 px at 1280 wide.
   Fix what looks wrong.

Report briefly: what changed, test output tail, screenshot paths.
