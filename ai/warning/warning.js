/* Early-warning dashboard (internal). Data: /api/warning/*. All numbers come from the analytics, none are typed here. */
(function () {
  "use strict";
  const { h, esc, api, sleep } = KAI;
  const $ = (id) => document.getElementById(id);
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const SVGNS = "http://www.w3.org/2000/svg";
  const SEV = { tinggi: "Tinggi", sederhana: "Sederhana", pantau: "Pantau" };
  const SEVB = { tinggi: "high", sederhana: "med", pantau: "info" };
  const TYPE = { "kluster-gaji": "Kluster gaji", "sektor-gaji": "Sektor gaji", kemalangan: "Kemalangan (JKKP)", sentimen: "Sentimen awam" };
  const LABEL_DIR = { "Pulau Pinang": "t", Selangor: "l" };   // default: label to the right of the marker
  const TOP_N = 5;
  const S = { days: 14, state: "", sector: "", agency: "", tab: "jtk", ov: null, rank: null, map: null, charts: {}, hlAlert: "", showAll: false, running: false, paintTok: 0, mapTimers: [], build: {}, io: null };
  const LV_RANK = { normal: 0, pantau: 1, sederhana: 2, tinggi: 3 };
  const fmtDate = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("ms-MY", { day: "numeric", month: "short" });
  const qs = () => new URLSearchParams({ days: S.days, state: S.state, sector: S.sector, agency: S.agency }).toString();
  const shortState = (n) => n.replace("W.P. Kuala Lumpur", "KL").replace("W.P. ", "").replace("Negeri Sembilan", "N. Sembilan");

  /* ---------- filters ---------- */
  function initFilters(sectors, states) {
    states.forEach((s) => $("f-state").append(h("option", { value: s }, s)));
    sectors.forEach((s) => $("f-sector").append(h("option", { value: s }, s)));
    const bind = (id, key) => $(id).addEventListener("change", (e) => { S[key] = e.target.value; S.showAll = false; refresh(); });
    bind("f-days", "days"); bind("f-state", "state"); bind("f-sector", "sector"); bind("f-agency", "agency");
    S.days = +$("f-days").value;
    $("f-reset").onclick = () => { Object.assign(S, { days: 14, state: "", sector: "", agency: "", showAll: false }); syncFilters(); refresh(); };
  }
  function syncFilters() { $("f-days").value = S.days; $("f-state").value = S.state; $("f-sector").value = S.sector; $("f-agency").value = S.agency; }
  function pickState(name) { S.state = S.state === name ? "" : name; S.showAll = false; syncFilters(); refresh(); }

  /* ---------- KPI: six equal stats ---------- */
  function kpis(o, count) {
    const k = o.kpis;
    const chg = (c) => (c == null ? "" : h("span", { class: c > 0 ? "up" : "down" }, `${c > 0 ? "+" : ""}${c}% `));
    const items = [
      ["Aduan diterima", k.complaints.value, [chg(k.complaints.change_pct), k.new_complaints ? `${k.new_complaints} baru` : `sebelum ini ${k.complaints.previous}`], ""],
      ["Gaji tidak dibayar", k.wage_complaints.value, [`sebelum ini ${k.wage_complaints.previous}`], ""],
      ["Amaran aktif", k.alerts.value, [`${k.alerts.high} tahap tinggi`], "red"],
      ["Petunjuk buruh paksa", k.forced_labour.complaints, [`aduan, ${k.forced_labour.employers} majikan`], "red"],
      ["Kemalangan (JKKP)", k.accidents.value, [`${k.accidents.fatal} maut`], ""],
      ["Tempat kerja berisiko tinggi", k.high_risk_workplaces, ["skor 65 ke atas (JTK)"], "dark"],
    ];
    const box = $("wr-kpis");
    box.replaceChildren(...items.map(([l, v, sub, cls]) => {
      const val = h("b", {}, v);
      if (count) KAI.countUp(val, { dur: 900 });
      return h("div", { class: "kai-stat " + cls }, val, h("span", {}, l), h("span", { class: "sub" }, ...sub));
    }));
    box.classList.remove("pending");
  }

  /* ---------- map ---------- */
  async function buildMap() {
    S.map = await (await fetch("/kesuma/ai/warning/mys-map.json")).json();
    const [, , w, hh] = S.map.viewBox;
    const svg = document.createElementNS(SVGNS, "svg");
    svg.setAttribute("viewBox", `0 0 ${w} ${hh}`); svg.setAttribute("role", "group"); svg.setAttribute("aria-label", "Peta Malaysia mengikut negeri");
    const g = document.createElementNS(SVGNS, "g"); g.id = "wr-states";
    const hs = document.createElementNS(SVGNS, "g"); hs.id = "wr-hotspots";
    S.map.states.forEach((st) => {
      const p = document.createElementNS(SVGNS, "path");
      p.setAttribute("d", st.d); p.setAttribute("class", "st"); p.dataset.state = st.name;
      p.setAttribute("tabindex", "0"); p.setAttribute("role", "button"); p.setAttribute("aria-label", st.name);
      p.addEventListener("mousemove", (e) => tip(e, tipHtml(st.name)));
      p.addEventListener("mouseleave", () => ($("wr-tip").hidden = true));
      p.addEventListener("focus", () => tipAt(st.cx, st.cy, tipHtml(st.name)));
      p.addEventListener("blur", () => ($("wr-tip").hidden = true));
      p.addEventListener("click", () => pickState(st.name));
      p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pickState(st.name); } });
      g.append(p);
    });
    svg.append(g, hs);
    $("wr-map").prepend(svg);
    $("wr-map").addEventListener("mouseleave", () => ($("wr-tip").hidden = true));
  }
  const stateRow = (n) => (S.ov ? S.ov.states.find((s) => s.name === n) : null);
  function tipHtml(n) {
    const r = stateRow(n) || {};
    return `<b>${esc(n)}</b>${r.complaints ?? 0} aduan, ${r.accidents ?? 0} kemalangan, ${r.neg_posts ?? 0} hantaran negatif<br>Amaran: ${r.alerts ? `${r.alerts} (${SEV[r.level] || r.level})` : "tiada"}`;
  }
  function tip(e, html) {
    const t = $("wr-tip"), box = $("wr-map").getBoundingClientRect();
    t.innerHTML = html; t.hidden = false;
    t.style.left = Math.max(0, Math.min(e.clientX - box.left + 14, box.width - 260)) + "px"; t.style.top = Math.max(0, e.clientY - box.top - 10) + "px";
  }
  function tipAt(cx, cy, html) {
    const t = $("wr-tip"), box = $("wr-map").getBoundingClientRect(), k = box.width / S.map.viewBox[2];
    t.innerHTML = html; t.hidden = false;
    t.style.left = Math.max(0, Math.min(cx * k + 10, box.width - 260)) + "px"; t.style.top = cy * k + "px";
  }
  /* States whose level changed fill one after another, least serious first (40 ms apart); then the hotspots pop in.
     Returns the time (ms) the fills take, so the demo can wait for it. */
  function paintMap(o, { hotspots = true } = {}) {
    const tok = ++S.paintTok, calm = KAI.calm();
    S.mapTimers.forEach(clearTimeout); S.mapTimers = [];
    const changes = [];
    document.querySelectorAll("#wr-states path.st").forEach((p) => {
      const r = o.states.find((s) => s.name === p.dataset.state), lv = r ? r.level : "normal";
      const cls = `st lv-${lv}${S.state === p.dataset.state ? " sel" : ""}`;
      const cur = (p.getAttribute("class").match(/lv-(\w+)/) || [])[1] || "normal";
      if (calm || cur === lv) p.setAttribute("class", cls); else changes.push([p, cls, LV_RANK[lv] ?? 0]);
    });
    changes.sort((a, b) => a[2] - b[2]).forEach(([p, cls], i) => S.mapTimers.push(setTimeout(() => p.setAttribute("class", cls), i * 40)));
    const fills = changes.length ? (changes.length - 1) * 40 + 280 : 0;
    const draw = () => { if (tok === S.paintTok) drawHotspots(o, hotspots, !calm); };
    if (fills) S.mapTimers.push(setTimeout(draw, fills)); else draw();
    return fills;
  }
  function drawHotspots(o, on, animate) {
    const hs = $("wr-hotspots"); hs.replaceChildren();
    if (!on) return;
    const top = topAlert(S.ov || o), seen = {};
    [...o.hotspots].sort((a, b) => LV_RANK[a.severity] - LV_RANK[b.severity]).forEach((x, n) => {
      const st = S.map.states.find((s) => s.name === x.state); if (!st) return;
      const i = (seen[x.state] = (seen[x.state] ?? -1) + 1);
      const px = st.cx + i * 30, py = st.cy + i * 10, isTop = top && x.alert_id === top.id;
      const gx = document.createElementNS(SVGNS, "g");
      gx.setAttribute("class", `hs sev-${x.severity}${x.forced_labour ? " fl" : ""}${isTop ? " top" : ""}${animate ? " appear" : ""}`); gx.dataset.alert = x.alert_id;
      gx.setAttribute("transform", `translate(${px},${py})`);
      if (animate) { gx.style.animationDelay = `${n * 70}ms`; gx.style.setProperty("--rd", `${n * 70 + 450}ms`); }
      gx.setAttribute("tabindex", "0"); gx.setAttribute("role", "button"); gx.setAttribute("aria-label", x.label);
      const ring = document.createElementNS(SVGNS, "circle"); ring.setAttribute("r", 20); ring.setAttribute("class", "ring");
      const core = document.createElementNS(SVGNS, "circle"); core.setAttribute("r", 14); core.setAttribute("class", "core");
      gx.append(ring, core);
      gx.addEventListener("click", () => openAlert(x.alert_id));
      gx.addEventListener("keydown", (e) => { if (e.key === "Enter") openAlert(x.alert_id); });
      gx.addEventListener("mousemove", (e) => tip(e, `<b>${SEV[x.severity]}: ${esc(TYPE[x.type] || "")}</b>${esc(x.label)}`));
      gx.addEventListener("mouseleave", () => ($("wr-tip").hidden = true));
      hs.append(gx);
      if (i === 0) {   // one label per alerting state
        const t = document.createElementNS(SVGNS, "text"); t.setAttribute("class", "lbl"); t.textContent = shortState(x.state);
        const d = LABEL_DIR[x.state] || "r";
        t.setAttribute("x", d === "l" ? px - 24 : d === "t" ? px : px + 24); t.setAttribute("y", d === "t" ? py - 26 : py + 8);
        t.setAttribute("text-anchor", d === "l" ? "end" : d === "t" ? "middle" : "start");
        hs.append(t);
      }
    });
  }
  function chips(o) {
    const rows = o.states.filter((s) => s.complaints || s.alerts).sort((a, b) => b.alerts - a.alerts || b.complaints - a.complaints).slice(0, 9);
    $("wr-chips").replaceChildren(...rows.map((r) => h("button", { type: "button", class: "kai-chip" + (S.state === r.name ? " on" : ""), onclick: () => pickState(r.name) },
      h("i", { class: "lv-" + r.level }), `${r.name} (${r.complaints})`)));
  }

  /* ---------- pinned alert + other alerts ---------- */
  function counts(a, max) {
    const c = a.counts, out = [];
    if (c.complaints) out.push(h("span", { class: "wr-pill" }, `${c.complaints} aduan`));
    if (c.accidents) out.push(h("span", { class: "wr-pill" }, `${c.accidents} kemalangan${c.fatal ? ` (${c.fatal} maut)` : ""}`));
    if (c.employers) out.push(h("span", { class: "wr-pill" }, `${c.employers} majikan`));
    if (c.workers && c.complaints) out.push(h("span", { class: "wr-pill" }, `${c.workers} pekerja`));
    if (c.posts) out.push(h("span", { class: "wr-pill" }, `${c.posts} hantaran awam`));
    a.indicators.filter((i) => i.id !== "wages").slice(0, max).forEach((i) => out.push(h("span", { class: "wr-pill red" }, i.ms)));
    return out;
  }
  function alertCard(a) {
    return h("article", { class: `wr-alert sev-${a.severity}`, tabindex: "0", role: "button", "data-alert": a.id, onclick: () => openAlert(a.id), onkeydown: (e) => { if (e.key === "Enter") openAlert(a.id); } },
      h("div", { class: "kai-row" }, h("span", { class: `kai-badge ${SEVB[a.severity]}` }, SEV[a.severity]), h("span", { class: "kai-badge" }, TYPE[a.type] || a.type),
        a.counts.new ? h("span", { class: "kai-badge info" }, `baru ${a.counts.new}`) : null, h("span", { class: "kai-spacer" }), h("span", { class: "where" }, a.state)),
      h("p", { class: "ms" }, a.title_ms), h("div", { class: "meta" }, ...counts(a, 2)));
  }
  function topAlert(o) { return o.alerts.find((a) => a.forced_labour) || o.alerts[0]; }
  function feed(o) {
    const top = topAlert(o), rest = o.alerts.filter((a) => a !== top);
    const box = $("wr-feed");
    $("wr-feed-count").textContent = `${rest.length} amaran`;
    const cards = rest.map(alertCard), VIS = 2;
    const kids = cards.slice(0, VIS);
    if (cards.length > VIS) kids.push(h("details", { class: "kai-more plain" }, h("summary", {}, `Lihat semua (${cards.length})`), h("div", { class: "wr-feed" }, ...cards.slice(VIS))));
    box.replaceChildren(...(kids.length ? kids : [h("div", { class: "wr-empty" }, o.alerts.length ? "Tiada amaran lain." : "Tiada amaran untuk tapisan ini.")]));
  }
  function setBanner(a, typed) {
    const b = $("wr-banner");
    if (!a) { b.hidden = true; return Promise.resolve(); }
    b.hidden = false;
    $("wr-banner-sev").textContent = SEV[a.severity]; $("wr-banner-sev").className = `kai-badge ${SEVB[a.severity]}`;
    $("wr-banner-new").hidden = !a.counts.new;
    $("wr-banner-meta").replaceChildren(...counts(a, 4));
    const open = $("wr-banner-open"); open.hidden = false; open.onclick = () => openAlert(a.id);
    const ms = $("wr-banner-ms"), en = $("wr-banner-en");
    if (!typed || reduce) { ms.textContent = a.title_ms; en.textContent = a.title_en; en.classList.remove("hide"); return Promise.resolve(); }
    ms.textContent = ""; en.textContent = a.title_en; en.classList.add("hide"); ms.classList.add("wr-caret");
    return new Promise((res) => {
      let i = 0;
      (function step() {
        i += 2; ms.textContent = a.title_ms.slice(0, i);
        if (i < a.title_ms.length) setTimeout(step, 24);
        else { ms.textContent = a.title_ms; ms.classList.remove("wr-caret"); en.classList.remove("hide"); setTimeout(res, 600); }
      })();
    });
  }

  /* ---------- charts ---------- */
  function charts(o) {
    if (!window.Chart) return;
    Chart.defaults.font.size = 13; Chart.defaults.font.family = "'Source Sans Pro', 'Segoe UI', Arial, sans-serif";
    const t = o.trends, lab = t.weekly_labels.map(fmtDate);
    const mk = (id, cfg) => {
      const build = () => {
        if (S.charts[id]) { S.charts[id].data = cfg.data; S.charts[id].update(); return; }   // new data: reshape, do not redraw
        S.charts[id] = new Chart($(id), { ...cfg, options: { responsive: true, maintainAspectRatio: false,
          animation: KAI.calm() ? false : { duration: 900, easing: "easeOutQuart", delay: (c) => (c.type === "data" && c.mode === "default" ? c.dataIndex * 45 + c.datasetIndex * 120 : 0) },
          plugins: { legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 13 } } } },
          scales: { x: { stacked: cfg.stacked, ticks: { maxTicksLimit: 5, maxRotation: 0, font: { size: 13 } }, title: { display: true, text: "Minggu bermula", font: { size: 12 } } },
            y: { stacked: cfg.stacked, beginAtZero: true, ticks: { precision: 0, font: { size: 13 } }, title: { display: true, text: cfg.ytitle, font: { size: 12 } } } } } });
      };
      if (S.charts[id] || KAI.calm() || !("IntersectionObserver" in window)) { build(); return; }
      S.build[id] = build;   // the latest data wins; the chart draws when it scrolls into view
      S.io = S.io || new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { S.io.unobserve(e.target); S.build[e.target.id](); } }), { threshold: 0.4 });
      S.io.observe($(id));
    };
    mk("ch-complaints", { type: "bar", stacked: true, ytitle: "Aduan", data: { labels: lab, datasets: [{ label: "Gaji tidak dibayar", data: t.weekly_wage, backgroundColor: "#C80E2F" }, { label: "Aduan lain", data: t.weekly_complaints, backgroundColor: "#9AA3BA" }] } });
    mk("ch-accidents", { type: "bar", stacked: true, ytitle: "Kemalangan", data: { labels: lab, datasets: [{ label: "Maut", data: t.weekly_accidents.maut, backgroundColor: "#571418" }, { label: "Parah", data: t.weekly_accidents.parah, backgroundColor: "#F29D38" }, { label: "Ringan", data: t.weekly_accidents.ringan, backgroundColor: "#9AA3BA" }] } });
    mk("ch-sentiment", { type: "line", ytitle: "Hantaran", data: { labels: lab, datasets: [{ label: "Negatif", data: t.weekly_negative_posts, borderColor: "#C80E2F", backgroundColor: "rgba(200,14,47,.12)", fill: true, tension: .3 }, { label: "Semua hantaran", data: t.weekly_posts, borderColor: "#030E5D", tension: .3 }] } });
    const k = o.kpis.negative_sentiment;
    $("wr-sent-note").textContent = `${o.days} hari terakhir: ${k.value} hantaran negatif (${k.share_pct}% daripada semua; sebelum ini ${k.previous_share_pct}%).`;
  }

  /* ---------- ranking: top 5, "Lihat semua" ---------- */
  async function loadRank(anim = false) {
    const p = new URLSearchParams({ agency: S.tab, days: Math.max(S.days, 14), state: S.state, sector: S.sector });
    S.rank = await api("/kesuma/api/warning/ranking?" + p);
    renderRank(anim);
  }
  const clean = (t) => t.replace(/\s*\([^()]*mata[^()]*\)/g, "");
  function renderRank(anim = false) {
    const r = S.rank; if (!r) return;
    $("wr-rank-method").textContent = r.method;
    const tb = document.querySelector("#wr-table tbody"), all = $("wr-rank-all");
    if (!r.ranking.length) { tb.replaceChildren(h("tr", {}, h("td", { colspan: 5, class: "wr-empty" }, "Tiada tempat kerja untuk tapisan ini."))); all.hidden = true; return; }
    const rows = S.showAll ? r.ranking : r.ranking.slice(0, TOP_N);
    all.hidden = r.ranking.length <= TOP_N;
    all.textContent = S.showAll ? "Tunjuk 5 teratas sahaja" : `Lihat semua (${r.ranking.length})`;
    all.onclick = () => { S.showAll = !S.showAll; renderRank(); };
    tb.classList.toggle("anim", anim && !KAI.calm());
    tb.replaceChildren(...rows.map((x, idx) => {
      const hl = S.hlAlert && x.alert_ids.includes(S.hlAlert);
      const line = x.reasons.slice(0, 2).map((q) => clean(q.text)).join(" · ");
      const rs = h("ul", { class: "wr-reasons" }, ...x.reasons.map((q) => h("li", {}, q.text, " ", h("span", { class: "pts" }, `+${q.points}`))));
      return h("tr", { class: hl ? "hl" : "", "data-employer": x.employer_id },
        h("td", { class: "num" }, x.rank),
        h("td", {}, h("div", { class: "wr-name" }, x.employer, x.new ? h("span", { class: "kai-badge info", style: "margin-left:6px" }, "baru") : null),
          h("div", { class: "wr-sub" }, [x.state, x.district, x.sector].filter(Boolean).join(" · ")),
          x.related.length ? h("div", { class: "wr-sub" }, `Berkaitan dengan ${x.related.length} majikan lain`) : null),
        h("td", { class: `wr-score ${x.level}` }, h("b", {}, x.score), " ", h("span", { class: `kai-badge ${SEVB[x.level] || "low"}` }, SEV[x.level] || "Rendah"), h("div", { class: "bar" }, h("i", { style: `width:${x.score}%;--d:${220 + idx * 70}ms` }))),
        h("td", { class: "sum" }, h("div", { class: "wr-sumline", title: line }, line),
          h("details", { class: "kai-more plain" }, h("summary", {}, `Lihat sebab (${x.reasons.length})`), rs)),
        h("td", { class: "act" }, h("button", { class: "kai-btn small navy", type: "button", onclick: () => draft(x) }, "Jana arahan pemeriksaan")));
    }));
    if (anim) KAI.stagger(tb.querySelectorAll("tr"), { from: "up", gap: 70, dur: 380 });
  }
  document.querySelectorAll(".kai-tabs button").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(".kai-tabs button").forEach((x) => x.classList.toggle("on", x === b));
    S.tab = b.dataset.tab; S.showAll = false; $("wr-draft").hidden = true; loadRank(true);
  }));
  function draft(x) {
    const jtk = S.tab === "jtk", today = new Date().toLocaleDateString("ms-MY", { day: "numeric", month: "long", year: "numeric" });
    const lines = [
      "DRAF ARAHAN PEMERIKSAAN (PROTOTAIP, DATA SINTETIK UNTUK DEMO)", "",
      `Kepada   : ${jtk ? `Pengarah JTK, negeri ${x.state}` : `Pengarah JKKP, negeri ${x.state}`}`,
      `Tarikh   : ${today}`,
      `Perkara  : Pemeriksaan ${jtk ? "pematuhan buruh" : "keselamatan dan kesihatan pekerjaan"} ke atas ${x.employer}`,
      `Lokasi   : ${[x.district, x.state].filter(Boolean).join(", ")} (${x.sector})`,
      `Skor risiko: ${x.score}/100 (${SEV[x.level] || "Rendah"}), kedudukan #${x.rank}`, "",
      "Sebab pemilihan:", ...x.reasons.map((q) => `  - ${q.text} (+${q.points})`), "",
      ...(x.related.length ? ["Majikan berkaitan (pengarah, alamat atau syarikat induk sama):", ...x.related.map((m) => `  - ${m.name}`), ""] : []),
      "Skop cadangan:",
      ...(jtk ? ["  1. Semak rekod gaji, slip gaji dan tarikh pembayaran.", "  2. Temu bual pekerja secara bersendirian, termasuk pekerja asing.",
        "  3. Semak penahanan dokumen pengenalan diri, penginapan dan waktu kerja.", "  4. Kaji petunjuk buruh paksa ILO jika ada, dan rujuk kepada pihak berkuasa yang berkaitan."]
        : ["  1. Semak laporan kemalangan dan punca setiap kejadian.", "  2. Semak langkah keselamatan di tapak dan latihan pekerja.", "  3. Semak tindakan pembetulan selepas kemalangan lepas."]),
      "", "Disediakan oleh sistem Amaran Awal KESUMA AI. Perlu disemak dan diluluskan oleh pegawai.",
    ];
    $("wr-draft-text").textContent = lines.join("\n");
    $("wr-draft").hidden = false;
    $("wr-draft").scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "nearest" });
  }
  $("wr-draft-close").onclick = () => ($("wr-draft").hidden = true);
  $("wr-draft-copy").onclick = () => { navigator.clipboard?.writeText($("wr-draft-text").textContent).then(() => KAI.toast("Draf disalin"), () => KAI.toast("Tidak dapat menyalin")); };

  /* ---------- drawer ---------- */
  let lastFocus = null;
  async function openAlert(id) {
    lastFocus = document.activeElement;
    $("wr-d-body").replaceChildren(h("p", { class: "kai-muted" }, "Memuatkan…"));
    closing++; $("wr-drawer").getAnimations().forEach((a) => a.cancel()); $("wr-overlay").getAnimations().forEach((a) => a.cancel());
    $("wr-drawer").hidden = false; $("wr-overlay").hidden = false; $("wr-d-close").focus();
    try {
      const a = await api(`/kesuma/api/warning/alert/${encodeURIComponent(id)}?days=${(S.ov?.alerts.find((x) => x.id === id) || {}).days || 14}`);
      renderDrawer(a);
    } catch (e) { $("wr-d-body").replaceChildren(h("div", { class: "kai-note danger" }, e.message)); }
  }
  let closing = 0;
  function closeDrawer() {
    const d = $("wr-drawer"), ov = $("wr-overlay");
    if (d.hidden) return;
    const end = () => { d.hidden = true; ov.hidden = true; lastFocus?.focus?.(); };
    if (KAI.calm()) { end(); return; }
    const id = ++closing, o = { duration: 260, easing: KAI.EASE, fill: "forwards" };
    d.animate([{ transform: "none" }, { transform: "translateX(100%)" }], o);
    ov.animate([{ opacity: 1 }, { opacity: 0 }], o).finished.then(() => { if (id === closing) end(); }, () => {});
  }
  $("wr-d-close").onclick = closeDrawer; $("wr-overlay").onclick = closeDrawer;
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });
  function renderDrawer(a) {
    const c = a.counts, b = $("wr-d-body"), st = a.stats;
    const parts = [
      h("div", { class: "kai-row" }, h("span", { class: `kai-badge ${SEVB[a.severity]}` }, SEV[a.severity]), h("span", { class: "kai-badge" }, TYPE[a.type]), a.forced_labour ? h("span", { class: "kai-badge high" }, "Petunjuk buruh paksa") : null,
        h("span", { class: "kai-badge info" }, "Data sintetik untuk demo")),
      h("p", { class: "wr-d-ms" }, a.title_ms), h("p", { class: "wr-d-en" }, a.title_en),
      h("div", { class: "kai-row" }, c.complaints ? h("span", { class: "wr-pill" }, `${c.complaints} aduan`) : null, c.accidents ? h("span", { class: "wr-pill" }, `${c.accidents} kemalangan`) : null,
        h("span", { class: "wr-pill" }, `${c.employers} majikan`), c.workers ? h("span", { class: "wr-pill" }, `${c.workers} ${c.complaints ? "pekerja terjejas" : "mangsa"}`) : null, c.new ? h("span", { class: "wr-pill red" }, `${c.new} baru`) : null),
      h("h3", {}, "Mengapa amaran ini?"),
      h("p", {}, `Sebenar ${st.observed} dalam ${a.days} hari, jangkaan biasa ${st.expected} (garis dasar 90 hari). Nisbah ${st.ratio}x, skor lonjakan z = ${st.z}.`),
    ];
    const ind = a.indicators.filter(() => a.type === "kluster-gaji" || a.type === "sektor-gaji");
    if (ind.length) parts.push(h("h3", {}, "Petunjuk ILO dikesan"),
      ...ind.map((i) => h("div", { class: "wr-ind" }, h("span", {}, i.ms, " ", h("small", { class: "kai-muted" }, `(${i.en})`), i.coercive ? h("span", { class: "tag" }, "paksaan") : null), h("b", {}, `${i.count} aduan`))),
      h("p", { class: "kai-muted" }, "Peraturan: sekurang-kurangnya 2 petunjuk ILO selain penahanan gaji, dan satu daripadanya berunsur paksaan. Sumber: ", h("a", { href: a.ilo_source.url, target: "_blank", rel: "noopener" }, a.ilo_source.title), "."));
    if (a.employers.length) {
      parts.push(h("h3", {}, a.employers.length > 1 ? "Majikan berkaitan" : "Majikan"));
      a.employers.forEach((e) => parts.push(h("div", { class: "wr-emp" }, h("b", {}, e.name), h("div", { class: "kai-muted" }, [e.district, e.state, e.sector].filter(Boolean).join(" · ")),
        h("div", {}, `${e.complaints} aduan${e.accidents ? `, ${e.accidents} kemalangan` : ""}`), e.director ? h("div", { class: "kai-muted" }, `Pengarah: ${e.director}`) : null, e.parent ? h("div", { class: "kai-muted" }, `Syarikat induk: ${e.parent}`) : null)));
      a.links.forEach((l) => parts.push(h("div", { class: "wr-link" }, `${l.a_name.replace(" Sdn Bhd", "")} `, h("span", {}, `— ${l.label} —`), ` ${l.b_name.replace(" Sdn Bhd", "")}`, h("div", { class: "kai-muted" }, l.value))));
    }
    if (a.complaints.length) {
      parts.push(h("h3", {}, `Aduan (${a.complaints.length})`));
      a.complaints.slice(0, 30).forEach((q) => parts.push(h("div", { class: "wr-cl" }, h("div", { class: "h" }, fmtDate(q.date), " · ", q.employer.replace(/ sdn\.? bhd\.?/i, ""), q.new ? h("span", { class: "kai-badge info" }, "baru") : null, ...q.flags.filter((f) => f !== "wages").map((f) => h("span", { class: "wr-pill red" }, f))), h("p", {}, q.text))));
      if (a.complaints.length > 30) parts.push(h("p", { class: "kai-muted" }, `…dan ${a.complaints.length - 30} lagi.`));
    }
    if (a.accidents.length) {
      parts.push(h("h3", {}, `Kemalangan (${a.accidents.length})`));
      a.accidents.forEach((q) => parts.push(h("div", { class: "wr-cl" }, h("div", { class: "h" }, fmtDate(q.date), " · ", q.employer, h("span", { class: `kai-badge ${q.severity === "maut" ? "high" : q.severity === "parah" ? "med" : "low"}` }, q.severity)), h("p", {}, `${q.type}. ${q.summary}`))));
    }
    if (a.posts.length) {
      parts.push(h("h3", {}, "Sentimen awam (contoh)"));
      a.posts.slice(0, 6).forEach((q) => parts.push(h("div", { class: "wr-cl" }, h("div", { class: "h" }, fmtDate(q.date), " · ", q.platform, " · ", q.state || "—"), h("p", {}, q.text))));
    }
    parts.push(h("h3", {}, "Tindakan disyorkan"), h("p", {}, a.action),
      h("div", { class: "kai-row" }, h("button", { class: "kai-btn navy", type: "button", onclick: () => { closeDrawer(); S.hlAlert = a.id; S.showAll = false; S.tab = a.agency === "jkkp" ? "jkkp" : "jtk"; document.querySelectorAll(".kai-tabs button").forEach((x) => x.classList.toggle("on", x.dataset.tab === S.tab)); loadRank(true).then(() => KAI.scrollTo($("wr-rank"))); } }, "Lihat dalam senarai pemeriksaan")));
    b.replaceChildren(...parts.filter(Boolean));
  }

  /* ---------- load / refresh ---------- */
  async function refresh(first = false) {
    const o = await api("/kesuma/api/warning/overview?" + qs());
    S.ov = o; kpis(o, first); paintMap(o); chips(o); feed(o); charts(o);
    setBanner(topAlert(o), false);
    await loadRank(first);
  }

  /* ---------- demo: map lights up, Johor alert, ranking ---------- */
  async function demo() {
    if (S.running) return; S.running = true;
    delete document.body.dataset.demo; S.hlAlert = "";
    Object.assign(S, { days: 14, state: "", sector: "", agency: "", tab: "jtk", showAll: false }); syncFilters();
    document.querySelectorAll(".kai-tabs button").forEach((x) => x.classList.toggle("on", x.dataset.tab === "jtk"));
    closeDrawer(); $("wr-draft").hidden = true;
    const root = $("wr"), bar = KAI.demoBar(root, 6), map = $("wr-map"), pace = reduce ? 0 : 650;
    root.prepend(bar.el);
    map.classList.add("pre"); $("wr-kpis").classList.add("pending");
    $("wr-banner").hidden = true; $("wr-feed").replaceChildren(h("div", { class: "wr-empty" }, "Menunggu analisis…")); $("wr-feed-count").textContent = "";
    $("wr-hotspots").replaceChildren(); document.querySelector("#wr-table tbody").replaceChildren(); $("wr-rank-all").hidden = true;
    window.scrollTo({ top: 0, behavior: "auto" });
    bar.step(1, "membaca data");
    const [o, rank] = await Promise.all([api("/kesuma/api/warning/overview?days=14"), api("/kesuma/api/warning/ranking?agency=jtk&days=14")]);
    S.ov = o; S.rank = rank;
    const inp = o.inputs;
    bar.step(1, `membaca ${inp.complaints} aduan, ${inp.accidents} kemalangan dan ${inp.posts} hantaran awam`); await sleep(pace * 0.9);
    bar.step(2, `memadankan majikan: ${inp.groups} kumpulan berkaitan`); await sleep(pace * 0.8);
    bar.step(3, "mengesan lonjakan dan petunjuk buruh paksa ILO"); await sleep(pace * 0.8);
    bar.step(4, "peta Malaysia dilukis"); KAI.scrollTo($("wr-map"));
    map.classList.remove("pre"); map.classList.add("nolevel");
    const paths = [...document.querySelectorAll("#wr-states path.st")];
    paths.forEach((p) => { p.setAttribute("class", "st"); p.style.opacity = 0; });
    for (const p of paths) { p.style.opacity = 1; if (!reduce) await sleep(32); }
    kpis(o, true); chips(o); charts(o);
    await sleep(pace * 0.5);
    map.classList.remove("nolevel");
    const ta = topAlert(o), fills = paintMap(o);   // states fill in order, least serious first, then the hotspots
    await sleep(fills + (reduce ? 0 : 450));
    bar.step(5, "amaran dikesan"); KAI.scrollTo($("wr-banner"));
    await setBanner(ta, true);
    feed(o); await sleep(pace * 0.5);
    bar.step(6, "tempat kerja disenaraikan untuk pemeriksaan");
    S.hlAlert = ta.id; renderRank(true); KAI.scrollTo($("wr-rank"));
    await sleep(pace * 1.6);
    bar.done("Demo selesai: dari aduan kepada senarai pemeriksaan.");
    document.body.dataset.demo = "done"; S.running = false;
  }
  const runDemo = () => { history.replaceState(null, "", "?demo=1"); demo(); };
  KAI.heroDemo(runDemo, "Main demo");

  /* ---------- start ---------- */
  (async function init() {
    try {
      await buildMap();
      const o0 = await api("/kesuma/api/warning/overview?days=14");
      initFilters(["Pembinaan", "Pembuatan", "Perladangan", "Perkhidmatan", "Restoran & makanan", "Pengangkutan & logistik", "Runcit & borong", "Elektrik & elektronik"], o0.states.map((s) => s.name));
      if (KAI.demo) await demo(); else await refresh(true);
    } catch (e) { $("wr").prepend(h("div", { class: "kai-note danger" }, "Ralat memuatkan data: " + e.message)); }
  })();
})();
