# Follow-up: rights (/kesuma-ai/semak-hak), UI/UX v2

User request for all solutions: "improve the UI/UX".

FIRST read the section "UI/UX v2 rules" at the end of `docs/BRIEF.md` and the updated `app/static/kit/kit.css` and
`kit.js` (new: heroDemo, demoBar, kai-stepper, kai-stats, kai-more, kai-scroll-x, a switcher bar under the hero, sans
headings). Port 8000 is the user's demo server: do not stop it. Use your port 8103 and stop your server when you finish.

My review (screenshots in `data/shots/review/semak-hak_*`): the questions are fine; the result is a wall of dense
paragraphs in eight cards and the actions sit at the bottom. Fix:

1. Questions: show "Soalan 2 daripada 5" with the progress bar; bigger option tiles with a simple icon and a clear
   selected state; on desktop a side note of what the user will get (3 short bullets). Replace "Main semula demo" with
   `KAI.heroDemo`; use `KAI.demoBar` during the demo.
2. Result: lead with a headline card: the verdict sentence in large type (e.g. "Anda dilindungi Akta Pekerja Gig
   2025"), 3-4 `kai-stats` key numbers from the answer (e.g. 1.25% potongan PERKESO, 7 hari bayaran, 30 hari aduan
   dalaman, 14 hari rayuan; for employees: OT rate RM/jam, leave days, days left in the 60-day window), and the main
   actions right there: "Muat turun PDF" (primary), "Buat aduan", "Mula semula".
3. Each entitlement card: title, status badge, one or two plain sentences, the key number; the full text and legal
   basis inside "Lihat butiran" (`kai-more plain`). No paragraph over 3 lines.
4. Show the gig filing route as a `kai-stepper` or timeline: Aduan dalaman (30 hari) -> Pendamai JPPM -> Tribunal
   Pekerja Gig -> Award (30 hari) -> Rayuan (14 hari), using your verified facts. Same idea for the employee dismissal
   route (representation to JPPM within 60 days).
5. Contacts as compact cards with tel:/mailto: links. Keep the bottom action row too.
6. Mobile 390 px: single column, no overflow, 44 px tap targets.
7. The PDF stays one page; keep the rules, sources and API. Update `tools/test_rights.py` for the new UI, run it, and
   check screenshots at 1280x800 and 390 px (start, end of demo) and the PDF render. Fix what looks wrong.

Report briefly: what changed, test output tail, screenshot paths.
