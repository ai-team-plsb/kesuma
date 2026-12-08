# Follow-up: motion for every solution (approved plan)

User request: "add motions to the solutions, use suitable ones, make it feel modern and classy". The user approved
the plan below. FIRST read the section "Motion rules" at the end of `docs/BRIEF.md`, then `app/static/kit/motion.css`
and `app/static/kit/motion.js`. Port 8000 (and 8001, the share link) are the user's servers: do not stop them. Use your
own test port and stop your server when you finish. Work only in your own files (BRIEF "Your files").

Do only the part for YOUR page, using the kit helpers. Keep the demo story, data, API and tests as they are.

## 1. Pembantu Suara (assistant)
- While recording: 5-7 live sound bars driven by the real mic level (getUserMedia + Web Audio AnalyserNode, run next to
  the speech recogniser); if the mic level is not available, a gentle idle wave. Stop and release the mic when
  recording stops.
- Voice-note bubble: its waveform fills left to right while it "plays" (demo), then the transcript appears (as now).
- Messages keep the kit's slide-in (`kai-msg user/bot`).
- Answer: the summary first, then the steps one by one (`KAI.stagger`, gap ~90 ms); the citation card unfolds, then its
  key phrase gets a highlighter sweep (wrap the phrase that states the offence in `<mark>`, animate a background from 0
  to 100% width over ~700 ms); the agency card rises in last.
- Detected-language chip: cross-fade from "Mengesan bahasa..." to the language name.
- "Dengar": small equaliser bars move while the browser is speaking, and stop when it ends.

## 2. Aduan Pintar (complaints)
- Each analysis check gets a drawn tick (`KAI.tick()`) as it completes, one by one.
- Routing: during analysis show 4 agency chips (JTK, JPPM, JKKP, PERKESO); the chosen one lights (filled) and the
  others dim to ~40%, then the agency summary card appears. One lit chip only.
- Urgency badge: one `KAI.highlight` (red for TINGGI, amber for SEDERHANA).
- Form fill: each field gets a green `KAI.highlight(field, "18, 122, 62")` as it fills; the "Diisi oleh AI" count
  goes up with it.
- Documents: rows rise in order; an upload draws a tick and the "n/6 dokumen" count and a small bar update.
- Submit: a short busy state on the button, then the success panel; the reference number uses `KAI.roll`; the
  timeline line fills down to the current step and its dots pop in.

## 3. Semak Hak Saya (rights)
- Questions slide like cards: next = out to the left / in from the right; back = the reverse (~280 ms).
- Option tiles: the selected tick scales in; press feedback.
- Progress bar fills smoothly.
- Result: the verdict rises first, stats count up (`KAI.reveal`), the claim route marks its steps done one by one
  (~180 ms apart, the kit fills the lines), entitlement cards reveal in order. When there is a deadline, add a
  `KAI.ring` that fills to the days left (e.g. "20 hari" of 60) beside the deadline banner.
- PDF button: one `KAI.highlight` at the end of the demo instead of a repeating pulse.

## 4. Career Copilot (career)
- While reading the CV: a small document thumbnail with a scan line sweeping top to bottom (at most 2 passes).
- Skill chips pop in (`KAI.stagger(chips, {from: "scale", gap: 35})`).
- The MASCO code rolls into place (`KAI.roll`; put `data-count="off"` on that stat).
- Job match % as `KAI.ring` rings (85%, 79%, ...).
- Gap chip: one `KAI.highlight`.
- Journey strip: a connector line draws through MyFutureJobs -> JTM -> PTPK -> SIP and the nodes light in order
  (~150 ms apart).
- Course distance bar fills.

## 5. Tanya Data (data)
- "Saya faham" chips come in one by one from the left as the question is understood.
- Chart.js: bars grow from zero with a per-bar delay (e.g. dataIndex * 70 + datasetIndex * 140 ms, easeOutQuart,
  ~900 ms); lines draw left to right; `animation: false` when `KAI.calm()`.
- A new question updates the existing chart (`chart.data = ...; chart.update()`) so it reshapes, unless the chart type
  changes.
- Stats count up; the explanation fades in after the chart settles.

## 6. Amaran Awal (warning)
- Map: states fill to their alert colour in order, least serious first, most serious last (~40 ms apart); the top
  alert's hotspot ripples 3 times, others once or twice, then rest.
- The top alert card slides in from the right beside the map (its sentence typing stays).
- KPI numbers count up; ranking rows rise in order and their score bars fill (scaleX from 0, origin left).
- Trend charts draw when they scroll into view.
- The detail drawer slides in from the right with a fading backdrop.

## Done when
- Your page's motion matches the list above and the BRIEF motion rules.
- `tools\motion_shots.py` frames (desktop and 390 px, slowed) look right; you read them.
- With reduced motion / automation the page shows the final state at once.
- `tools\demo_timing.py --motion <slug>` shows the demo still finishes within ~12 s.
- Your `tools\test_<module>.py` passes against your port.

Report briefly: what moves, demo time with motion, test output tail, motion screenshot paths.
