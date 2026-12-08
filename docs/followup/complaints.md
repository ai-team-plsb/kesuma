# Follow-up: complaints (/kesuma-ai/aduan), UI/UX v2

User request for all solutions: "improve the UI/UX".

FIRST read the section "UI/UX v2 rules" at the end of `docs/BRIEF.md` and the updated `app/static/kit/kit.css` and
`kit.js` (new: heroDemo, demoBar, kai-stepper, kai-stats, kai-more, kai-drop, kai-scroll-x, a switcher bar under the
hero, sans headings). Port 8000 is the user's demo server: do not stop it. Use your port 8102 and stop your server when
you finish. Another worker's test may touch `data/runtime/complaints.jsonl` at the same time; if a runtime check
flakes, re-run once, and leave the file without your test lines at the end.

My review (screenshots in `data/shots/review/aduan_*`): the page is very long and the story gets lost (agency card,
facts, 6 upload rows, summary, steps, a long form, then the reference number far down in the right column). Fix:

1. Add a `kai-stepper` at the top of the working area: 1 Ceritakan, 2 Semak & lengkapkan, 3 Hantar & jejak. Keep it
   in sync with the flow.
2. Step 1 card: big textarea, a clear mic button with a label ("Cakap"), compact language select, one primary
   "Analisis" button; example chips in a `kai-scroll-x` row. Remove the separate "Main semula demo" button; use
   `KAI.heroDemo` instead and `KAI.demoBar` for the demo steps.
3. Step 2 starts with one result summary card: agency (name + short reason), urgency badge with the top reason,
   category, and key facts as `kai-stats` (e.g. "3 bulan" gaji tertunggak, majikan tidak menjawab). Agency contact
   details and sources go in a `kai-more`.
4. Then two columns: left = the SISPAA preview, grouped (Aduan / Butiran peribadi), with a legend chip "Diisi oleh AI"
   (green fill style) and the fields the user must complete marked "Perlu diisi"; selects full width (the Agensi
   select is truncated to "Kementerian Sumber M"). Right = the documents checklist with `kai-drop` style upload
   buttons (no raw "Choose File / No file chosen") and a "0/6 dokumen" count; then the plain summary and next steps
   (next steps in a `kai-more`). The submit button must look enabled and primary when the form is ready.
5. Step 3: after submit, show a success panel at the top of the working area (replace the step 2 view, or put it
   above and collapse step 2): big reference number with a copy button, agency, urgency, the simulated timeline
   (`kai-timeline`) and the status lookup. Scroll to it with `KAI.scrollTo`.
6. Mobile 390 px: single column, no overflow, 44 px tap targets.
7. Keep the API, rules, sources and labels. Update `tools/test_complaints.py` for the new UI, run it, and check
   screenshots at 1280x800 and 390 px (start state and end of demo). Fix what looks wrong.

Report briefly: what changed, test output tail, screenshot paths.
