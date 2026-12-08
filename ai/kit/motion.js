/* KESUMA AI motion helpers (load after kit.js). Short, soft, purposeful; see docs/BRIEF.md "Motion rules".
   Motion is off (every helper lands on its final state at once) when the device asks for reduced motion and in
   automated tests (navigator.webdriver). Add ?motion=1 to force it on for screenshots, ?motion=0 to force it off. */
(function () {
  "use strict";
  const K = window.KAI;
  const qs = new URLSearchParams(location.search);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const calm = () => qs.get("motion") !== "1" && (qs.get("motion") === "0" || reduced.matches || navigator.webdriver === true);
  const EASE = "cubic-bezier(.22, 1, .36, 1)";
  const apply = () => document.documentElement.classList.toggle("kai-motion", !calm());
  apply();
  if (reduced.addEventListener) reduced.addEventListener("change", apply);
  const easeOut = (t) => 1 - Math.pow(1 - t, 3); // never passes the target, so a count never shows a false value

  /* Count a number up to its value. Works on the element's own text when it holds exactly one number
     ("7.2%", "RM2,300", "+81%", "14 hari"); anything else (codes, dates, ranges) is left alone. */
  function countUp(el, { dur = 700, delay = 0 } = {}) {
    if (!el || el.dataset.count === "off" || el.dataset.counted) return;
    const text = el.textContent;
    const nums = text.match(/\d[\d,]*(?:\.\d+)?/g);
    if (!nums || nums.length !== 1 || /^\d{4}$/.test(nums[0]) && !/[%]|RM/.test(text)) return; // skip years and codes
    el.dataset.counted = "1";
    if (calm()) return;
    const raw = nums[0], value = parseFloat(raw.replace(/,/g, "")), decimals = (raw.split(".")[1] || "").length;
    const commas = raw.includes(","), at = text.indexOf(raw), pre = text.slice(0, at), post = text.slice(at + raw.length);
    const fmt = (v) => {
      let s = v.toFixed(decimals);
      if (commas) s = Number(s).toLocaleString("en-MY", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
      return pre + s + post;
    };
    el.setAttribute("aria-label", text);
    const t0 = performance.now() + delay;
    el.textContent = fmt(0);
    const step = (now) => {
      const t = Math.min(1, Math.max(0, (now - t0) / dur));
      if (t >= 1) { el.textContent = text; el.removeAttribute("aria-label"); return; }
      el.textContent = fmt(value * easeOut(t));
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  /* Reveal elements as they scroll into view, one after another, then count up their key numbers.
     reveal(container) picks .kai-card, .kai-stat and [data-reveal] inside it; reveal([el, el]) takes a list. */
  let io = null;
  function reveal(scope, { gap = 70, max = 6 } = {}) {
    const list = scope instanceof Element
      ? [...scope.querySelectorAll(".kai-card, .kai-stat, [data-reveal]")]
      : [...(scope || [])];
    const items = list.filter((el) => !list.some((o) => o !== el && o.contains(el)) && !el.classList.contains("kai-r"));
    const counts = (el) => el.querySelectorAll(".kai-stat b, [data-count]").forEach((b) => countUp(b));
    if (calm()) { items.forEach(counts); return; }
    io = io || new IntersectionObserver((entries) => entries.forEach((en) => {
      if (!en.isIntersecting) return;
      io.unobserve(en.target);
      en.target.classList.add("kai-in");
      setTimeout(() => counts(en.target), parseInt(en.target.style.getPropertyValue("--kai-d")) || 0);
    }), { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    const byParent = new Map();
    items.forEach((el) => {
      const i = byParent.get(el.parentNode) || 0;
      byParent.set(el.parentNode, i + 1);
      el.style.setProperty("--kai-d", `${Math.min(i, max) * gap}ms`);
      el.classList.add("kai-r");
      io.observe(el);
    });
  }

  /* Bring a list in one after another. from: up | left | right | scale. Resolves when all have landed. */
  function stagger(nodes, { from = "up", gap = 60, dur = 300, delay = 0 } = {}) {
    nodes = [...(nodes || [])];
    if (calm() || !nodes.length) return Promise.resolve();
    const start = { up: "translateY(12px)", left: "translateX(-12px)", right: "translateX(12px)", scale: "scale(.92)" }[from] || "translateY(12px)";
    return Promise.all(nodes.map((n, i) => n.animate(
      [{ opacity: 0, transform: start }, { opacity: 1, transform: "none" }],
      { duration: dur, delay: delay + i * gap, easing: EASE, fill: "backwards" }).finished.catch(() => {})));
  }

  /* One soft glow ring around an element, for a single event (a field just filled, a badge just set). */
  function highlight(el, color = "200, 14, 47") {
    if (!el || calm()) return;
    el.animate([{ boxShadow: `0 0 0 0 rgba(${color}, .38)` }, { boxShadow: `0 0 0 10px rgba(${color}, 0)` }],
      { duration: 900, easing: EASE });
  }

  /* A tick that draws itself. */
  function tick(delay = 0) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("class", "kai-tick");
    s.setAttribute("aria-hidden", "true");
    s.style.setProperty("--kai-d", `${delay}ms`);
    s.innerHTML = '<path d="M5 12.5l4.2 4.2L19 7"/>';
    return s;
  }

  /* Digits roll into place, one after another (reference numbers, codes). Ends as plain text. */
  function roll(el, text = el.textContent, { gap = 70 } = {}) {
    if (!el) return;
    if (calm()) { el.textContent = text; return; }
    el.textContent = "";
    el.classList.add("kai-roll");
    el.setAttribute("aria-label", text);
    const strips = [];
    [...String(text)].forEach((ch) => {
      const cell = document.createElement("span");
      cell.setAttribute("aria-hidden", "true");
      if (/\d/.test(ch)) {
        const strip = document.createElement("span");
        strip.innerHTML = "0123456789".split("").map((d) => `<span>${d}</span>`).join("");
        cell.append(strip);
        strips.push([strip, +ch]);
      } else cell.textContent = ch === " " ? "\u00a0" : ch;
      el.append(cell);
    });
    requestAnimationFrame(() => requestAnimationFrame(() => strips.forEach(([s, d], i) => {
      s.style.transitionDelay = `${i * gap}ms`;
      s.style.transform = `translateY(${-d * 1.2}em)`;
    })));
    setTimeout(() => { el.textContent = text; el.classList.remove("kai-roll"); el.removeAttribute("aria-label"); },
      700 + strips.length * gap + 120);
  }

  /* A ring that fills to pct (0-100), with its label counting up in the middle. */
  function ring(pct, { size = 60, stroke = 6, color = "var(--kai-green)", label } = {}) {
    const r = (size - stroke) / 2, c = 2 * Math.PI * r, text = label ?? `${Math.round(pct)}%`;
    const el = document.createElement("span");
    el.className = "kai-ring";
    el.style.cssText = `width:${size}px;height:${size}px;--kai-ring:${color}`;
    el.setAttribute("role", "img");
    el.setAttribute("aria-label", text);
    el.innerHTML = `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">
      <circle class="track" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke-width="${stroke}"/>
      <circle class="bar" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke-width="${stroke}"
        stroke-dasharray="${c}" stroke-dashoffset="${c}"/></svg><b aria-hidden="true"></b>`;
    const bar = el.querySelector(".bar"), b = el.querySelector("b"), end = c * (1 - Math.max(0, Math.min(100, pct)) / 100);
    b.textContent = text;
    if (calm()) { bar.setAttribute("stroke-dashoffset", end); return el; }
    requestAnimationFrame(() => requestAnimationFrame(() => {
      bar.style.transition = `stroke-dashoffset 900ms ${EASE}`;
      bar.style.strokeDashoffset = end;
      countUp(b, { dur: 900 });
    }));
    return el;
  }

  /* Shimmering placeholder lines while something loads. */
  function skeleton(lines = 3) {
    const box = document.createElement("div");
    box.className = "kai-skel-box";
    box.setAttribute("aria-hidden", "true");
    for (let i = 0; i < lines; i++) {
      const l = document.createElement("span");
      l.className = "kai-skel" + (i === 0 ? " title" : "");
      if (i > 0) l.style.width = `${[92, 78, 85, 64][i % 4]}%`;
      box.append(l);
    }
    return box;
  }

  /* Fold-outs open and close smoothly instead of jumping. */
  document.addEventListener("click", (e) => {
    const s = e.target.closest("details.kai-more > summary");
    if (!s || calm() || e.defaultPrevented) return;
    const d = s.parentElement;
    e.preventDefault();
    const from = d.offsetHeight;
    d.style.overflow = "hidden";
    if (d.open) {
      const to = s.offsetHeight + (d.offsetHeight - d.clientHeight);
      d.animate({ height: [`${from}px`, `${to}px`] }, { duration: 240, easing: EASE }).onfinish = () => { d.open = false; d.style.overflow = ""; };
    } else {
      d.open = true;
      const to = d.offsetHeight;
      d.animate({ height: [`${from}px`, `${to}px`] }, { duration: 320, easing: EASE }).onfinish = () => { d.style.overflow = ""; };
      [...d.children].filter((c) => c !== s).forEach((c) => c.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 320, easing: EASE }));
    }
  });

  /* The tab bar's red underline slides from the tab you came from to the current one. */
  function indicator() {
    const nav = document.querySelector(".kai-switcher"), row = nav && nav.querySelector(".kai-wrap"), on = row && row.querySelector("a.on");
    if (!on) return;
    const ind = document.createElement("span");
    ind.className = "kai-ind";
    row.append(ind);
    nav.classList.add("has-ind");
    const place = (l, w) => { ind.style.width = `${w}px`; ind.style.transform = `translateX(${l}px)`; };
    let prev = null;
    try { prev = JSON.parse(sessionStorage.getItem("kai-tab-from") || "null"); sessionStorage.removeItem("kai-tab-from"); } catch (_) { /* storage off */ }
    if (prev && !calm()) {
      ind.style.transition = "none";
      place(prev.l, prev.w);
      ind.getBoundingClientRect();
      ind.style.transition = "";
      requestAnimationFrame(() => place(on.offsetLeft, on.offsetWidth));
    } else place(on.offsetLeft, on.offsetWidth);
    row.addEventListener("click", (e) => {
      if (!e.target.closest("a")) return;
      try { sessionStorage.setItem("kai-tab-from", JSON.stringify({ l: on.offsetLeft, w: on.offsetWidth })); } catch (_) { /* storage off */ }
    });
    addEventListener("resize", () => place(on.offsetLeft, on.offsetWidth));
  }

  /* Demo strip: each new step's text fades in; "done" gets a drawn tick. */
  const demoBar = K.demoBar;
  K.demoBar = (parent, total) => {
    const bar = demoBar(parent, total), txt = bar.el.querySelector(".txt"), step = bar.step, done = bar.done;
    const fade = () => { if (!calm()) txt.animate([{ opacity: 0, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }], { duration: 240, easing: EASE }); };
    bar.step = (n, text) => { step(n, text); fade(); };
    bar.done = (text) => { done(text); txt.prepend(tick()); fade(); };
    return bar;
  };

  Object.assign(K, { calm, countUp, reveal, stagger, highlight, tick, roll, ring, skeleton, EASE });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", indicator); else indicator();
})();
