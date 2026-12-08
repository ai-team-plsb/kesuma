# Follow-up: assistant (/kesuma-ai/pembantu), UI/UX v2

User request: "remove the whatsapp for voice assistant, just remain portal. then for overall solutions, improve the UI/UX".

FIRST read the section "UI/UX v2 rules" at the end of `docs/BRIEF.md` and the updated `app/static/kit/kit.css` and
`kit.js` (new: heroDemo, demoBar, kai-stats, kai-more, kai-scroll-x, a switcher bar under the hero, sans headings).
Port 8000 is the user's demo server: do not stop it. Use your port 8101 and stop your server when you finish.

My review (screenshots in `data/shots/review/pembantu_*`). Fix all of these:

1. Remove WhatsApp completely: the Portal/WhatsApp toggle, the phone simulator, its CSS/JS, the `view=` parameter and
   every "WhatsApp" mention on the page (the hero says "Di portal dan WhatsApp"). The demo (`?demo=1` and the hero
   "Main demo" button from `KAI.heroDemo`) runs in the portal chat: Bengali selected, a voice-note bubble (play icon,
   duration, small label "demo: transkrip contoh") whose transcript appears, then the Bengali answer with steps, the
   JTKSM contact card (phone and email are now in agencies.json: show tel:/mailto: links) and the Passports Act 1966
   s.12(1)(f) citation; speak it if a Bengali voice exists. Use `KAI.demoBar` for the steps. Remove the old toolbar
   demo buttons.
2. Make the chat the centre of the page: the chat panel takes the main column (about 2/3 width on desktop), is tall
   (min ~560 px), the message list scrolls inside the panel and the composer is pinned at the bottom of the panel. The
   chat header holds the title and a compact language picker (Auto + 7; a select or segmented control). At 390 px it
   must not overflow: today the chip row is cut off.
3. Bug: the sample chips overlap the composer (Bengali/Tamil chip text draws over the input row on desktop and
   mobile). Replace the welcome bubble (long multi-script greeting with oddly coloured words) with a clean empty state
   inside the chat: icon, "Tanya tentang hak pekerja", the 7 language names, and 4-6 suggestion cards (each with its
   language tag) that send on click. After the first message, show suggestions only as a `kai-scroll-x` chip row
   above the composer.
4. Composer: one text input (16 px font), one mic button and send. Merge "mic" and "Nota suara": tap mic = start
   recording (button turns red with a timer and live transcript in the input), tap again = send as a voice-note
   bubble with its transcript. One short hint line under the composer. Keep a clear message when speech is not
   supported.
5. Answer bubble: bold one-line summary first, numbered steps, warning as `kai-note danger`, then the citation card
   (Act + section header; verbatim quote and gist inside; the first citation open, others in `kai-more`), then a
   compact agency card (name, phone, email, website), then an action row: "Dengar" and "Buat aduan" (ghost/primary,
   same size). Follow-up chips last.
6. Right column: "Cara ia berfungsi" as a compact card (4 short steps). Put "Sumber undang-undang" (the long list of
   Acts) inside a closed `kai-more`. On phones the right column goes below the chat.
7. Embed mode (`?embed=1`, the 410x640 panel on every site page): same chat, compact header with the language select,
   no right column, no hero; it must look clean at 410x640.
8. Update `tools/test_assistant.py` for the new UI (no WhatsApp; the demo runs in the portal), run it against your
   port, and check screenshots at 1280x800 and 390 px (start state, end of demo) plus the 410x640 embed. Fix what
   looks wrong.

Report briefly: what changed, test output tail, screenshot paths.
