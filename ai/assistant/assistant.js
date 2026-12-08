/* KESUMA AI assistant: portal chat, voice (browser Web Speech API via KAI), demo and embed mode. */
(function () {
  "use strict";
  const { h, api, LANGS, sleep } = window.KAI;
  const EMBED = !!KAI.embed;
  const $ = (s) => document.querySelector(s);
  const calm = () => (KAI.calm ? KAI.calm() : true);

  const P = {
    mic: "M12 14a3 3 0 0 0 3-3V5a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2Z",
    send: "M2 21 23 12 2 3v7l15 2-15 2v7Z",
    play: "M8 5v14l11-7L8 5Z",
    speaker: "M3 10v4h4l5 5V5L7 10H3Zm11.5 2A4.5 4.5 0 0 0 12 8v8a4.5 4.5 0 0 0 2.5-4Zm2.5-7.5v2.1a6 6 0 0 1 0 10.8v2.1a8 8 0 0 0 0-15Z",
    stop: "M6 6h12v12H6z",
    chat: "M12 3C6.5 3 2 6.6 2 11c0 2.4 1.3 4.6 3.4 6.1L4.6 21l4.2-2.2c1 .3 2.1.4 3.2.4 5.5 0 10-3.6 10-8.1S17.5 3 12 3Z",
  };
  const svg = (p) => { const s = h("span", { class: "as-svg", "aria-hidden": "true" }); s.innerHTML = `<svg viewBox="0 0 24 24"><path d="${p}"/></svg>`; return s; };

  /* Labels inside answers, in the language of the answer. */
  const LBL = {
    ms: { listen: "Dengar", stop: "Henti", complain: "Buat aduan", contact: "Hubungi", cited: "Undang-undang yang dipetik", meaning: "Maksudnya", source: "Sumber", phone: "Telefon", email: "E-mel", web: "Laman web", online: "Aduan dalam talian", nophone: "Nombor telefon belum ada dalam data prototaip. Gunakan laman web.", others: "Soalan lain", novoice: "Peranti ini tiada suara untuk bahasa ini. Pasang pek suara bahasa itu dalam tetapan peranti, atau baca teks.", enlaw: "Teks undang-undang dalam Bahasa Inggeris", detected: "Bahasa dikesan", asat: "setakat", region: "Sabah / Sarawak" },
    en: { listen: "Listen", stop: "Stop", complain: "Make a complaint", contact: "Contact", cited: "Law cited", meaning: "In short", source: "Source", phone: "Phone", email: "Email", web: "Website", online: "Online complaint", nophone: "No phone number in the prototype data yet. Use the website.", others: "Other questions", novoice: "This device has no voice for this language. Install the language's voice pack in device settings, or read the text.", enlaw: "Legal text in English", detected: "Language detected", asat: "as at", region: "Sabah / Sarawak" },
    zh: { listen: "收听", stop: "停止", complain: "提出投诉", contact: "联系", cited: "引用的法律", meaning: "简单来说", source: "来源", phone: "电话", email: "电邮", web: "网站", online: "网上投诉", nophone: "原型数据中暂无电话号码，请使用网站。", others: "其他问题", novoice: "这台设备没有此语言的语音。请在设备设置中安装语音包，或直接阅读文字。", enlaw: "法律原文（英文）", detected: "检测到的语言", asat: "截至", region: "沙巴 / 砂拉越" },
    ta: { listen: "கேளுங்கள்", stop: "நிறுத்து", complain: "புகார் செய்", contact: "தொடர்பு", cited: "மேற்கோள் காட்டிய சட்டம்", meaning: "சுருக்கமாக", source: "ஆதாரம்", phone: "தொலைபேசி", email: "மின்னஞ்சல்", web: "இணையதளம்", online: "இணையவழிப் புகார்", nophone: "முன்மாதிரித் தரவில் தொலைபேசி எண் இன்னும் இல்லை. இணையதளத்தைப் பயன்படுத்துங்கள்.", others: "மற்ற கேள்விகள்", novoice: "இந்தச் சாதனத்தில் இந்த மொழிக்கான குரல் இல்லை. சாதன அமைப்புகளில் அந்த மொழியின் குரல் தொகுப்பை நிறுவுங்கள், அல்லது உரையைப் படியுங்கள்.", enlaw: "சட்ட உரை (ஆங்கிலம்)", detected: "கண்டறிந்த மொழி", asat: "நிலவரம்", region: "சபா / சரவாக்" },
    bn: { listen: "শুনুন", stop: "থামান", complain: "অভিযোগ করুন", contact: "যোগাযোগ", cited: "উদ্ধৃত আইন", meaning: "সংক্ষেপে", source: "সূত্র", phone: "ফোন", email: "ইমেইল", web: "ওয়েবসাইট", online: "অনলাইনে অভিযোগ", nophone: "প্রোটোটাইপের তথ্যে এখনো ফোন নম্বর নেই। ওয়েবসাইট ব্যবহার করুন।", others: "অন্য প্রশ্ন", novoice: "এই ডিভাইসে এই ভাষার কণ্ঠস্বর নেই। ডিভাইসের সেটিংসে ভাষার ভয়েস প্যাক ইনস্টল করুন, বা লেখাটি পড়ুন।", enlaw: "আইনের মূল পাঠ (ইংরেজি)", detected: "শনাক্ত করা ভাষা", asat: "অনুযায়ী", region: "সাবাহ / সারাওয়াক" },
    ne: { listen: "सुन्नुहोस्", stop: "रोक्नुहोस्", complain: "उजुरी गर्नुहोस्", contact: "सम्पर्क", cited: "उद्धृत कानुन", meaning: "छोटकरीमा", source: "स्रोत", phone: "फोन", email: "इमेल", web: "वेबसाइट", online: "अनलाइन उजुरी", nophone: "प्रोटोटाइपको तथ्यांकमा अहिलेसम्म फोन नम्बर छैन। वेबसाइट प्रयोग गर्नुहोस्।", others: "अन्य प्रश्न", novoice: "यो उपकरणमा यो भाषाको आवाज छैन। उपकरणको सेटिङमा भाषाको भ्वाइस प्याक इन्स्टल गर्नुहोस्, वा पाठ पढ्नुहोस्।", enlaw: "कानुनी पाठ (अंग्रेजी)", detected: "पहिचान गरिएको भाषा", asat: "अनुसार", region: "साबा / सारावाक" },
    my: { listen: "နားထောင်ရန်", stop: "ရပ်ရန်", complain: "တိုင်ကြားမည်", contact: "ဆက်သွယ်ရန်", cited: "ကိုးကားထားသော ဥပဒေ", meaning: "အတိုချုပ်", source: "ရင်းမြစ်", phone: "ဖုန်း", email: "အီးမေးလ်", web: "ဝက်ဘ်ဆိုက်", online: "အွန်လိုင်းတိုင်ကြားချက်", nophone: "ပုံစံစမ်းသပ်ဒေတာတွင် ဖုန်းနံပါတ် မရှိသေးပါ။ ဝက်ဘ်ဆိုက်ကို သုံးပါ။", others: "အခြားမေးခွန်းများ", novoice: "ဤစက်တွင် ဤဘာသာစကားအတွက် အသံမရှိပါ။ စက်ဆက်တင်တွင် ထိုဘာသာစကား၏ အသံပက်ကေ့ချ်ကို ထည့်သွင်းပါ၊ သို့မဟုတ် စာကို ဖတ်ပါ။", enlaw: "ဥပဒေစာသား (အင်္ဂလိပ်)", detected: "တွေ့ရှိသောဘာသာစကား", asat: "အရ", region: "ဆာဘာ / ဆာရာဝက်" },
  };
  const L = (lng, k) => (LBL[lng] || LBL.ms)[k];
  const langName = (c) => (LANGS.find((x) => x.code === c) || LANGS[0]).label;

  const state = { lang: "auto", samples: null, demoRun: 0, micHinted: false, started: false };
  const chat = $("#as-chat");
  const input = $("#as-input");

  /* ------------------------------------------------------------ chat helpers */
  const scrollEnd = () => { chat.scrollTop = chat.scrollHeight; };
  // offsetTop is relative to the nearest positioned ancestor, not the chat list, so measure on screen instead
  const scrollToEl = (el) => {
    chat.scrollTop = Math.max(0, chat.scrollTop + el.getBoundingClientRect().top - chat.getBoundingClientRect().top - 10);
  };
  const autosize = (el) => { el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 120) + "px"; };

  function typing() {
    const el = h("div", { class: "kai-msg bot" }, h("span", { class: "kai-typing" }, h("i"), h("i"), h("i")));
    chat.append(el);
    scrollEnd();
    return () => el.remove();
  }

  function waveBars(n = 26) {
    const bars = [];
    for (let i = 0; i < n; i++) bars.push(h("i", { style: `height:${6 + Math.round(20 * Math.abs(Math.sin(i * 1.7 + 0.6) * Math.cos(i * 0.5)))}px` }));
    return bars;
  }

  function playAnim(wave, ms, onEnd) {
    const bars = [...wave.children];
    bars.forEach((b) => b.classList.remove("on"));
    const step = ms / bars.length;
    let i = 0;
    const t = setInterval(() => {
      if (i < bars.length) bars[i++].classList.add("on");
      else { clearInterval(t); onEnd && onEnd(); }
    }, step);
  }

  function voiceNote({ duration, transcript, demo, url }) {
    const wave = h("span", { class: "as-wave" }, waveBars());
    const play = h("button", { class: "as-play", type: "button", "aria-label": "Main nota suara" }, svg(P.play));
    const tr = h("div", { class: "as-transcript" }, transcript || "");
    const [m, s] = String(duration || "0:03").split(":").map(Number);
    const secs = (m || 0) * 60 + (s || 0);
    let audio = null;
    play.addEventListener("click", () => {
      if (url) { audio = audio || new Audio(url); audio.currentTime = 0; audio.play().catch(() => KAI.toast("Audio tidak dapat dimainkan.")); }
      playAnim(wave, Math.max(900, secs * 1000));
    });
    const el = h("div", {}, h("div", { class: "as-vnote" }, play, wave, h("span", { class: "as-vdur" }, duration || "0:03")), tr,
      demo ? h("span", { class: "as-demo-tag" }, "demo: transkrip contoh") : null);
    return { el, tr, wave };
  }

  function startedUI() {
    if (state.started) return;
    state.started = true;
    $("#as-empty")?.remove();
    $("#as-chips").hidden = false;
  }

  function addUser(text, opts = {}) {
    startedUI();
    const vn = opts.voice ? voiceNote(opts.voice) : null;
    const el = h("div", { class: "kai-msg user" }, vn ? vn.el : document.createTextNode(text));
    chat.append(el);
    scrollEnd();
    return { el, vn };
  }

  function addPlain(text) {
    startedUI();
    const el = h("div", { class: "kai-msg bot" }, text);
    chat.append(el);
    scrollEnd();
    return el;
  }

  /* ------------------------------------------------------------ answer rendering */
  const telHref = (p) => "tel:" + p.replace(/[^+\d]/g, "");

  function agencyBlock(a, lng) {
    const rows = [];
    if (a.phone) rows.push(h("span", {}, `${L(lng, "phone")}: `, h("a", { href: telHref(a.phone) }, a.phone)));
    if (a.email) rows.push(h("span", {}, `${L(lng, "email")}: `, h("a", { href: "mailto:" + a.email }, a.email)));
    if (a.url) rows.push(h("span", {}, h("a", { href: a.url, target: "_blank", rel: "noopener" }, a.url.replace(/^https?:\/\//, "").replace(/\/$/, ""))));
    if (a.complaint_url) rows.push(h("span", {}, h("a", { href: a.complaint_url, target: "_blank", rel: "noopener" }, L(lng, "online"))));
    return h("div", { class: "as-agency" }, h("strong", {}, a.short), " · ", a.name,
      h("div", { class: "as-agency-row" }, rows),
      !a.phone && !a.email ? h("div", { class: "kai-small kai-muted" }, L(lng, "nophone")) : null);
  }

  function citeBody(c, lng) {
    let host = c.url;
    try { host = new URL(c.url).host; } catch (_) { /* keep raw */ }
    return [
      h("blockquote", {}, markPhrase(c)),
      c.quote_lang === "en" && lng !== "en" ? h("div", { class: "as-qnote" }, L(lng, "enlaw")) : null,
      c.gist ? h("div", { class: "as-gist" }, h("b", {}, L(lng, "meaning") + ": "), c.gist) : null,
      h("div", { class: "as-qnote" }, `${L(lng, "source")}: `, h("a", { href: c.url, target: "_blank", rel: "noopener" }, host), ` (${L(lng, "asat")} ${c.as_at})`),
    ];
  }
  /* The phrase of the quote that states the offence or the key duty; it gets a highlighter sweep. */
  const KEY = { "pa-12-1-f": "has in his possession any passport", "ea-90b": "threatens, deceives or forces", "ea-91": "fails to pay the wages", "ea-19": "not later than the seventh day", "ira-20": "within sixty days" };
  function markPhrase(c) {
    const p = KEY[c.id], i = p ? c.quote.indexOf(p) : -1;
    if (i < 0) return c.quote;
    return [c.quote.slice(0, i), h("mark", { class: "as-mark" }, p), c.quote.slice(i + p.length)];
  }
  const citeHead = (c) => [h("span", {}, `${c.act} · ${c.section}`), h("br"), h("span", { class: "kai-small kai-muted" }, c.title)];

  function renderBot(res) {
    const lng = res.lang, a = res.answer;
    const box = h("div", { class: "as-bubble" });
    if (res.topic_title && !EMBED) {
      box.append(h("div", { class: "as-meta" }, h("span", { class: "kai-badge info", title: `confidence ${res.confidence}` }, res.topic_title),
        h("span", { class: "as-langchip", "data-final": `${L(lng, "detected")}: ${langName(res.detected_lang)}` }, calm() ? `${L(lng, "detected")}: ${langName(res.detected_lang)}` : "Mengesan bahasa…")));
    }
    box.append(h("p", { class: "as-sum", lang: lng }, a.summary));
    if (a.steps && a.steps.length) box.append(h("ol", { class: "kai-steps", lang: lng }, a.steps.map((s) => h("li", {}, s))));
    if (a.warning) box.append(h("div", { class: "kai-note danger", lang: lng }, a.warning));
    if (res.citations.length) {
      box.append(h("div", { class: "as-sec-title" }, L(lng, "cited")));
      res.citations.forEach((c, i) => {
        if (i === 0) box.append(h("div", { class: "kai-cite" }, h("div", { class: "src" }, citeHead(c)), citeBody(c, lng)));
        else box.append(h("details", { class: "kai-more" }, h("summary", {}, `${c.act} · ${c.section}`), h("div", { class: "kai-cite" }, citeBody(c, lng))));
      });
    }
    if (res.agencies.length) {
      const reg = res.agencies.filter((x) => ["jtksbh", "jtkswk"].includes(x.id));
      const main = res.agencies.filter((x) => !reg.includes(x));
      box.append(h("div", { class: "as-sec-title" }, L(lng, "contact")));
      main.forEach((x) => box.append(agencyBlock(x, lng)));
      if (reg.length) box.append(h("div", { class: "as-agency-other" }, `${L(lng, "region")}: `, reg.map((x, i) => [i ? " · " : "", h("a", { href: x.url, target: "_blank", rel: "noopener" }, x.short)])));
    }
    const speakBtn = h("button", { type: "button", class: "kai-btn small ghost", "data-act": "speak" }, svg(P.speaker), L(lng, "listen"));
    speakBtn.addEventListener("click", () => speakRes(res, box, speakBtn));
    const actions = [speakBtn];
    if (res.handoff_url) actions.push(h("a", { class: "kai-btn small", href: res.handoff_url, target: "_top", "data-act": "complain" }, L(lng, "complain")));
    box.append(h("div", { class: "as-actions" }, actions));
    if (res.followups.length) box.append(h("div", { class: "as-follow" }, h("div", { class: "as-sec-title" }, L(lng, "others")),
      h("div", { class: "kai-scroll-x" }, res.followups.map((f) => h("button", { type: "button", class: "kai-chip", onclick: () => ask(f.label, { topic: f.topic }) }, f.label)))));
    box.append(h("div", { class: "as-disc", lang: lng }, res.disclaimer));
    const el = h("div", { class: "kai-msg bot" + (res.urgent ? " as-urgent" : "") }, box);
    chat.append(el);
    scrollToEl(el);
    animateAnswer(box);
    return { el, box, speakBtn };
  }

  /* Summary first, then the steps one by one, the citation unfolds and its key phrase is highlighted, the agency card rises last. */
  async function animateAnswer(box) {
    if (calm()) return;
    const q = (s) => [...box.querySelectorAll(s)];
    const steps = q(".kai-steps li"), cites = q(".kai-cite"), rest = q(".as-agency, .as-agency-other, .as-actions, .as-follow, .as-disc, .as-sec-title, .kai-more, .kai-note");
    [...steps, ...cites, ...rest].forEach((n) => { n.style.opacity = "0"; });
    const show = (n) => { n.style.opacity = ""; };
    const chip = box.querySelector(".as-langchip");
    if (chip) setTimeout(() => {
      chip.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 140, fill: "forwards" }).onfinish = () => {
        chip.textContent = chip.dataset.final;
        chip.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, fill: "forwards" });
      };
    }, 350);
    box.querySelectorAll(".as-sum").forEach((n) => n.animate([{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], { duration: 280, easing: KAI.EASE }));
    await sleep(200);
    steps.forEach(show);
    await KAI.stagger(steps, { gap: 90, dur: 300 });
    q(".kai-note").forEach(show);
    q(".as-sec-title").filter((n) => !n.closest(".as-follow")).forEach(show);
    for (const c of cites) {
      show(c);
      if (c.closest("details")) continue;
      c.animate([{ clipPath: "inset(0 0 100% 0)", opacity: 0 }, { clipPath: "inset(0 0 0 0)", opacity: 1 }], { duration: 450, easing: KAI.EASE });
      await sleep(450);
      const m = c.querySelector(".as-mark");
      if (m) { m.classList.add("on"); await sleep(700); }
    }
    rest.forEach(show);
    await KAI.stagger(q(".as-agency, .as-agency-other"), { from: "up", gap: 90, dur: 320 });
    KAI.stagger(q(".as-actions, .as-follow, .kai-more, .as-disc"), { from: "up", gap: 60, dur: 260 });
  }

  /* Small equaliser bars: they move while the browser speaks (CSS runs only under .kai-motion). */
  const eqBars = (n = 3) => { const e = h("span", { class: "as-eq-sm", "aria-hidden": "true" }); for (let i = 0; i < n; i++) e.append(h("i")); return e; };

  async function speakRes(res, box, btn) {
    const idle = () => { btn.dataset.on = "0"; btn.replaceChildren(svg(P.speaker), L(res.lang, "listen")); };
    if (btn.dataset.on === "1") { KAI.stopSpeaking(); idle(); return true; }
    KAI.stopSpeaking();
    const ok = await KAI.speak(res.answer.speak_text, res.lang);
    if (!ok) {
      if (!box.querySelector(".as-voice-note")) box.append(h("div", { class: "as-voice-note", lang: res.lang }, L(res.lang, "novoice")));
      KAI.toast(L("ms", "novoice"));
      return false;
    }
    btn.dataset.on = "1";
    btn.replaceChildren(eqBars(), L(res.lang, "stop"));
    const t = setInterval(() => { if (!speechSynthesis.speaking) { clearInterval(t); idle(); } }, 700);
    return true;
  }

  /* ------------------------------------------------------------ asking */
  async function ask(text, o = {}) {
    text = (text || "").trim();
    if (!text) return null;
    const sent = o.noUser ? o.sent : addUser(text, { voice: o.voice });
    const done = typing();
    let res;
    try {
      res = await api("/kesuma/api/assistant/ask", { text, lang: state.lang === "auto" ? undefined : state.lang, topic: o.topic });
    } catch (e) {
      done();
      addPlain("Maaf, ada masalah sambungan. Cuba lagi. (" + e.message + ")");
      return null;
    }
    await sleep(o.delay ?? 300);
    done();
    const out = renderBot(res);
    return { res, sent, ...out };
  }

  /* ------------------------------------------------------------ language, empty state, chips */
  function renderLangSel() {
    const sel = $("#as-langsel");
    sel.replaceChildren(h("option", { value: "auto" }, "Auto (7 bahasa)"), ...LANGS.map((l) => h("option", { value: l.code }, l.label)));
    sel.value = state.lang;
    sel.onchange = () => setLang(sel.value);
  }

  function suggestions() {
    const s = state.samples && state.samples.samples;
    if (!s) return [];
    if (state.lang !== "auto") return s[state.lang].slice(0, 6).map((t) => ({ t, l: state.lang }));
    const pick = [["ms", 0], ["en", 1], ["bn", 0], ["zh", 4], ["ta", 2], ["my", 3]];
    return pick.map(([l, i]) => ({ t: s[l][i], l }));
  }

  function renderEmpty() {
    const box = $("#as-empty");
    if (!box) return;
    const cards = suggestions().map((x) => h("button", { type: "button", class: "as-sug", lang: x.l, onclick: () => ask(x.t) },
      h("span", { class: "as-tag" }, LANGS.find((l) => l.code === x.l).short), x.t));
    box.querySelector(".as-cards").replaceChildren(...cards);
  }

  function buildEmpty() {
    const ic = h("span", { class: "as-empty-ic" }, svg(P.chat));
    const box = h("div", { class: "as-empty", id: "as-empty" }, ic, h("h3", {}, "Tanya tentang hak pekerja"),
      h("p", { class: "as-langs-line" }, LANGS.map((l) => l.label).join(" · ")), h("div", { class: "as-cards" }));
    chat.append(box);
    renderEmpty();
  }

  function renderChips() {
    const s = state.samples && state.samples.samples;
    if (!s) return;
    const list = state.lang === "auto" ? LANGS.map((l) => ({ t: s[l.code][0], l: l.code })) : s[state.lang].map((t) => ({ t, l: state.lang }));
    $("#as-chips").replaceChildren(...list.map((x) => h("button", { type: "button", class: "kai-chip", lang: x.l, onclick: () => ask(x.t) }, x.t)));
  }

  function setLang(code) {
    state.lang = code;
    $("#as-langsel").value = code;
    renderEmpty();
    renderChips();
  }

  /* ------------------------------------------------------------ voice: tap mic to record, tap again to send */
  const fmt = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  const micLang = () => {
    if (state.lang !== "auto") return state.lang;
    if (!state.micHinted) { state.micHinted = true; KAI.toast("Mikrofon guna Bahasa Melayu. Pilih bahasa anda di atas jika berbeza."); }
    return "ms";
  };
  const rec = { on: false, t0: 0, stop: null, text: "", mr: null, chunks: [], stream: null, timer: null, errored: false };

  /* Live sound bars from the real mic level (Web Audio analyser). Without the level, a gentle idle wave (CSS) shows. */
  const levels = { ctx: null, raf: 0 };
  function levelsStart(stream) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC || calm()) return;
    try {
      levels.ctx = new AC();
      const an = levels.ctx.createAnalyser();
      an.fftSize = 128;
      levels.ctx.createMediaStreamSource(stream).connect(an);
      const data = new Uint8Array(an.frequencyBinCount), bars = [...document.querySelectorAll("#as-bars i")];
      $("#as-bars").classList.add("live");
      const frame = () => {
        an.getByteFrequencyData(data);
        bars.forEach((b, i) => { b.style.transform = `scaleY(${(0.18 + (data[2 + i * 3] / 255) * 0.95).toFixed(2)})`; });
        levels.raf = requestAnimationFrame(frame);
      };
      frame();
    } catch (_) { /* idle wave stays */ }
  }
  function levelsStop() {
    cancelAnimationFrame(levels.raf);
    if (levels.ctx) { levels.ctx.close().catch(() => {}); levels.ctx = null; }
    const b = $("#as-bars");
    if (b) { b.classList.remove("live"); b.querySelectorAll("i").forEach((i) => { i.style.transform = ""; }); }
  }

  async function audioStart() {
    if (!navigator.mediaDevices || !window.MediaRecorder) return;
    rec.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (!rec.on) { rec.stream.getTracks().forEach((t) => t.stop()); return; }
    levelsStart(rec.stream);
    rec.chunks = [];
    rec.mr = new MediaRecorder(rec.stream);
    rec.mr.ondataavailable = (e) => e.data.size && rec.chunks.push(e.data);
    rec.mr.start();
  }
  function audioStop() {
    return new Promise((res) => {
      const done = () => { levelsStop(); if (rec.stream) rec.stream.getTracks().forEach((t) => t.stop()); rec.stream = null; res(rec.chunks.length ? URL.createObjectURL(new Blob(rec.chunks, { type: "audio/webm" })) : null); };
      if (rec.mr && rec.mr.state !== "inactive") { rec.mr.onstop = done; rec.mr.stop(); } else done();
    });
  }

  function recUI(on) {
    const btn = $("#as-mic");
    btn.classList.toggle("recording", on);
    btn.setAttribute("aria-label", on ? "Hantar nota suara" : "Rakam suara");
    $("#as-rec").hidden = !on;
    input.placeholder = on ? "Cakap sekarang…" : "Taip soalan anda…";
    clearInterval(rec.timer);
    if (!on) levelsStop();
    if (on) rec.timer = setInterval(() => { $("#as-rec-t").textContent = `Merakam ${fmt(Math.round((Date.now() - rec.t0) / 1000))}`; }, 300);
  }

  function noSpeech(msg) {
    const hint = $("#as-hint");
    hint.textContent = msg;
    hint.classList.add("warn");
    KAI.toast(msg);
  }

  function toggleRec() {
    if (rec.on) { if (rec.stop) rec.stop(); return; }
    KAI.stopSpeaking();
    rec.on = true; rec.t0 = Date.now(); rec.text = ""; rec.errored = false;
    input.value = "";
    $("#as-rec-t").textContent = "Merakam 0:00";
    recUI(true);
    audioStart().catch(() => { /* no raw audio permission: transcript still works */ });
    rec.stop = KAI.listen({
      lang: micLang(),
      onText: (t) => { rec.text = t; input.value = t; autosize(input); },
      onEnd: async (t) => {
        const secs = Math.max(1, Math.round((Date.now() - rec.t0) / 1000));
        const text = (t || rec.text || "").trim();
        rec.on = false; recUI(false); input.value = ""; autosize(input);
        const url = await audioStop();
        if (!text) { if (!rec.errored) KAI.toast("Tiada suara dikesan. Cuba lagi dan cakap dekat dengan mikrofon."); return; }
        const sent = addUser("", { voice: { duration: fmt(secs), transcript: text, url } });
        ask(text, { noUser: true, sent });
      },
      onError: (m) => { rec.errored = true; noSpeech(m); },
    });
    if (!rec.stop) { rec.on = false; recUI(false); audioStop(); }
  }

  /* ------------------------------------------------------------ wiring */
  function wire() {
    $("#as-mic").append(svg(P.mic));
    $("#as-send").append(svg(P.send));
    const send = () => { const t = input.value.trim(); if (!t) return; input.value = ""; autosize(input); ask(t); };
    $("#as-send").onclick = send;
    input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
    input.addEventListener("input", () => autosize(input));
    $("#as-mic").onclick = toggleRec;
  }

  /* ------------------------------------------------------------ demo (portal chat, Bengali voice note) */
  async function typeText(el, s, speed = 38) {
    el.textContent = "";
    for (const ch of s) { el.textContent += ch; await sleep(speed); }
  }

  async function runDemo() {
    if (EMBED) return;
    const id = ++state.demoRun;
    const alive = () => id === state.demoRun;
    const info = (state.samples && state.samples.demo) || { lang: "bn", text: "আমার মালিক আমার পাসপোর্ট আটকে রেখেছে।", duration: "0:05" };
    KAI.stopSpeaking();
    chat.replaceChildren();
    state.started = false;
    $("#as-chips").hidden = true;
    buildEmpty();
    setLang(info.lang);
    const bar = KAI.demoBar($("#as-demoslot"), 5);
    KAI.scrollTo($(".as-card"));
    bar.step(1, "Pekerja asing menghantar nota suara dalam Bengali");
    await sleep(900); if (!alive()) return;
    const sent = addUser("", { voice: { duration: info.duration, transcript: "", demo: true } });
    await sleep(500); if (!alive()) return;
    bar.step(2, "Nota suara dimainkan dan ditranskripsi");
    await new Promise((r) => playAnim(sent.vn.wave, 1500, r)); if (!alive()) return;
    await typeText(sent.vn.tr, info.text, 36); if (!alive()) return;
    await sleep(500); if (!alive()) return;
    bar.step(3, "Mengenal bahasa dan mencari topik");
    const out = await ask(info.text, { noUser: true, sent, delay: 900 });
    if (!alive() || !out) return;
    bar.step(4, "Jawapan Bengali, langkah, JTKSM dan petikan Akta");
    await sleep(1200); if (!alive()) return;
    bar.step(5, "Jawapan dibacakan");
    const ok = await KAI.speak(out.res.answer.speak_text, out.res.lang);
    if (!ok && !out.box.querySelector(".as-voice-note")) out.box.append(h("div", { class: "as-voice-note", lang: out.res.lang }, L(out.res.lang, "novoice")));
    if (!alive()) return;
    bar.done(ok ? "Demo selesai. Jawapan dibacakan dalam Bengali." : "Demo selesai. Peranti ini tiada suara Bengali, jadi jawapan hanya dipaparkan.");
    document.body.dataset.demo = "done";
  }

  async function loadSources() {
    const ul = $("#as-sources");
    if (!ul) return;
    try {
      const d = await api("/kesuma/api/assistant/sources");
      ul.replaceChildren(...d.sources.map((s) => h("li", {}, h("a", { href: s.url, target: "_blank", rel: "noopener" }, `${s.name_ms} (${s.no})`),
        h("div", { class: "kai-muted" }, `Teks setakat ${s.as_at}. Seksyen: ${s.sections.join(", ")}`))));
    } catch (e) { ul.replaceChildren(h("li", { class: "kai-muted" }, "Tidak dapat memuatkan senarai sumber.")); }
  }

  /* ------------------------------------------------------------ init */
  async function init() {
    wire();
    renderLangSel();
    buildEmpty();
    try { state.samples = await api("/kesuma/api/assistant/samples"); } catch (_) { /* suggestions stay empty */ }
    renderEmpty();
    renderChips();
    if (!EMBED) { loadSources(); KAI.heroDemo(runDemo, "Main demo"); }
    if (!(window.SpeechRecognition || window.webkitSpeechRecognition)) {
      const hint = $("#as-hint"); hint.textContent = "Pengecaman suara tidak disokong oleh pelayar ini. Taip soalan anda, atau gunakan Microsoft Edge / Google Chrome."; hint.classList.add("warn");
    }
    document.body.dataset.assistant = "ready";
    if (KAI.demo && !EMBED) runDemo();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();

