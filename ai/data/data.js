/* Tanya Data page logic. Answers come from POST /api/data/ask (deterministic, official DOSM data). */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const DEMO_Q = "Bandingkan kadar pengangguran belia Sabah dan Selangor 2022-2025";
  const COLORS = ["#C80E2F", "#030E5D", "#0B1F9E", "#B45309", "#127A3E", "#571418"];
  let chart = null, lastQ = "", stopMic = null, lastAnswer = null, busy = false, demoRunning = false;

  /* Draws the value at the end of each bar; Chart.js has no built-in labels. */
  const valueLabels = {
    id: "valueLabels",
    afterDatasetsDraw(c) {
      if (c.config.type !== "bar") return;
      const ctx = c.ctx, many = c.data.labels.length * c.data.datasets.length > 24;
      if (many) return;
      ctx.save();
      ctx.font = "600 12px 'Source Sans Pro', Segoe UI, sans-serif";
      ctx.fillStyle = "#130D10";
      const horiz = c.options.indexAxis === "y";
      c.data.datasets.forEach((ds, i) => {
        c.getDatasetMeta(i).data.forEach((bar, j) => {
          const v = ds.data[j];
          if (v == null) return;
          const t = Number(v).toLocaleString("en-US", { minimumFractionDigits: c.data.unit === "%" ? 1 : 0, maximumFractionDigits: 1 });
          if (horiz) { ctx.textAlign = "left"; ctx.textBaseline = "middle"; ctx.fillText(t, bar.x + 4, bar.y); }
          else { ctx.textAlign = "center"; ctx.textBaseline = "bottom"; ctx.fillText(t, bar.x, bar.y - 3); }
        });
      });
      ctx.restore();
    },
  };

  /* Bars grow from zero with a per-bar delay; lines draw left to right. Off when KAI.calm(). */
  function animationFor(type, n) {
    if (KAI.calm()) return false;
    if (type === "bar") {
      return { duration: 900, easing: "easeOutQuart", delay: (x) => (x.type === "data" && x.mode === "default" ? x.dataIndex * 70 + x.datasetIndex * 140 : 0) };
    }
    const per = 900 / Math.max(1, n);
    const prevY = (x) => (x.index === 0 ? x.chart.scales.y.getPixelForValue(x.chart.scales.y.min) : x.chart.getDatasetMeta(x.datasetIndex).data[x.index - 1].getProps(["y"], true).y);
    const delay = (x) => { if (x.type !== "data" || x.xStarted) return 0; x.xStarted = true; return x.index * per; };
    return { x: { type: "number", easing: "linear", duration: per, from: NaN, delay }, y: { type: "number", easing: "linear", duration: per, from: prevY, delay } };
  }

  function drawChart(a) {
    const c = a.chart;
    const horiz = !!c.horizontal;
    const single = c.datasets.length === 1;
    const ds = c.datasets.map((d, i) => ({
      label: d.label, data: d.data,
      backgroundColor: c.type === "bar" ? (single && horiz ? c.labels.map((_, k) => (k === 0 ? COLORS[0] : "#0B1F9E")) : COLORS[i % COLORS.length]) : COLORS[i % COLORS.length] + "22",
      borderColor: COLORS[i % COLORS.length], borderWidth: 2.5, tension: .25, borderRadius: 4,
      pointRadius: c.labels.length > 30 ? 0 : 3, pointHoverRadius: 5, spanGaps: true,
    }));
    const anim = animationFor(c.type, c.labels.length);
    const legend = c.datasets.length > 1;
    // Same chart type and axis: reshape the existing chart instead of rebuilding it.
    if (chart && chart.config.type === c.type && chart.options.indexAxis === (horiz ? "y" : "x")) {
      chart.data.labels = c.labels;
      chart.data.datasets = ds;
      chart.data.unit = c.unit;
      const o = chart.options;
      o.animation = anim;
      o.plugins.legend.display = legend;
      o.scales[horiz ? "x" : "y"].title.text = c.unit;
      o.scales[horiz ? "y" : "x"].ticks.maxTicksLimit = horiz ? 20 : 12;
      chart.update();
      return;
    }
    if (chart) chart.destroy();
    chart = new Chart($("td-chart"), {
      type: c.type, data: { labels: c.labels, datasets: ds, unit: c.unit },
      plugins: [valueLabels],
      options: {
        indexAxis: horiz ? "y" : "x", responsive: true, maintainAspectRatio: false,
        animation: anim,
        layout: { padding: { right: horiz ? 28 : 6, top: 16 } },
        plugins: {
          legend: { display: legend, position: "bottom", labels: { font: { family: "Source Sans Pro, Segoe UI, sans-serif", size: 14 } } },
          tooltip: { callbacks: { label: (x) => ` ${x.dataset.label}: ${Number(x.parsed[horiz ? "x" : "y"]).toLocaleString("en-US", { maximumFractionDigits: 1 })} ${x.chart.data.unit}` } },
        },
        scales: {
          [horiz ? "x" : "y"]: { beginAtZero: true, title: { display: true, text: c.unit }, grid: { color: "#E6E9F3" } },
          [horiz ? "y" : "x"]: { grid: { display: false }, ticks: { maxTicksLimit: horiz ? 20 : 12, autoSkip: !horiz, font: { size: 12 } } },
        },
      },
    });
  }
  function renderTable(t) {
    const tb = $("td-table");
    tb.replaceChildren(
      KAI.h("thead", {}, KAI.h("tr", {}, t.columns.map((c) => KAI.h("th", {}, c)))),
      KAI.h("tbody", {}, t.rows.map((r) => KAI.h("tr", {}, r.map((v, i) => KAI.h("td", {}, i === 0 || v == null ? (v ?? "-") : Number(v).toLocaleString("en-US", { maximumFractionDigits: 1 })))))),
    );
  }

  /* Fills the answer. With hold=true the body stays hidden until the returned reveal() runs (demo steps). */
  function render(a, q, hold) {
    lastAnswer = a;
    const ms = a.understood.lang === "ms";
    const out = $("td-out"), body = $("td-body");
    out.hidden = false;
    $("td-chips").replaceChildren(
      KAI.h("span", { class: "kai-muted kai-small", style: "flex:0 0 auto" }, ms ? "Saya faham:" : "I understood:"),
      ...a.understood.chips.map((c) => KAI.h("span", { class: "kai-chip" }, c.k + ": ", KAI.h("b", {}, c.v))),
    );
    KAI.stagger($("td-chips").querySelectorAll(".kai-chip"), { from: "left", gap: 90, dur: 300 });
    $("td-expl").textContent = a.explanation;
    const hasChart = !!a.chart;
    const notes = a.notes.slice();
    const warn = $("td-warn");
    warn.replaceChildren();
    if (a.fallback && notes.length) warn.append(KAI.h("div", { class: "kai-note warn", role: "note" }, notes.shift()));
    const nb = $("td-notes");
    if (!a.answerable) {
      nb.replaceChildren(KAI.h("details", { class: "kai-more plain" }, KAI.h("summary", {}, ms ? "Data yang ada" : "Available data"), ...notes.map((n) => KAI.h("div", { class: "kai-note" }, n))));
    } else nb.replaceChildren(...notes.map((n) => KAI.h("div", { class: "kai-note" }, n)));
    $("td-chartcard").hidden = !hasChart;
    $("td-cols").style.gridTemplateColumns = hasChart ? "" : "1fr";
    $("td-title").textContent = a.title || "";
    $("td-sub").textContent = a.subtitle || "";
    $("td-stats").replaceChildren(...(a.stats || []).map((s) => KAI.h("div", { class: "kai-stat" + (s.tone ? " " + s.tone : "") }, KAI.h("b", {}, s.display), KAI.h("span", {}, s.label))));
    $("td-stats").hidden = !(a.stats || []).length;
    renderTable(a.table);
    for (const id of ["td-table-btn", "td-csv"]) $(id).hidden = !hasChart;
    $("td-speak").hidden = !a.explanation;
    $("td-tablewrap").hidden = true;
    $("td-table-btn").textContent = ms ? "Lihat jadual" : "Show table";
    $("td-table-btn").setAttribute("aria-expanded", "false");
    $("td-csv").textContent = ms ? "Muat turun CSV" : "Download CSV";
    $("td-csv").href = "/kesuma/api/data/csv?q=" + encodeURIComponent(q);
    $("td-speak").textContent = ms ? "Dengar" : "Listen";
    const src = a.sources.map((s) => KAI.h("span", {}, KAI.h("a", { href: s.url, target: "_blank", rel: "noopener" }, ms ? s.title_ms : s.title), ` (${s.agency}, ${ms ? "dikemas kini" : "updated"} ${s.updated})`));
    $("td-src").replaceChildren(ms ? "Sumber: " : "Source: ", ...src.flatMap((e, i) => (i ? ["; ", e] : [e])));
    $("td-src").hidden = !a.sources.length || !hasChart;
    const reveal = () => {
      body.hidden = false;
      $("td-stats").querySelectorAll(".kai-stat b").forEach((b, i) => KAI.countUp(b, { dur: 800, delay: 250 + i * 80 }));
      if (!KAI.calm()) $("td-expl").animate([{ opacity: 0 }, { opacity: 1 }], { duration: 450, delay: 900, easing: KAI.EASE, fill: "backwards" });
      body.classList.remove("td-body-in"); void body.offsetWidth; body.classList.add("td-body-in");
      if (hasChart && window.Chart) {
        const horiz = !!a.chart.horizontal;
        $("td-chartwrap").style.height = horiz ? Math.max(300, a.chart.labels.length * 26 + 70) + "px" : "";
        drawChart(a);
      } else if (chart) { chart.destroy(); chart = null; }
    };
    body.hidden = !!hold;
    if (!hold) reveal();
    return reveal;
  }

  async function fetchAnswer(q) {
    const st = $("td-status");
    st.hidden = false; st.textContent = "Mencari dalam data DOSM...";
    $("td-go").disabled = true;
    try {
      return await KAI.api("/kesuma/api/data/ask", { q });
    } catch (e) {
      st.textContent = "Maaf, soalan tidak dapat diproses sekarang. Cuba lagi sebentar. (" + e.message + ")";
      return null;
    } finally { $("td-go").disabled = false; }
  }

  async function ask(q, hold) {
    q = (q || "").trim();
    if (!q) { const st = $("td-status"); st.hidden = false; st.textContent = "Sila taip soalan dahulu."; return null; }
    if (busy) return null;
    busy = true; lastQ = q;
    try {
      const a = await fetchAnswer(q);
      if (!a) return null;
      $("td-status").hidden = true;
      return render(a, q, hold);
    } finally { busy = false; }
  }

  async function demo() {
    if (demoRunning) return;
    demoRunning = true;
    const bar = KAI.demoBar($("td-demo-slot"), 3);
    $("td-out").hidden = true;
    $("td-q").value = "";
    KAI.scrollTo($("td-q"));
    bar.step(1, "menaip soalan");
    await KAI.sleep(500);
    await KAI.typeInto($("td-q"), DEMO_Q, 40);
    await KAI.sleep(700);
    bar.step(2, "memahami soalan dan mencari dalam data DOSM");
    const reveal = await ask(DEMO_Q, true);
    if (reveal) {
      KAI.scrollTo($("td-out"));
      await KAI.sleep(1800);
      bar.step(3, "graf dan penerangan");
      reveal();
      await KAI.sleep(500);
      KAI.scrollTo($("td-out"));
      bar.done("Demo selesai. Anda boleh tanya soalan lain.");
    } else bar.done("Demo tidak dapat dijalankan.");
    demoRunning = false;
  }

  function init() {
    KAI.api("/kesuma/api/data/suggestions").then((r) => {
      const mk = (s) => KAI.h("button", { type: "button", class: "kai-chip", lang: s.lang, onclick: () => { $("td-q").value = s.q; ask(s.q); } }, s.q);
      $("td-sugg").replaceChildren(...r.suggestions.slice(0, 6).map(mk));
      const rest = r.suggestions.slice(6);
      $("td-sugg-more").replaceChildren(...rest.map(mk));
      $("td-morewrap").hidden = !rest.length;
    }).catch(() => {});
    $("td-go").addEventListener("click", () => ask($("td-q").value));
    $("td-q").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ask($("td-q").value); } });
    $("td-table-btn").addEventListener("click", () => {
      const w = $("td-tablewrap"), ms = lastAnswer && lastAnswer.understood.lang === "ms";
      w.hidden = !w.hidden;
      $("td-table-btn").textContent = w.hidden ? (ms ? "Lihat jadual" : "Show table") : (ms ? "Sembunyi jadual" : "Hide table");
      $("td-table-btn").setAttribute("aria-expanded", String(!w.hidden));
    });
    $("td-speak").addEventListener("click", async () => {
      if (!lastAnswer) return;
      const ok = await KAI.speak(lastAnswer.explanation, lastAnswer.understood.lang);
      if (!ok) KAI.toast("Tiada suara pada peranti ini untuk bahasa tersebut.");
    });
    $("td-mic").addEventListener("click", () => {
      const mic = $("td-mic");
      if (stopMic) { stopMic(); return; }
      mic.classList.add("recording");
      stopMic = KAI.listen({
        lang: $("td-lang").value,
        onText: (t) => { $("td-q").value = t; },
        onError: (m) => KAI.toast(m),
        onEnd: (t) => { mic.classList.remove("recording"); stopMic = null; if (t) ask(t); },
      });
      if (!stopMic) mic.classList.remove("recording");
    });
    KAI.heroDemo(demo);
    if (KAI.demo) demo();
    else if (KAI.qs.get("q")) { $("td-q").value = KAI.qs.get("q"); ask(KAI.qs.get("q")); }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();


