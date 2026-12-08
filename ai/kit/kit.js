/* KESUMA AI shared helpers: DOM, API calls, language, speech (browser Web Speech API). */
(function () {
  "use strict";

  const LANGS = [
    { code: "ms", label: "Bahasa Melayu", short: "BM", speech: ["ms-MY"] },
    { code: "en", label: "English", short: "EN", speech: ["en-GB", "en-US"] },
    { code: "zh", label: "中文", short: "中文", speech: ["zh-CN", "cmn-Hans-CN"] },
    { code: "ta", label: "தமிழ்", short: "தமிழ்", speech: ["ta-MY", "ta-IN"] },
    { code: "bn", label: "বাংলা", short: "বাংলা", speech: ["bn-BD", "bn-IN"] },
    { code: "ne", label: "नेपाली", short: "नेपाली", speech: ["ne-NP"] },
    { code: "my", label: "မြန်မာ", short: "မြန်မာ", speech: ["my-MM"] },
  ];

  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "html") el.innerHTML = v;
      else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    for (const c of children.flat()) {
      if (c == null || c === false) continue;
      el.append(c instanceof Node ? c : document.createTextNode(String(c)));
    }
    return el;
  }

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function api(url, data, opts = {}) {
    const init = data === undefined ? { method: "GET" } : data instanceof FormData
      ? { method: "POST", body: data }
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
    const r = await fetch(url, { ...init, ...opts });
    const body = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(body.error || body.detail || `HTTP ${r.status}`);
    return body;
  }

  function detectLang(t) {
    t = String(t || "");
    if (/[\u0980-\u09FF]/.test(t)) return "bn";
    if (/[\u0B80-\u0BFF]/.test(t)) return "ta";
    if (/[\u1000-\u109F]/.test(t)) return "my";
    if (/[\u0900-\u097F]/.test(t)) return "ne";
    if (/[\u3400-\u9FFF]/.test(t)) return "zh";
    const w = t.toLowerCase().match(/[a-z]+/g) || [];
    const ms = /^(saya|tak|tidak|gaji|majikan|kerja|bulan|dah|sudah|belum|ada|nak|apa|bagaimana|macam|mana|boleh|dan|yang|untuk|dengan|ini|itu|kami|kena|cuti|hari|bayar|pekerja|tolong|bila|kenapa)$/;
    const en = /^(my|the|is|are|not|salary|employer|work|months|have|has|what|how|can|and|for|with|this|that|we|leave|day|pay|worker|please|when|why|boss|holding)$/;
    let a = 0, b = 0;
    for (const x of w) { if (ms.test(x)) a++; if (en.test(x)) b++; }
    return b > a ? "en" : "ms";
  }

  function lang(code) { return LANGS.find((l) => l.code === code) || LANGS[0]; }

  /* Speech to text with the browser's own recogniser (Edge/Chrome). Returns a stop() function or null. */
  function listen({ lang: code = "ms", onText, onEnd, onError }) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { onError && onError("Pengecaman suara tidak disokong oleh pelayar ini. Gunakan Microsoft Edge atau Google Chrome."); return null; }
    const tags = lang(code).speech;
    let i = 0, finalText = "", rec;
    const start = () => {
      const me = rec = new SR();
      me.lang = tags[i];
      me.interimResults = true;
      me.continuous = true;
      me.onresult = (ev) => {
        let interim = "";
        for (let k = ev.resultIndex; k < ev.results.length; k++) {
          const r = ev.results[k];
          if (r.isFinal) finalText += r[0].transcript + " "; else interim += r[0].transcript;
        }
        onText && onText((finalText + interim).trim(), false);
      };
      me.onerror = (ev) => {
        if (ev.error === "language-not-supported" && i + 1 < tags.length) { i++; start(); return; }
        if (ev.error !== "aborted" && ev.error !== "no-speech") onError && onError(`Ralat suara: ${ev.error}`);
      };
      me.onend = () => {
        if (me !== rec) return; // replaced by a fallback language
        onText && onText(finalText.trim(), true);
        onEnd && onEnd(finalText.trim());
      };
      me.start();
    };
    start();
    return () => { try { rec.stop(); } catch (_) { /* already stopped */ } };
  }

  /* Text to speech. Picks the best installed voice for the language; returns false when none exists. */
  function voicesReady() {
    return new Promise((res) => {
      const v = speechSynthesis.getVoices();
      if (v.length) return res(v);
      speechSynthesis.onvoiceschanged = () => res(speechSynthesis.getVoices());
      setTimeout(() => res(speechSynthesis.getVoices()), 1500);
    });
  }
  async function speak(text, code = "ms") {
    if (!("speechSynthesis" in window)) return false;
    const voices = await voicesReady();
    const tags = lang(code).speech.map((t) => t.toLowerCase());
    const pref = code.toLowerCase();
    const cands = voices.filter((v) => tags.includes(v.lang.toLowerCase()) || v.lang.toLowerCase().startsWith(pref + "-") || v.lang.toLowerCase() === pref);
    if (!cands.length) return false;
    cands.sort((a, b) => score(b) - score(a));
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = cands[0];
    u.lang = cands[0].lang;
    u.rate = 1;
    speechSynthesis.speak(u);
    return true;
    function score(v) { return (/natural|online/i.test(v.name) ? 2 : 0) + (/google/i.test(v.name) ? 1 : 0); }
  }
  function stopSpeaking() { if ("speechSynthesis" in window) speechSynthesis.cancel(); }

  function toast(msg, ms = 3200) {
    const el = h("div", { class: "kai-toast", role: "status" }, msg);
    document.body.append(el);
    setTimeout(() => el.remove(), ms);
  }

  /* Type text into a field character by character (used to show the AI "filling" a form). */
  function typeInto(el, value, speed = 12) {
    return new Promise((res) => {
      el.classList.remove("filled");
      if (el.tagName === "SELECT") { el.value = value; el.classList.add("filled"); return res(); }
      el.value = "";
      const s = String(value ?? "");
      let i = 0;
      const step = () => {
        el.value = s.slice(0, i += Math.max(1, Math.round(s.length / 60)));
        if (i < s.length) setTimeout(step, speed); else { el.value = s; el.classList.add("filled"); res(); }
      };
      step();
    });
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  /* Smooth scroll; CSS scroll-margin-top keeps the target clear of the site's sticky menu. */
  function scrollTo(el) {
    if (el) el.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  }

  /* "Main demo" button in the page hero. Returns the button. */
  function heroDemo(run, label = "Main demo") {
    const wrap = document.querySelector(".kai-hero .kai-wrap");
    if (!wrap) return null;
    let bar = wrap.querySelector(".kai-hero-actions");
    if (!bar) { bar = h("div", { class: "kai-hero-actions" }); wrap.append(bar); }
    const btn = h("button", { type: "button", class: "kai-btn kai-demo-btn" });
    btn.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M8 5v14l11-7z"/></svg>${esc(label)}`;
    btn.addEventListener("click", () => run());
    bar.append(btn);
    return btn;
  }

  /* Demo progress strip: bar = KAI.demoBar(parentEl, totalSteps); bar.step(n, text); bar.done(text). */
  function demoBar(parent, total) {
    parent.querySelector(":scope > .kai-demo-bar")?.remove();
    const el = h("div", { class: "kai-demo-bar", role: "status", "aria-live": "polite" },
      h("span", { class: "lbl" }, "Demo"), h("span", { class: "txt" }, "Bermula..."), h("span", { class: "bar" }, h("i")));
    parent.prepend(el);
    const txt = el.querySelector(".txt"), fill = el.querySelector(".bar i");
    return {
      el,
      step(n, text) { txt.textContent = `Langkah ${n}/${total}: ${text}`; fill.style.width = `${Math.round((n - 1) / total * 100)}%`; },
      done(text = "Demo selesai.") { el.classList.add("done"); txt.textContent = text; fill.style.width = "100%"; },
      remove() { el.remove(); },
    };
  }

  /* Switcher between the six solutions, under the hero of every KESUMA AI page. */
  const SOLUTIONS = [
    ["/kesuma/kesuma-ai/pembantu", "Pembantu Suara"], ["/kesuma/kesuma-ai/aduan", "Aduan Pintar"], ["/kesuma/kesuma-ai/semak-hak", "Semak Hak Saya"],
    ["/kesuma/kesuma-ai/kerjaya", "Career Copilot"], ["/kesuma/kesuma-ai/tanya-data", "Tanya Data"], ["/kesuma/kesuma-ai/amaran-awal", "Amaran Awal"],
  ];
  function addSwitcher() {
    const hero = document.querySelector(".kai-hero");
    if (!hero || document.querySelector(".kai-switcher")) return;
    const here = location.pathname.replace(/\/$/, "");
    const nav = h("nav", { class: "kai-switcher", "aria-label": "Penyelesaian KESUMA AI" }, h("div", { class: "kai-wrap" },
      h("a", { href: "/kesuma/kesuma-ai", class: here === "/kesuma/kesuma-ai" ? "on" : null }, h("span", { class: "n" }, "\u2302"), "Semua"),
      SOLUTIONS.map(([u, t], i) => h("a", { href: u, class: here === u ? "on" : null, "aria-current": here === u ? "page" : null },
        h("span", { class: "n" }, i + 1), t))));
    hero.after(nav);
    const row = nav.firstChild, on = row.querySelector(".on");
    if (on) row.scrollLeft = on.offsetLeft - row.clientWidth / 2 + on.clientWidth / 2;
  }

  /* The site's accessibility plugin writes inline font-size (100%, h2 206%, ...) on every body, header, a, p, div,
     h1-h6 and li when a page loads. Inside the AI pages that overrides the kit's sizes, so undo it there once.
     A later click on the plugin's text-size buttons still applies its sizes. */
  function undoPluginSizes() {
    const root = document.querySelector(".kai-main, .kai-bare");
    if (!root) return;
    const clean = (el) => {
      const s = el.getAttribute && el.getAttribute("style");
      if (!s || !/font-size:\s*[\d.]+%/.test(s)) return;
      const v = s.replace(/;?\s*font-size:\s*[\d.]+%/g, "").replace(/^[;\s]+/, "");
      if (v) el.setAttribute("style", v); else el.removeAttribute("style");
    };
    clean(root);
    root.querySelectorAll("*").forEach(clean);
    const mo = new MutationObserver((ms) => ms.forEach((m) => clean(m.target)));
    mo.observe(root, { subtree: true, attributes: true, attributeFilter: ["style"] });
    setTimeout(() => mo.disconnect(), 5000);
  }
  window.addEventListener("load", () => setTimeout(undoPluginSizes, 0));

  const qs = new URLSearchParams(location.search);
  const embed = qs.get("embed") === "1";
  if (!embed) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addSwitcher); else addSwitcher();
  }
  window.KAI = { LANGS, h, esc, api, detectLang, lang, listen, speak, stopSpeaking, toast, typeInto, qs, embed,
    sleep, scrollTo, heroDemo, demoBar, demo: qs.get("demo") === "1" };
})();
