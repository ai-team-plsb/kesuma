/* Career Copilot UI v2: upload/paste CV -> POST /api/career/analyse -> summary, agency journey, jobs, gap, courses, profile. */
(function () {
  "use strict";
  const { h, api } = KAI;
  const $ = (id) => document.getElementById(id);
  const root = $("cc");
  const PACE = KAI.demo ? 650 : 280;
  const STEPS = [
    ["Membaca CV", (r) => `${r.parsed.chars.toLocaleString("ms-MY")} aksara`],
    ["Mengesan kemahiran dan pengalaman", (r) => `${r.parsed.skills.length} kemahiran, ${r.parsed.years} tahun`],
    ["Memadankan kod MASCO", (r) => r.masco ? `${r.masco.best.code}` : "tiada padanan"],
    ["Mencari jawatan kosong (data contoh)", (r) => `${r.jobs.length} padanan`],
    ["Mengira jurang kemahiran", (r) => r.gap.length ? r.gap[0].label_ms : "tiada jurang"],
    ["Mencari kursus JTM berdekatan", (r) => r.courses.length ? `${r.courses.length} kursus` : "semak pilihan lain"],
  ];
  let file = null, busy = false, meta = null, bar = null;

  const rm = (n) => "RM" + Number(n).toLocaleString("en-MY");
  const pct = (c) => Math.round(c * 100);
  const chip = (t, cls) => h("span", { class: "cc-tag " + cls }, t);
  const more = (label, ...kids) => h("details", { class: "kai-more plain" }, h("summary", {}, label), ...kids);

  /* Run fn once el is on screen (at once when motion is off), so entrance motion plays where the user is looking. */
  function whenVisible(el, fn) {
    if (KAI.calm() || !("IntersectionObserver" in window)) { fn(); return; }
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { io.disconnect(); fn(); } }, { threshold: 0.4 });
    io.observe(el);
  }

  function setState(s) { root.dataset.state = s; window.CC_STATE = s; }
  function showError(msg) { const e = $("cc-err"); e.textContent = msg || ""; e.hidden = !msg; }

  function setFile(f, label) {
    file = f;
    const d = $("cc-drop");
    d.classList.toggle("has-file", !!f);
    $("cc-drop-t").textContent = f ? (label || f.name) : "Seret CV ke sini atau ketik untuk pilih";
    $("cc-drop-s").textContent = f ? `${Math.max(1, Math.round(f.size / 1024))} KB, sedia dianalisis` : "PDF, DOCX atau TXT, sehingga 5 MB";
  }

  function distText(km, town) {
    if (km == null) return "";
    return km <= 5 ? `Bandar yang sama (${town})` : `~${km} km dari ${town}`;
  }
  function skillLabel(r, id) { return (r._labels && r._labels[id]) || id; }

  /* ------------------------------------------------------------ rendering */
  function renderSummary(r) {
    const b = r.masco && r.masco.best, c = r.courses[0], g = r.gap[0], s = r.short_course;
    $("cc-headline").replaceChildren(
      b ? h("span", {}, "CV anda sepadan dengan ", h("b", {}, `${b.title_ms}`), ` (MASCO ${b.code}).`, " ") : "Kami tidak dapat mengenal pasti pekerjaan daripada CV ini. ",
      r.jobs.length ? `${r.jobs.length} jawatan contoh sepadan, ` : "",
      g ? "satu jurang kemahiran dikesan dan kursus JTM terdekat dicadangkan." : "anda sudah memenuhi kebanyakan syarat.");
    const stats = [];
    const codeEl = h("b", { "data-count": "off" }, b ? b.code : "");
    if (b) stats.push(h("div", { class: "kai-stat red code" }, codeEl, h("span", {}, `${b.title_ms}. Keyakinan ${b.level || ""} ${pct(b.confidence)}%`)));
    stats.push(h("div", { class: "kai-stat green" }, h("b", {}, String(r.jobs.length)), h("span", {}, r.jobs.length ? `kerja sepadan (tertinggi ${r.jobs[0].match}%)` : "kerja sepadan")));
    stats.push(h("div", { class: "kai-stat wide" }, h("b", {}, g ? g.label_ms : "Tiada"), h("span", {}, "Jurang kemahiran utama")));
    if (c) stats.push(h("div", { class: "kai-stat dark wide" }, h("b", {}, `ADTEC JTM ${c.institute.town}`), h("span", {}, `Kursus terdekat, ${c.distance_km <= 5 ? "di bandar anda" : "~" + c.distance_km + " km"}. Ambilan ${c.intake.label} (tarikh sintetik)`)));
    else if (s) stats.push(h("div", { class: "kai-stat dark wide" }, h("b", {}, `ADTEC JTM ${s.institute.town}`), h("span", {}, `Kursus jangka pendek, mula ${s.start.label} (tarikh sintetik)`)));
    $("cc-stats").replaceChildren(...stats);
    if (b) whenVisible(codeEl, () => KAI.roll(codeEl, b.code));
  }

  const JSHORT = {
    myfuturejobs: (r) => `${r.jobs.length} jawatan sepadan, tertinggi ${r.jobs[0] ? r.jobs[0].match : 0}%.`,
    jtm: (r) => r.courses[0] ? `${r.courses[0].name.replace(/ \(Diploma Integrasi\)/, "")}, ambilan ${r.courses[0].intake.label}.` : "Kursus jangka pendek hujung minggu.",
    ptpk: () => "Pinjaman latihan: caj 1% setahun, bayar balik sehingga 60 bulan.",
    perkeso: () => "Elaun mencari kerja 3 hingga 6 bulan, elaun latihan RM10 hingga RM20 sehari.",
  };

  function renderJourney(r) {
    const ol = $("cc-journey");
    ol.classList.remove("go");
    ol.replaceChildren(...r.journey.map((s, i) => h("li", { class: "cc-jstep", "data-agency": s.agency, style: `--i:${i}` },
      h("div", { class: "cc-trk", "aria-hidden": "true" }, h("span", { class: "cc-n" }), h("span", { class: "cc-ln" })),
      h("span", { class: "ag" }, s.name), h("h3", {}, s.title), h("p", {}, (JSHORT[s.agency] || (() => s.text))(r)),
      more("Butiran", h("p", { class: "kai-small", style: "margin:0 0 8px" }, s.text)),
      h("a", { class: "kai-btn ghost small", href: s.url, target: "_blank", rel: "noopener" }, s.cta))));
    whenVisible(ol, () => requestAnimationFrame(() => ol.classList.add("go")));
  }

  function renderJobs(r) {
    const town = r.parsed.location ? r.parsed.location.town : "";
    const box = $("cc-jobs");
    if (!r.jobs.length) { box.replaceChildren(h("p", {}, "Tiada jawatan contoh yang sepadan.")); return; }
    box.replaceChildren(...r.jobs.map((j) => {
      const miss = [...j.missing_required.map((s) => chip(skillLabel(r, s), "miss")), ...j.missing_nice.map((s) => chip(skillLabel(r, s) + " (nilai tambah)", "nice"))];
      const have = j.have.slice(0, 3).map((s) => chip(s, "have"));
      if (j.have.length > 3) have.push(chip(`+${j.have.length - 3}`, "have"));
      const slot = h("span", { class: "cc-ring-slot" });
      whenVisible(slot, () => slot.replaceChildren(KAI.ring(j.match, { size: 56, stroke: 6 })));
      return h("article", { class: "kai-card cc-job", "data-job": j.id },
        h("div", { class: "cc-match" },
          slot,
          h("div", {}, h("h3", {}, j.title), h("div", { class: "emp" }, j.employer))),
        h("div", { class: "cc-sal" }, `${rm(j.salary_min)} - ${rm(j.salary_max)} sebulan`),
        h("div", { class: "cc-line" }, `${j.town}, ${j.state}`, j.distance_km != null ? ` (${distText(j.distance_km, town)})` : ""),
        h("div", { class: "cc-tags" }, ...have),
        miss.length ? h("div", { class: "cc-tags" }, ...miss.slice(0, 2)) : null,
        h("span", { class: "kai-badge", style: "align-self:flex-start" }, "Data contoh"),
        more("Butiran",
          h("div", { class: "cc-detail" },
            h("p", {}, `MASCO ${j.masco}, ${j.masco_title}`),
            h("p", {}, `Padanan: kemahiran ${j.match_parts.kemahiran}%, pekerjaan ${j.match_parts.pekerjaan}%, lokasi ${j.match_parts.lokasi}%, gaji ${j.match_parts.gaji}%.`),
            j.have.length > 3 ? h("div", { class: "cc-tags" }, ...j.have.map((s) => chip(s, "have"))) : null,
            miss.length > 2 ? h("div", { class: "cc-tags" }, ...miss) : null,
            h("p", { class: "kai-muted" }, "Data contoh, bukan iklan sebenar MyFutureJobs. Majikan rekaan."))),
        h("a", { class: "kai-btn navy small push", href: "https://www.myfuturejobs.gov.my/", target: "_blank", rel: "noopener" }, "Cari yang serupa di MyFutureJobs"));
    }));
  }

  function renderGap(r) {
    const box = $("cc-gap");
    if (!r.gap.length) { box.replaceChildren(h("p", { style: "margin:0" }, "Tiada jurang kemahiran ketara untuk tiga jawatan ini.")); return; }
    const n = r.jobs.length, g0 = r.gap[0];
    const main = h("span", { class: "cc-gapchip main" }, h("b", {}, g0.label_ms), h("span", {}, `${g0.jobs.length} daripada ${n} jawatan`));
    whenVisible(main, () => KAI.highlight(main, "200, 14, 47"));
    box.replaceChildren(
      h("div", { class: "cc-gapchips" }, main, ...r.gap.slice(1).map((g) => h("span", { class: "cc-gapchip" }, h("b", {}, g.label_ms), h("span", {}, `${g.jobs.length} daripada ${n} jawatan`)))),
      h("p", { class: "kai-small kai-muted", style: "margin:0" }, `${g0.label_ms} disebut dalam ${g0.jobs.length} daripada ${n} jawatan, ${g0.required_in ? `wajib dalam ${g0.required_in}` : "sebagai nilai tambah"}. Dikira daripada kemahiran yang belum ada dalam CV.`));
  }

  function courseCard(c, i, town, maxKm) {
    let trackEl = null;
    if (c.distance_km != null) {
      const fill = h("i", { style: `width:${Math.max(4, Math.min(100, 100 * (c.distance_km / maxKm)))}%` });
      trackEl = h("span", { class: "track", "aria-hidden": "true" }, fill);
      whenVisible(trackEl, () => { if (!KAI.calm()) fill.animate([{ transform: "scaleX(0)" }, { transform: "none" }], { duration: 900, easing: KAI.EASE, fill: "backwards" }); });
    }
    return h("article", { class: "kai-card cc-course", "data-course": c.id },
      h("div", {}, i === 0 ? h("span", { class: "kai-badge low" }, "Paling dekat") : null, i === 0 ? " " : null, h("span", { class: "kai-badge" }, c.level), " ", h("span", { class: "kai-badge info" }, c.mode)),
      h("h3", {}, c.name),
      h("div", {}, h("b", {}, c.institute.name), h("span", { class: "kai-muted" }, `, ${c.institute.town}, ${c.institute.state}`)),
      h("div", { class: "cc-dist" }, h("span", {}, distText(c.distance_km, town)), trackEl),
      h("div", { class: "cc-intake" }, "Ambilan: ", h("b", {}, c.intake.label), c.intake.in_months === 1 ? " (bulan depan)" : c.intake.in_months > 1 ? ` (${c.intake.in_months} bulan lagi)` : "", " ", h("span", { class: "kai-badge med" }, "tarikh sintetik")),
      h("div", { class: "cc-tags" }, ...c.covers.map((s) => chip("Menutup: " + s, "have"))),
      more("Butiran",
        h("div", { class: "cc-detail" },
          c.blurb ? h("p", {}, c.blurb) : null,
          h("p", { class: "kai-muted" }, [c.duration ? `Tempoh ${c.duration}. ` : "", c.fee + ". ", c.age_rule + "."].join("")),
          c.institute.tel ? h("p", { class: "kai-muted" }, `Tel ${c.institute.tel}`) : null,
          h("p", {}, h("a", { href: c.source, target: "_blank", rel: "noopener" }, "Maklumat kursus"), c.institute.url ? [" | ", h("a", { href: c.institute.url, target: "_blank", rel: "noopener" }, "Laman institut")] : null))),
      h("a", { class: "kai-btn small push", href: c.apply_url, target: "_blank", rel: "noopener" }, "Mohon di UP_TVET"));
  }

  function renderCourses(r) {
    const town = r.parsed.location ? r.parsed.location.town : "";
    const box = $("cc-courses"), moreBox = $("cc-courses-more"), det = $("cc-more-courses");
    det.hidden = true; det.open = false; moreBox.replaceChildren();
    if (!r.courses.length) {
      box.replaceChildren(h("div", { class: "kai-card" }, h("p", { style: "margin:0" }, "Tiada kursus sepenuh masa JTM dalam data prototaip ini yang menutup jurang tersebut. Lihat kursus jangka pendek di bawah atau ", h("a", { href: "https://mohon.tvet.gov.my/awam-kursus/katalog", target: "_blank", rel: "noopener" }, "katalog UP_TVET"), ".")));
    } else {
      const maxKm = Math.max(50, ...r.courses.map((c) => c.distance_km || 0));
      box.replaceChildren(...r.courses.slice(0, 2).map((c, i) => courseCard(c, i, town, maxKm)));
      if (r.courses.length > 2) {
        moreBox.replaceChildren(...r.courses.slice(2).map((c, i) => courseCard(c, i + 2, town, maxKm)));
        $("cc-more-courses-s").textContent = `Lihat ${r.courses.length - 2} lagi`;
        det.hidden = false;
      }
    }
    const s = r.short_course, sb = $("cc-short");
    if (s) {
      sb.replaceChildren(h("article", { class: "kai-card cc-short" },
        h("h3", { style: "margin:0 0 6px;font-size:18px" }, "Kursus jangka pendek (hujung minggu)"),
        h("p", { style: "margin:0 0 8px" }, `${s.institute.name}, ${s.institute.town} (${distText(s.distance_km, town)})`),
        h("div", { class: "cc-intake" }, "Contoh tarikh mula: ", h("b", {}, s.start.label), " ", h("span", { class: "kai-badge med" }, "tarikh sintetik")),
        more("Butiran", h("p", { class: "kai-small", style: "margin:0 0 6px" }, s.text), h("p", { class: "kai-small kai-muted", style: "margin:0" }, s.note)),
        h("a", { class: "kai-btn ghost small", href: s.portal, target: "_blank", rel: "noopener" }, "Senarai kursus jangka pendek JTM")));
    } else sb.replaceChildren();
    if (r.ineligible_courses && r.ineligible_courses.length) {
      sb.append(h("div", { class: "kai-note warn", style: "margin-top:14px" }, `${r.ineligible_courses.length} kursus berdekatan tidak ditunjukkan kerana had umur.`));
    }
  }

  function renderProfile(r) {
    const p = r.parsed;
    const facts = [
      ["Pengalaman", p.years ? `${p.years} tahun` : "Tiada"],
      ["Pendidikan", p.education || "Tiada"],
      ["Lokasi", p.location ? `${p.location.town}, ${p.location.state}` : "Tiada"],
      ["Umur", p.age ? `${p.age} tahun` : "Tiada"],
      ["Status kerja", p.retrenched ? "Diberhentikan" : "Tiada"],
    ];
    $("cc-facts").replaceChildren(...facts.map(([k, v]) => h("div", { class: "cc-fact" }, h("b", {}, k), h("span", {}, v))));
    $("cc-titles").replaceChildren(...(p.titles || []).slice(0, 5).map((t) => h("span", { class: "cc-tt" }, t)));
    const sk = p.skills, box = $("cc-skills");
    let first = true;
    const draw = (all) => {
      const list = all ? sk : sk.slice(0, 8);
      const kids = list.map((s) => h("span", { class: "kai-chip", title: s.label_en }, s.label_ms));
      if (sk.length > 8) kids.push(h("button", { type: "button", class: "kai-chip", onclick: () => draw(!all) }, all ? "tutup" : `lihat semua (${sk.length})`));
      box.replaceChildren(...(kids.length ? kids : [h("span", { class: "kai-muted" }, "Tiada kemahiran dikenali.")]));
      if (first) { first = false; whenVisible(box, () => KAI.stagger(box.querySelectorAll("span.kai-chip"), { from: "scale", gap: 35 })); }
    };
    draw(false);
  }

  function renderNotes(r) {
    const n = $("cc-notes");
    if (r.notes && r.notes.length) { n.replaceChildren(h("b", {}, "Catatan"), h("ul", {}, ...r.notes.map((x) => h("li", {}, x)))); n.hidden = false; } else n.hidden = true;
  }

  function renderSources(r) {
    if (!meta) return;
    const S = meta.sources, a = (u, t) => h("li", {}, t + ": ", h("a", { href: u, target: "_blank", rel: "noopener" }, u));
    const sp = meta.support;
    const b = r.masco && r.masco.best;
    $("cc-sources").replaceChildren(
      h("p", { style: "margin:0" }, `Kod MASCO: ${meta.occupation_count} kumpulan unit (4 digit) daripada MASCO 2020; tajuk 6 digit BM dari e-MASCO. Kemahiran dan alias jawatan ialah pemetaan sendiri prototaip ini. ${meta.vacancy_count} jawatan contoh, ${meta.institute_count} institut dan ${meta.course_count} kursus JTM.`),
      b ? h("p", { style: "margin:6px 0 0" }, "Kod anda: ", h("a", { href: b.source, target: "_blank", rel: "noopener" }, `e-MASCO ${b.code}`)) : null,
      h("ul", {},
        a(S.masco[0], "MASCO 2020 (penerbitan rasmi)"), a(S.masco[1], "Portal e-MASCO"),
        a(S.jtm_institutes, "Institut JTM"), a(S.jtm_courses, "Katalog kursus UP_TVET"), a(S.jtm_intake, "Pengambilan JTM (Januari dan Julai)"),
        a(S.ptpk[0], "PTPK (kadar dan syarat bayar balik)"), a(S.sip[0], "SIP / EIS PERKESO (jenis faedah)"), a(S.sip[1], "Peningkatan faedah SIP (Bernama)"), a(S.hrdcorp[0], "HRD Corp")),
      h("p", { class: "kai-muted", style: "margin:8px 0 0" }, sp.hrdcorp.what_ms + " " + sp.tvet.what_ms),
      h("p", { class: "kai-muted", style: "margin:8px 0 0" }, "Had: jarak ialah anggaran garis lurus. Jawatan kosong, majikan dan tarikh ambilan ialah data sintetik. Semak laman agensi sebelum memohon."));
  }

  function render(r) {
    r._labels = {};
    r.jobs.forEach((j) => [...j.missing_required, ...j.missing_nice].forEach((s) => { r._labels[s] = (meta && meta.skillLabels && meta.skillLabels[s]) || s; }));
    r.gap.forEach((g) => { r._labels[g.id] = g.label_ms; });
    renderSummary(r); renderJourney(r); renderJobs(r); renderGap(r); renderCourses(r); renderProfile(r); renderNotes(r); renderSources(r);
  }

  /* ------------------------------------------------------------ run */
  async function runSteps(promise) {
    const list = $("cc-step-list"), det = $("cc-steps");
    list.replaceChildren(...STEPS.map(([t]) => h("li", {}, h("span", { class: "dot" }, ""), h("span", { class: "t" }, t))));
    det.hidden = false; det.open = true;
    const doc = $("cc-doc"); doc.classList.remove("scan"); void doc.offsetWidth; doc.classList.add("scan");
    bar = KAI.demoBar($("cc-demo-host"), STEPS.length);
    const items = [...list.children];
    let result = null, failed = null;
    promise.then((r) => { result = r; }, (e) => { failed = e; });
    for (let i = 0; i < items.length; i++) {
      items[i].classList.add("now");
      bar.step(i + 1, STEPS[i][0]);
      await KAI.sleep(PACE);
      if (i === 1) { while (!result && !failed) await KAI.sleep(60); if (failed) throw failed; }
      items[i].classList.replace("now", "done");
      items[i].querySelector(".dot").textContent = "\u2713";
      if (result) items[i].querySelector(".t").append(h("span", { class: "res" }, ": " + STEPS[i][1](result)));
    }
    while (!result && !failed) await KAI.sleep(60);
    if (failed) throw failed;
    return result;
  }

  async function analyse() {
    if (busy) return;
    const text = $("cc-text").value.trim();
    if (!file && !text) { showError("Muat naik CV atau tampal teks CV dahulu."); return; }
    busy = true; showError(""); setState("running"); $("cc-go").disabled = true; $("cc-result").hidden = true;
    const fd = new FormData();
    if (file) fd.append("file", file, file.name); else fd.append("text", text);
    fd.append("town", $("cc-town").value || "");
    try {
      KAI.scrollTo($("cc-demo-host"));
      const r = await runSteps(api("/kesuma/api/career/analyse", fd));
      render(r);
      $("cc-result").hidden = false;
      $("cc-steps").open = false;
      bar.done("Selesai. Keputusan di bawah.");
      await KAI.sleep(200);
      KAI.scrollTo($("cc-result"));
      setState("done");
    } catch (e) {
      if (bar) bar.remove();
      $("cc-steps").hidden = true; showError(e.message || "Ralat semasa menganalisis CV. Cuba lagi."); setState("error");
    } finally { busy = false; $("cc-go").disabled = false; }
  }

  async function loadSamplePdf() {
    const r = await fetch("/kesuma/api/career/sample-cv");
    if (!r.ok) throw new Error("CV contoh tidak dapat dimuatkan.");
    const blob = await r.blob();
    setFile(new File([blob], "CV_Aizat_Roslan.pdf", { type: "application/pdf" }), "CV_Aizat_Roslan.pdf (CV contoh, fiksyen)");
    $("cc-text").value = "";
  }

  async function loadSampleText(key) {
    const r = await api("/kesuma/api/career/sample-text/" + key);
    setFile(null);
    $("cc-text").value = r.text;
    $("cc-town").value = "";
  }

  async function runDemo() {
    if (busy) return;
    try {
      setState("running");
      $("cc-result").hidden = true; $("cc-steps").hidden = true; showError("");
      KAI.scrollTo($("cc"));
      await KAI.sleep(400);
      await loadSamplePdf();
      await KAI.sleep(900);
      await analyse();
    } catch (e) { showError(e.message); setState("error"); }
  }

  function bind() {
    const drop = $("cc-drop"), inp = $("cc-file");
    drop.addEventListener("click", (e) => { if (e.target !== inp) inp.click(); });
    drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inp.click(); } });
    ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
    drop.addEventListener("drop", (e) => { const f = e.dataTransfer.files[0]; if (f) { $("cc-text").value = ""; setFile(f); } });
    inp.addEventListener("change", () => { if (inp.files[0]) { $("cc-text").value = ""; setFile(inp.files[0]); } });
    $("cc-text").addEventListener("input", () => { if ($("cc-text").value.trim()) setFile(null); });
    $("cc-go").addEventListener("click", analyse);
    document.querySelectorAll("[data-sample]").forEach((b) => b.addEventListener("click", async () => {
      try { showError(""); if (b.dataset.sample === "pdf") await loadSamplePdf(); else await loadSampleText(b.dataset.sample); await analyse(); }
      catch (e) { showError(e.message); }
    }));
  }

  async function init() {
    bind();
    KAI.heroDemo(runDemo, "Main demo");
    try {
      meta = await api("/kesuma/api/career/meta");
      const sel = $("cc-town");
      meta.towns.forEach((t) => sel.append(h("option", { value: t }, t)));
      const sk = await fetch("/kesuma/api/career/skills").then((r) => r.ok ? r.json() : null).catch(() => null);
      if (sk) meta.skillLabels = sk;
    } catch (e) { /* page still works without meta */ }
    setState("idle");
    if (KAI.demo) runDemo();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();

