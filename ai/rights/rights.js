(function () {
  "use strict";
  const { h, api, sleep } = KAI;
  const $ = (id) => document.getElementById(id);
  const STATES = ["Johor", "Kedah", "Kelantan", "Melaka", "Negeri Sembilan", "Pahang", "Perak", "Perlis", "Pulau Pinang", "Sabah", "Sarawak", "Selangor", "Terengganu", "W.P. Kuala Lumpur", "W.P. Labuan", "W.P. Putrajaya"];

  const Q = {
    work_type: { t: "Bagaimana anda bekerja?", hint: "Pilih yang paling hampir.", opts: [
      ["employee", "Pekerja bergaji", "Ada majikan, gaji bulanan atau harian"],
      ["gig", "Pekerja gig di platform", "Rider, e-panggilan, kerja melalui aplikasi"],
      ["self", "Bekerja sendiri", "Peniaga atau pekerja bebas tanpa platform"],
      ["domestic", "Pekerja domestik", "Bekerja di rumah majikan"]] },
    platform: { t: "Jenis kerja gig anda?", hint: "Kerja yang anda dapat melalui aplikasi atau perjanjian perkhidmatan.", opts: [
      ["delivery", "Penghantaran makanan / barang", "Contoh: rider"],
      ["ehailing", "E-panggilan (e-hailing)", "Pemandu kereta melalui aplikasi"],
      ["other_platform", "Platform digital lain", "Contoh: kerja bebas dalam talian"],
      ["non_platform", "Bukan platform digital", "Contoh: jurugambar, penterjemah, pemuzik"]] },
    nationality: { t: "Status kewarganegaraan anda?", hint: "Akta Pekerja Gig hanya untuk warganegara dan penduduk tetap.", opts: [
      ["citizen", "Warganegara"], ["pr", "Penduduk tetap"], ["foreign", "Pekerja asing"]] },
    state: { t: "Di negeri mana anda bekerja?", hint: "Sabah dan Sarawak ada undang-undang buruh sendiri.", small: true, opts: STATES.map((s) => [s, s]) },
    pay: { t: "Berapa gaji bulanan anda?", hint: "Gaji kasar sebulan sebelum potongan. Pilih atau taip jumlah.", kind: "pay", opts: [
      [1500, "Bawah RM1,700"], [2100, "RM1,700 hingga RM2,500"], [3200, "RM2,500 hingga RM4,000"], [5000, "Lebih RM4,000"]] },
    years: { t: "Berapa lama anda bekerja dengan majikan ini?", hint: "Menentukan hari cuti dan tempoh notis.", opts: [
      [1, "Kurang 2 tahun"], [3, "2 hingga 5 tahun"], [6, "5 tahun atau lebih"]] },
    hours: { t: "Berapa jam anda bekerja seminggu?", hint: "Jam kerja biasa, tidak termasuk lebih masa.", opts: [
      [40, "40 jam atau kurang"], [45, "45 jam"], [48, "48 jam (6 hari x 8 jam)"], [54, "Lebih 48 jam"]] },
    age: { t: "Umur anda?", hint: "SIP melindungi pekerja berumur 18 hingga bawah 60 tahun.", opts: [
      [17, "Bawah 18"], [30, "18 hingga 39"], [48, "40 hingga 56"], [58, "57 hingga 59"], [62, "60 atau lebih"]] },
    ended: { t: "Adakah anda baru dibuang kerja atau akaun dinyahaktif?", hint: "Jika ya, kami kira baki hari yang anda ada untuk bertindak.", kind: "ended", opts: [
      ["no", "Tidak"], ["yes", "Ya"]] },
  };
  const ICON = {
    "work_type:employee": "\uD83D\uDCBC", "work_type:gig": "\uD83D\uDEF5", "work_type:self": "\uD83C\uDFEA", "work_type:domestic": "\uD83C\uDFE0",
    "platform:delivery": "\uD83C\uDF54", "platform:ehailing": "\uD83D\uDE97", "platform:other_platform": "\uD83D\uDCBB", "platform:non_platform": "\uD83C\uDFA8",
    "nationality:citizen": "\uD83C\uDDF2\uD83C\uDDFE", "nationality:pr": "\uD83E\uDEAA", "nationality:foreign": "\uD83C\uDF0F",
    "pay:1500": "\uD83D\uDCB5", "pay:2100": "\uD83D\uDCB5", "pay:3200": "\uD83D\uDCB0", "pay:5000": "\uD83D\uDCB0",
    "years:1": "\uD83C\uDF31", "years:3": "\uD83D\uDCC5", "years:6": "\uD83C\uDFC5",
    "hours:40": "\u23F1\uFE0F", "hours:45": "\u23F1\uFE0F", "hours:48": "\u23F0", "hours:54": "\uD83D\uDD25",
    "ended:no": "\uD83D\uDC4D", "ended:yes": "\u26A0\uFE0F",
  };
  const KEY = { pay: "monthly_pay", years: "years", hours: "hours_week", age: "age", ended: "ended_on", platform: "platform", nationality: "nationality", state: "state", work_type: "work_type" };

  function path(a) {
    const wt = a.work_type;
    if (!wt) return ["work_type"];
    if (wt === "gig") return ["work_type", "platform", "nationality", "state", "ended"];
    if (wt === "self") return ["work_type", "nationality", "state"];
    if (wt === "domestic") return ["work_type", "nationality", "state", "pay", "years", "ended"];
    return ["work_type", "nationality", "state", "pay", "years", "hours", "age", "ended"];
  }

  const C_WINDOW = 60; // days allowed to file a dismissal representation (IR Act s.20(1a))
  let answers = {}, idx = 0, last = null, token = 0, demoMode = false, bar = null;

  function render() {
    const steps = path(answers);
    const qid = steps[idx];
    const q = Q[qid];
    $("rt-step").textContent = steps.length > 1 ? `Soalan ${idx + 1} daripada ${steps.length}` : "Soalan 1";
    const pct = steps.length > 1 ? Math.round((idx / steps.length) * 100) : 0;
    $("rt-bar-fill").style.width = pct + "%";
    $("rt-bar").setAttribute("aria-valuenow", pct);
    $("rt-q").textContent = q.t;
    $("rt-hint").textContent = q.hint || "";
    $("rt-back").disabled = idx === 0 || demoMode;
    const box = $("rt-opts");
    box.className = "rt-opts" + (q.small ? " small" : "");
    box.replaceChildren(...q.opts.map(([v, text, sub]) => {
      const cur = answers[KEY[qid]];
      const on = qid === "ended" ? (cur ? v === "yes" : (cur === null && v === "no")) : String(cur) === String(v);
      const ic = ICON[`${qid}:${v}`];
      return h("button", { type: "button", class: "rt-opt" + (on ? " on" : ""), "data-v": v, "aria-pressed": on ? "true" : "false", onclick: () => pick(qid, v) },
        ic ? h("span", { class: "ic", "aria-hidden": "true" }, ic) : null,
        h("span", { class: "tx" }, text, sub ? h("small", {}, sub) : null));
    }));
    const ex = $("rt-extra");
    ex.replaceChildren();
    if (q.kind === "pay") {
      ex.append(h("label", { class: "kai-label", for: "rt-pay" }, "Atau taip jumlah tepat (RM)"),
        h("div", { class: "kai-row" },
          h("input", { class: "kai-input", id: "rt-pay", type: "number", min: "0", max: "100000", inputmode: "numeric", value: answers.monthly_pay ?? "" }),
          h("button", { class: "kai-btn navy", type: "button", onclick: () => {
            const v = $("rt-pay").value; if (v === "") return KAI.toast("Taip atau pilih gaji anda."); advance(qid, Number(v)); } }, "Seterusnya")));
    }
    if (q.kind === "ended" && answers.ended_on) showDate();
  }

  function showDate() {
    const ex = $("rt-extra");
    const today = new Date().toISOString().slice(0, 10);
    const quick = (d) => { const x = new Date(); x.setDate(x.getDate() - d); return x.toISOString().slice(0, 10); };
    ex.replaceChildren(h("label", { class: "kai-label", for: "rt-date" }, "Bila tarikhnya?"),
      h("input", { class: "kai-input", id: "rt-date", type: "date", max: today, value: answers.ended_on && answers.ended_on !== true ? answers.ended_on : "" }),
      h("div", { class: "kai-row kai-scroll-x", style: "margin-top:10px" },
        [[7, "Seminggu lalu"], [30, "Sebulan lalu"], [50, "50 hari lalu"]].map(([d, t]) => h("button", { type: "button", class: "kai-chip", onclick: () => { $("rt-date").value = quick(d); } }, t))),
      h("div", { class: "kai-row", style: "margin-top:12px" }, h("button", { class: "kai-btn navy", type: "button", onclick: () => {
        const v = $("rt-date").value; if (!v) return KAI.toast("Pilih tarikh."); advance("ended", v); } }, "Seterusnya")));
  }

  // Slide the question like a card: next leaves left and the new one enters from the right; back is the reverse.
  let slideId = 0;
  function go(dir) {
    const my = ++slideId;
    if (KAI.calm()) return render();
    const el = $("rt-slide");
    const out = el.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: `translateX(${-dir * 16}px)` }], { duration: 140, easing: KAI.EASE, fill: "forwards" });
    out.finished.then(() => {
      out.cancel();
      if (my !== slideId) return;
      render();
      el.animate([{ opacity: 0, transform: `translateX(${dir * 16}px)` }, { opacity: 1, transform: "none" }], { duration: 160, easing: KAI.EASE });
    }).catch(() => {});
  }

  function pick(qid, v) {
    const tile = [...document.querySelectorAll(".rt-opt")].find((b) => b.dataset.v === String(v));
    if (tile) { $("rt-opts").classList.add("chosen"); tile.classList.add("on"); tile.setAttribute("aria-pressed", "true"); }
    if (qid === "ended") {
      if (v === "no") return advance(qid, null);
      answers.ended_on = true; render(); return;
    }
    advance(qid, v);
  }

  function advance(qid, v) {
    if (qid === "work_type" && answers.work_type !== v) answers = {};
    answers[KEY[qid]] = v;
    if (qid === "pay") answers.monthly_pay = Number(v);
    const steps = path(answers);
    if (idx + 1 >= steps.length) return finish();
    idx++;
    go(1);
  }

  function back() { if (idx > 0) { idx--; go(-1); } }

  async function finish() {
    const a = { ...answers };
    if (a.ended_on === true || a.ended_on === null) delete a.ended_on;
    $("rt-start").hidden = true;
    $("rt-loading").hidden = false;
    if (bar) bar.step(6, "menyemak undang-undang");
    try {
      const [r] = await Promise.all([api("/kesuma/api/rights/check", { answers: a }), sleep(demoMode ? 900 : 250)]);
      last = { answers: a, result: r };
      showResult(r);
    } catch (e) {
      $("rt-loading").hidden = true; $("rt-start").hidden = false;
      KAI.toast("Ralat: " + e.message + ". Cuba lagi.");
    }
  }

  // ----- result -----
  const BADGE = { ok: ["low", "Sesuai"], check: ["med", "Semak"], warn: ["high", "Amaran"] };
  const fmt = (n) => "RM" + Number(n).toLocaleString("en-MY", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const MONEY = new Set(["gaji_sebulan", "kadar_biasa_sehari", "kadar_sejam", "lebih_masa_hari_biasa_sejam", "hari_rehat_separuh_hari", "hari_rehat_sehari_penuh", "hari_rehat_lebih_masa_sejam", "cuti_umum_tambahan_sehari", "cuti_umum_lebih_masa_sejam", "gaji_minimum_sebulan", "gaji_minimum_sejam", "gaji_anda", "kurang_sebulan"]);
  const NAMES = {
    gaji_sebulan: "Gaji sebulan", kadar_sejam: "Kadar sejam anda", lebih_masa_hari_biasa_sejam: "Lebih masa hari biasa (1.5x), sejam",
    hari_rehat_separuh_hari: "Hari rehat: separuh hari kerja", hari_rehat_sehari_penuh: "Hari rehat: lebih separuh hari", hari_rehat_lebih_masa_sejam: "Hari rehat: lebih masa (2x), sejam",
    cuti_umum_tambahan_sehari: "Cuti umum: tambahan (2 hari gaji)", cuti_umum_lebih_masa_sejam: "Cuti umum: lebih masa (3x), sejam",
    gaji_minimum_sebulan: "Gaji minimum sebulan", gaji_minimum_sejam: "Gaji minimum sejam", gaji_anda: "Gaji anda", kurang_sebulan: "Kurang sebulan",
    cuti_tahunan_hari: "Cuti tahunan (hari)", cuti_sakit_hari: "Cuti sakit (hari)", cuti_sakit_hospital_hari: "Cuti sakit hospital (hari)",
    cuti_bersalin_hari: "Cuti bersalin (hari)", cuti_paterniti_hari: "Cuti paterniti (hari)", notis_minggu: "Notis penamatan (minggu)",
    jam_seminggu_anda: "Jam seminggu anda", had_jam_seminggu: "Had jam seminggu", baki_hari: "Baki hari", hari_berlalu: "Hari berlalu",
    bayaran_dalam_hari: "Bayaran selepas kerja siap (hari)", gantung_maks_hari: "Gantung akaun maksimum (hari)",
    aduan_dalaman_hari: "Aduan dalaman diselesaikan dalam (hari)", rayuan_hari: "Rayuan selepas award (hari)", kadar_caruman: "Potongan PERKESO",
  };
  const rows = (nums) => Object.entries(nums || {}).filter(([k]) => NAMES[k]).map(([k, v]) => [NAMES[k], MONEY.has(k) ? fmt(v) : String(v)]);
  const telHref = (p) => "tel:" + p.replace(/[^\d+]/g, "");

  function card(s) {
    const [bc, bt] = BADGE[s.status];
    const r = rows(s.numbers);
    return h("article", { class: `kai-card rt-card ${s.status}`, "data-id": s.id },
      h("div", { class: "rt-card-top" }, h("span", { class: "kai-badge " + bc }, bt),
        s.key ? h("span", { class: "rt-key" }, h("b", {}, s.key.value), h("small", {}, s.key.label)) : null),
      h("h3", {}, s.title),
      h("p", { class: "rt-short" }, s.short),
      h("details", { class: "kai-more plain" }, h("summary", {}, "Lihat butiran"),
        h("div", {},
          h("p", {}, s.what_you_get),
          r.length ? h("table", { class: "rt-nums" }, h("tbody", {}, r.map(([a, b]) => h("tr", {}, h("td", {}, a), h("td", {}, b))))) : null,
          s.action ? h("p", { class: "act" }, "Apa perlu dibuat: " + s.action) : null,
          h("div", { class: "rt-basis" }, h("b", {}, "Asas undang-undang"),
            h("ul", {}, s.basis.map((b) => h("li", {}, `${b.act}, ${b.section} `, h("a", { href: b.url, target: "_blank", rel: "noopener" }, "[sumber]"))))))));
  }

  function route(rt) {
    if (!rt) return null;
    return h("div", { class: "kai-card rt-route", id: "rt-route" },
      h("h3", { class: "kai-section-title" }, rt.title),
      h("ol", { class: "kai-stepper rt-stepper" }, rt.steps.map((s, i) => h("li", { class: i === 0 ? "now" : "" }, h("b", {}, s.title), h("small", {}, s.sub)))),
      h("details", { class: "kai-more plain" }, h("summary", {}, "Lihat butiran setiap langkah"),
        h("div", {}, h("ol", { class: "kai-steps" }, rt.steps.map((s) => h("li", {}, h("b", {}, s.title + ": "), s.note))),
          h("div", { class: "rt-basis" }, h("ul", {}, rt.basis.map((b) => h("li", {}, `${b.act}, ${b.section} `, h("a", { href: b.url, target: "_blank", rel: "noopener" }, "[sumber]"))))))));
  }

  function contact(c) {
    return h("div", { class: "kai-card rt-contact" },
      h("a", { class: "nm", href: c.url, target: "_blank", rel: "noopener" }, c.name),
      h("div", { class: "why" }, c.reason),
      h("div", { class: "kai-row" },
        c.phone ? h("a", { class: "kai-btn ghost small", href: telHref(c.phone) }, "\u260E " + c.phone) : null,
        c.email ? h("a", { class: "kai-btn ghost small", href: "mailto:" + c.email }, "\u2709 E-mel") : null,
        !c.phone && !c.email ? h("a", { class: "kai-btn ghost small", href: c.url, target: "_blank", rel: "noopener" }, "Laman web") : null));
  }

  function actions(p, complaint, compact) {
    const acts = [h("button", { class: "kai-btn", id: compact ? "rt-pdf" : "rt-pdf2", type: "button", onclick: downloadPdf }, "Muat turun PDF"),
      h("a", { class: "kai-btn navy", href: complaint, id: compact ? "rt-complain" : null }, "Buat aduan")];
    if (!compact) {
      if (p.work_type === "gig" || p.work_type === "self") acts.push(h("a", { class: "kai-btn ghost", href: "/kesuma/tpg/", target: "_blank", rel: "noopener" }, "Tribunal Pekerja Gig"));
      acts.push(h("a", { class: "kai-btn ghost", href: "https://www.perkeso.gov.my/", target: "_blank", rel: "noopener" }, "PERKESO"));
    }
    acts.push(h("button", { class: "kai-btn ghost", type: "button", onclick: restart }, "Mula semula"));
    return h("div", { class: "kai-row rt-actions" }, acts);
  }

  function showResult(r) {
    $("rt-loading").hidden = true;
    const el = $("rt-result");
    el.hidden = false;
    const p = r.profile;
    const complaint = "/kesuma/kesuma-ai/aduan?text=" + encodeURIComponent(r.complaint_text) + "&lang=ms";
    const banners = r.deadlines.map((d) => {
      if (d.days_left == null) return h("div", { class: "rt-banner", role: "alert" }, h("div", {}, h("strong", {}, d.label), h("div", { class: "kai-small" }, d.note)));
      const gone = d.days_left < 0, hot = gone || d.days_left <= 14;
      const mk = () => KAI.ring(gone ? 0 : (d.days_left / C_WINDOW) * 100, { size: 76, stroke: 8, color: hot ? "var(--kai-red)" : "var(--kai-amber)", label: gone ? "Tamat" : `${d.days_left} hari` });
      const slot = h("div", { class: "rt-ring-slot" }, KAI.calm() ? mk() : null);
      if (!KAI.calm()) setTimeout(() => slot.append(mk()), 450);
      return h("div", { class: "rt-banner" + (hot ? " red" : ""), id: "rt-deadline", role: "alert" }, slot,
        h("div", {}, h("strong", {}, "Tarikh akhir: " + d.label), h("div", {}, gone ? `Tamat ${-d.days_left} hari lalu (${d.date}). ${d.note}.` : `Hingga ${d.date}. ${d.note}.`)));
    });
    const stats = r.stats.length ? h("div", { class: "kai-stats rt-stats" }, r.stats.map((s) => h("div", { class: "kai-stat " + (s.tone || "") }, h("b", {}, s.value), h("span", {}, s.label)))) : null;
    const headCard = h("div", { class: "kai-card accent rt-hero", id: "rt-head" },
      h("div", { class: "kai-row" }, h("span", { class: "kai-badge " + (p.warnings ? "high" : "low") }, p.warnings ? `${p.warnings} perkara perlu perhatian` : "Tiada amaran"),
        h("span", { class: "kai-badge info" }, `Disemak ${r.verified_on}`)),
      h("h2", { class: "rt-verdict" }, p.headline),
      h("p", { class: "kai-muted rt-sub" }, `${p.label}, ${p.state}. Undang-undang utama: ${p.law}.`),
      ...banners, stats, actions(p, complaint, true));
    const frag = [headCard, route(r.route),
      h("h3", { class: "kai-section-title" }, "Hak anda"),
      h("div", { class: "rt-cards" }, r.sections.map(card)),
      h("h3", { class: "kai-section-title" }, "Hubungi"),
      h("div", { class: "rt-contacts" }, r.contacts.map(contact)),
      actions(p, complaint, false),
      h("p", { class: "kai-muted kai-small" }, "Ringkasan am berdasarkan jawapan anda, bukan nasihat guaman. Prototaip KESUMA AI.")];
    el.replaceChildren(...frag.filter(Boolean));
    KAI.scrollTo(headCard);
    motionIn(el, headCard);
    if (bar) bar.done("Demo selesai: rider dilindungi Akta Pekerja Gig 2025. Muat turun PDF di atas.");
    if (demoMode) setTimeout(() => KAI.highlight($("rt-pdf")), 1100);
  }

  // Result arrives in order: card, verdict, details, numbers (count up), actions; then cards reveal on scroll.
  function motionIn(el, headCard) {
    const stats = headCard.querySelector(".rt-stats");
    KAI.stagger([headCard, headCard.querySelector(".rt-verdict"), headCard.querySelector(".rt-sub"), headCard.querySelector(".kai-row"),
      ...headCard.querySelectorAll(".rt-banner"), stats, headCard.querySelector(".rt-actions")].filter(Boolean), { gap: 70, dur: 350 });
    if (stats) stats.querySelectorAll(".kai-stat b").forEach((b, i) => KAI.countUp(b, { delay: 450 + i * 70 }));
    KAI.reveal([...el.querySelectorAll(".rt-card"), ...el.querySelectorAll(".rt-contact"), ...el.querySelectorAll(".rt-route")]);
    sweepRoute(el.querySelector(".rt-route"));
  }

  // The claim route marks its steps one by one (~180 ms apart), then settles on step 1.
  function sweepRoute(routeEl) {
    if (!routeEl || KAI.calm()) return;
    const lis = [...routeEl.querySelectorAll(".rt-stepper li")];
    const io = new IntersectionObserver((en) => {
      if (!en[0].isIntersecting) return;
      io.disconnect();
      lis.forEach((l) => l.classList.remove("now"));
      lis.forEach((l, i) => setTimeout(() => l.classList.add("done"), 350 + i * 180));
      setTimeout(() => { lis.forEach((l) => l.classList.remove("done")); lis[0].classList.add("now"); }, 350 + lis.length * 180 + 500);
    }, { threshold: 0.6 });
    io.observe(routeEl);
  }

  async function downloadPdf(ev) {
    const b = ev.currentTarget;
    b.disabled = true;
    try {
      const r = await fetch("/kesuma/api/rights/pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ answers: last.answers }) });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const url = URL.createObjectURL(await r.blob());
      const a = h("a", { href: url, download: "semak-hak-saya.pdf" });
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
      KAI.toast("PDF dimuat turun.");
    } catch (e) { KAI.toast("Ralat PDF: " + e.message); }
    b.disabled = false;
  }

  function reset() {
    token++; slideId++; demoMode = false; answers = {}; idx = 0; last = null; bar = null;
    $("rt-demo-slot").replaceChildren();
    $("rt-result").hidden = true; $("rt-loading").hidden = true; $("rt-start").hidden = false;
  }
  function restart() { reset(); render(); KAI.scrollTo($("rights-app")); }

  // ----- demo: food-delivery rider -----
  async function demo() {
    reset();
    const my = ++token;
    demoMode = true;
    bar = KAI.demoBar($("rt-demo-slot"), 6);
    render();
    KAI.scrollTo($("rights-app"));
    const script = [["work_type", "gig", "pekerja gig di platform"], ["platform", "delivery", "penghantaran makanan"], ["nationality", "citizen", "warganegara"], ["state", "Selangor", "negeri Selangor"], ["ended", "no", "tiada pembuangan kerja"]];
    for (const [i, [qid, v, txt]] of script.entries()) {
      bar.step(i + 1, "pilih " + txt);
      await sleep(800); if (my !== token) return;
      const btn = [...document.querySelectorAll(".rt-opt")].find((b) => b.dataset.v === String(v));
      if (btn) { btn.classList.add("on"); btn.setAttribute("aria-pressed", "true"); }
      await sleep(550); if (my !== token) return;
      pick(qid, v);
    }
  }

  $("rt-back").addEventListener("click", back);
  KAI.heroDemo(demo, "Main demo");
  if (KAI.demo) demo(); else render();
})();
