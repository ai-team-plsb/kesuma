/* Aduan Pintar v2: 1 Ceritakan, 2 Semak & lengkapkan, 3 Hantar & jejak. */
(function () {
  "use strict";
  const { h, api, esc, qs, sleep } = KAI;
  const $ = (id) => document.getElementById(id);
  const DEMO_TEXT = "Dah 3 bulan gaji tak masuk, majikan tak jawab call";
  const EXAMPLES = [
    ["Gaji tak masuk", DEMO_TEXT],
    ["Kena buang kerja", "Kena buang kerja semalam tanpa notis, saya kerja di Kilang Maju Sdn Bhd, Shah Alam"],
    ["Pasport ditahan", "My boss holds my passport and won't let me leave the hostel"],
    ["Kemalangan kerja", "Terjatuh dari scaffold di tapak bina di Johor Bahru, kaki patah"],
    ["OT tak dibayar", "OT tak dibayar 2 bulan, kerja 12 jam sehari di Kuching"],
    ["中文", "老板拖欠我三个月工资"],
    ["বাংলা", "আমার মালিক ৩ মাস ধরে বেতন দিচ্ছে না"],
  ];
  const SAMPLE_PERSON = { rqName: "Ahmad bin Ali (data contoh)", rqDocTyp: "NRIC No.", rqDocNo: "900101105555", rqGender: "Lelaki", rqNation: "Malaysia", rqMobile: "012-3456789", rqEmail: "contoh@example.com" };
  const FILL_ORDER = ["cpTyp", "cpSubject", "cpDetail", "cpExpResult", "cpTarget1", "cpTarget2", "rqOccp", "rqState", "rqCountry"];
  const FULL = ["cpSubject", "cpDetail", "cpExpResult", "cpTarget1", "cpTarget2", "rqName", "rqAddr"];
  const URG = { tinggi: ["high", "TINGGI"], sederhana: ["med", "SEDERHANA"], biasa: ["low", "BIASA"] };

  let sispaa = null, analysis = null, busy = false, stopMic = null, poll = null, submitted = null, bar = null;
  const money = (v) => "RM" + Number(v).toLocaleString("en-MY", { minimumFractionDigits: 2 });

  // ---- stepper -------------------------------------------------------------------------------------
  function setStep(n) {
    [...$("cmp-stepper").children].forEach((li, i) => { li.className = i < n - 1 ? "done" : i === n - 1 ? "now" : ""; if (i === n - 1) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current"); });
  }

  // ---- setup ---------------------------------------------------------------------------------------
  const langSel = $("cmp-lang");
  KAI.LANGS.forEach((l) => langSel.append(h("option", { value: l.code }, l.short)));
  EXAMPLES.forEach(([label, text]) => $("cmp").querySelector(".cmp-chips").append(h("button", { class: "kai-chip", type: "button", onclick: () => { $("cmp-text").value = text; run(); } }, label)));

  function buildForm() {
    const f = $("cmp-form");
    f.textContent = "";
    let section = "";
    for (const fd of sispaa.fields) {
      if (fd.section !== section) {
        section = fd.section;
        f.append(h("h4", {}, section === "aduan" ? "Aduan" : "Butiran peribadi"));
      }
      const id = "f-" + fd.name;
      let el;
      if (fd.kind === "select") {
        el = h("select", { id, name: fd.name, class: "kai-select" }, h("option", { value: "" }, "- Pilih -"), (sispaa.options[fd.name] || []).map((o) => h("option", { value: o }, o)));
      } else if (fd.kind === "textarea") {
        el = h("textarea", { id, name: fd.name, class: "kai-textarea", rows: fd.name === "cpDetail" ? 10 : 3 });
      } else {
        el = h("input", { id, name: fd.name, class: "kai-input", type: "text" });
      }
      el.addEventListener("input", () => syncNeed(fd.name));
      el.addEventListener("change", () => syncNeed(fd.name));
      f.append(h("div", { class: "kai-field" + (FULL.includes(fd.name) ? " full" : ""), id: "w-" + fd.name }, h("label", { class: "kai-label", for: id }, fd.label, fd.required ? h("span", { class: "req" }, " *") : ""), el));
    }
  }
  function syncNeed(name) {
    const w = $("w-" + name), el = $("f-" + name);
    if (!w || !el) return;
    if (el.value) { el.classList.remove("manual"); w.querySelector(".cmp-need")?.remove(); }
  }
  async function loadSispaa() { if (!sispaa) { sispaa = await api("/kesuma/api/complaints/sispaa"); buildForm(); } }

  // ---- analysis ------------------------------------------------------------------------------------
  async function showProgress(promise, pace) {
    const ol = $("cmp-progress");
    ol.hidden = false; ol.textContent = "";
    $("cmp-route").hidden = true;
    const items = ["Mengesan bahasa", "Mengenal pasti jenis masalah", "Memilih agensi yang betul", "Menilai tahap segera"].map((t) => h("li", {}, t + "..."));
    items.forEach((li) => ol.append(li));
    const route = $("cmp-route");
    route.hidden = false; route.classList.remove("picked"); route.textContent = "";
    const chips = {};
    [["jtk", "JTK"], ["jppm", "JPPM"], ["jkkp", "JKKP"], ["perkeso", "PERKESO"]].forEach(([k, t]) => { chips[k] = h("span", { class: "kai-chip" }, t); route.append(chips[k]); });
    const data = await promise;
    const lines = [
      `Bahasa dikesan: <b>${esc(KAI.lang(data.lang).label)}</b>`, `Jenis masalah: <b>${esc(data.category_label)}</b>`,
      `Agensi: <b>${esc(data.agency_label)}</b>`, `Tahap segera: <b>${URG[data.urgency][1]}</b>`,
    ];
    for (let i = 0; i < items.length; i++) {
      await sleep(pace); items[i].innerHTML = lines[i]; items[i].classList.add("ok"); items[i].prepend(KAI.tick());
      if (i === 2) { // one chip lights, the others dim
        const key = /^jtk/.test(data.agency) ? "jtk" : data.agency;
        if (!chips[key]) { chips[key] = h("span", { class: "kai-chip" }, data.agency_label); route.append(chips[key]); KAI.stagger([chips[key]], { from: "scale", gap: 0 }); }
        chips[key].classList.add("lit"); route.classList.add("picked");
      }
    }
    return data;
  }

  async function run(opts = {}) {
    if (busy) return;
    const text = $("cmp-text").value.trim();
    if (text.length < 3) { KAI.toast("Sila ceritakan masalah anda dahulu."); $("cmp-text").focus(); return; }
    busy = true; $("cmp-go").disabled = true;
    stopPoll(); submitted = null; $("cmp-track").hidden = true; setStep(1);
    try {
      await loadSispaa();
      const body = { text }; const q = $("cmp-lang").dataset.manual; if (q) body.lang = q;
      const data = await showProgress(api("/kesuma/api/complaints/analyse", body), opts.pace || 380);
      analysis = data;
      $("cmp-lang").value = data.lang;
      await renderResult(data);
      $("cmp-result").hidden = false;
      setStep(2);
      opts.onShown && opts.onShown();
      KAI.scrollTo($("cmp-agency"));
      KAI.stagger(document.querySelectorAll("#cmp-docs .cmp-doc"), { gap: 60, delay: 250 });
      const badge = $("cmp-agency").querySelector(".kai-badge.big");
      if (badge && data.urgency !== "biasa") setTimeout(() => KAI.highlight(badge, data.urgency === "tinggi" ? "200, 14, 47" : "180, 83, 9"), 450);
      await sleep(500);
      await fillForm(data, opts.fillSpeed);
      if (opts.demo) await fillSample();
      $("cmp-send").disabled = false;
      $("cmp-send-note").textContent = opts.demo ? "Butiran peribadi dalam demo ialah data contoh." : "Isi ruang \"Perlu diisi\", kemudian hantar.";
    } catch (e) {
      $("cmp-progress").hidden = false;
      $("cmp-progress").replaceChildren(h("li", { style: "list-style:none;padding:0" }, h("div", { class: "kai-note danger", role: "alert" }, e.message || "Ralat semasa menganalisis. Cuba lagi.")));
    } finally { busy = false; $("cmp-go").disabled = false; }
  }

  function row(label, val) { return h("div", {}, h("b", {}, label + ": "), val); }
  function link(href, text) { return h("a", { href, target: "_blank", rel: "noopener" }, text || href); }
  const agCache = {};
  async function fetchAgency(id) { return agCache[id] || (agCache[id] = await api("/kesuma/api/complaints/agency/" + id)); }
  const firstSentence = (s) => (s.split(/(?<=\.)\s/)[0] || s);

  function statsFor(a) {
    const f = a.facts, out = [];
    if (f.duration) out.push(["red", f.duration.text, a.category === "gaji_tidak_dibayar" ? "gaji tertunggak" : "tempoh disebut"]);
    if (f.estimated_unpaid_rm) out.push(["", money(f.estimated_unpaid_rm), "anggaran tertunggak"]);
    else if (f.amount_rm) out.push(["", money(f.amount_rm), "jumlah disebut"]);
    if (a.days_left != null && a.days_left >= 0) out.push(["red", String(a.days_left) + " hari", "baki had 60 hari"]);
    if (f.contact_attempts && f.contact_attempts.length) out.push(["sm", /tidak menjawab/.test(f.contact_attempts[0]) ? "Tiada jawapan" : "Sudah hubungi", /tidak menjawab/.test(f.contact_attempts[0]) ? "majikan tidak menjawab" : "majikan"]);
    if (f.workers_affected) out.push(["", f.workers_affected === "ramai" ? "Ramai" : String(f.workers_affected), "pekerja terjejas"]);
    if (f.location) out.push(["sm", f.location, "lokasi"]);
    if (f.employer) out.push(["sm", f.employer, "pihak yang diadu"]);
    return out.slice(0, 4);
  }

  function renderResult(a) {
    $("cmp-send").disabled = true;
    const u = URG[a.urgency];
    const card = $("cmp-agency");
    card.replaceChildren(KAI.skeleton(3));
    const agencyShown = fetchAgency(a.agency).then((ag) => {
      const meta = h("div", { class: "cmp-meta" });
      meta.append(h("div", { class: "kai-muted" }, ag.scope_ms));
      if (ag.phone) meta.append(row("Telefon", ag.phone));
      if (ag.email) meta.append(row("E-mel", link("mailto:" + ag.email, ag.email)));
      if (ag.address) meta.append(row("Alamat", ag.address));
      if (ag.complaint_url) meta.append(row("Saluran aduan", link(ag.complaint_url)));
      if (ag.url) meta.append(row("Laman web", link(ag.url)));
      meta.append(h("div", { class: "kai-muted kai-small" }, "Sumber hubungan: " + (ag.source || "laman rasmi agensi").split(" ; ")[0]));
      if (ag.note_ms) meta.append(h("div", { class: "kai-note warn kai-small" }, ag.note_ms));
      a.secondary && a.secondary.forEach((s) => meta.append(h("div", {}, "Juga berkaitan: ", s.category_label, " \u2192 ", h("b", {}, s.agency_label))));
      meta.append(h("div", {}, h("b", {}, "Sebab penuh: "), a.agency_reason));
      const stats = statsFor(a);
      card.replaceChildren(
        h("div", { class: "cmp-top-head" }, h("span", { class: "kai-badge info" }, "Dihantar ke"), h("span", { class: "kai-badge" }, a.category_label)),
        h("h3", {}, ag.name_ms + " (" + ag.short + ")"),
        h("p", { class: "cmp-reason" }, firstSentence(a.agency_reason)),
        h("div", { class: "cmp-urgline" }, h("span", { class: "kai-badge big " + u[0], title: "Tahap segera" }, "Segera: " + u[1]), h("span", { class: "t" }, a.urgency_reasons[0])),
        stats.length ? h("div", { class: "kai-stats" }, stats.map(([c, b, s]) => h("div", { class: "kai-stat " + (c === "sm" ? "cmp-stat-sm" : c) }, h("b", {}, b), h("span", {}, s)))) : null,
        h("details", { class: "kai-more" }, h("summary", {}, "Hubungan dan sumber agensi"), meta),
      );
    }).catch(() => card.replaceChildren(h("div", { class: "kai-note danger", role: "alert" }, "Maklumat agensi tidak dapat dimuatkan.")));

    // documents
    const docs = $("cmp-docs");
    const count = h("span", { class: "cmp-count" }, `0/${a.documents.length} dokumen`);
    docs.replaceChildren(h("div", { class: "cmp-docs-head" }, h("h3", {}, "Dokumen untuk dimuat naik"), count),
      h("p", { class: "kai-muted kai-small", style: "margin:4px 0 4px" }, "Fail kekal dalam pelayar anda, tidak dihantar (prototaip)."));
    const dbar = h("div", { class: "cmp-docbar", "aria-hidden": "true" }, h("i"));
    docs.append(dbar);
    const upd = () => { const n = docs.querySelectorAll(".cmp-doc.has").length; count.textContent = `${n}/${a.documents.length} dokumen`; dbar.firstChild.style.setProperty("--p", n / a.documents.length); };
    a.documents.forEach((d, i) => {
      const lab = h("span", {}, "Muat naik");
      const inp = h("input", { type: "file", id: "doc" + i, "aria-label": "Muat naik " + d.name });
      const drop = h("label", { class: "kai-drop", for: "doc" + i }, lab, inp);
      const rowEl = h("div", { class: "cmp-doc" }, h("div", { class: "nm" }, d.name), drop, h("div", { class: "why" }, d.why));
      const set = (fl) => {
        rowEl.classList.toggle("has", !!fl); drop.classList.toggle("has-file", !!fl); lab.textContent = fl ? fl.name : "Muat naik";
        drop.querySelector(".kai-tick")?.remove(); if (fl) drop.prepend(KAI.tick());
        upd();
      };
      inp.addEventListener("change", () => set(inp.files[0]));
      ["dragover", "dragenter"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
      ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, () => drop.classList.remove("over")));
      drop.addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files[0]) { try { inp.files = e.dataTransfer.files; } catch (_) { /* ignore */ } set(e.dataTransfer.files[0]); } });
      docs.append(rowEl);
    });

    // summary
    const sents = a.summary.split(/(?<=\.)\s/).slice(0, 3).join(" ");
    $("cmp-summary").replaceChildren(h("h3", {}, "Ringkasan"), h("p", { class: "cmp-sum-text" }, sents),
      h("details", { class: "kai-more" }, h("summary", {}, "Langkah seterusnya"), h("ol", { class: "kai-steps" }, a.next_steps.map((s) => h("li", {}, linkify(s))))),
      h("div", { class: "cmp-summary-actions" }, h("button", { class: "kai-btn ghost small", type: "button", onclick: speakSummary }, "Dengar ringkasan")));
    return agencyShown;
  }

  function linkify(s) {
    const frag = document.createDocumentFragment();
    s.split(/(https?:\/\/\S+?)(?=[,;)]|\s|\.$|$)/).forEach((p) => frag.append(/^https?:/.test(p) ? link(p) : document.createTextNode(p)));
    return frag;
  }
  function speakSummary() {
    if (!analysis) return;
    KAI.speak(analysis.summary, "ms").then((ok) => { if (!ok) KAI.toast("Tiada suara BM dipasang pada peranti ini."); });
  }

  // ---- form filling --------------------------------------------------------------------------------
  function markManual(a) {
    document.querySelectorAll("#cmp-form .cmp-need").forEach((e) => e.remove());
    document.querySelectorAll("#cmp-form .manual").forEach((e) => e.classList.remove("manual"));
    (a.manual_fields || []).forEach((n) => {
      const e = $("f-" + n); if (!e || e.value) return;
      e.classList.add("manual");
      $("w-" + n).querySelector("label").append(h("span", { class: "cmp-need" }, "Perlu diisi"));
    });
  }
  async function fillForm(a, speed = 10) {
    document.querySelectorAll("#cmp-form input, #cmp-form select, #cmp-form textarea").forEach((e) => { e.value = ""; e.classList.remove("filled", "manual"); });
    const form = a.form;
    markManual(a);
    let n = 0;
    const chip = $("cmp-ai-count");
    chip.textContent = "Diisi oleh AI";
    for (const name of FILL_ORDER) {
      const el = $("f-" + name), v = form[name];
      if (!el || !v) continue;
      if (el.tagName === "SELECT" && ![...el.options].some((o) => o.value === v)) continue;
      KAI.highlight(el, "18, 122, 62");
      await KAI.typeInto(el, v, speed);
      chip.textContent = `Diisi oleh AI \u00b7 ${++n}`;
      await sleep(el.tagName === "SELECT" ? 120 : 70);
    }
  }
  async function fillSample() {
    for (const [name, v] of Object.entries(SAMPLE_PERSON)) {
      const el = $("f-" + name); if (!el) continue;
      await KAI.typeInto(el, v, 8); syncNeed(name); await sleep(50);
    }
  }

  // ---- submit and status ---------------------------------------------------------------------------
  function gather() {
    const o = {};
    document.querySelectorAll("#cmp-form [name]").forEach((e) => { o[e.name] = e.value; });
    return o;
  }
  async function submit() {
    if (!analysis || submitted) return;
    const form = gather();
    if (!form.rqName.trim()) { KAI.toast("Sila isi nama anda dalam borang (ruang \"Perlu diisi\")."); KAI.scrollTo($("w-rqName")); $("f-rqName").focus({ preventScroll: true }); return; }
    const btn = $("cmp-send"), label = btn.textContent;
    btn.disabled = true; btn.classList.add("busy"); btn.textContent = "Menghantar...";
    try {
      const [r] = await Promise.all([api("/kesuma/api/complaints/submit", { form, analysis }), KAI.calm() ? null : sleep(550)]);
      submitted = r;
      $("cmp-result").hidden = true;
      const box = $("cmp-track"); box.hidden = false;
      renderTrack(box, r.status, true, "first");
      setStep(3);
      KAI.scrollTo(box);
      startPoll(box, r.ref, r.status.current);
    } catch (e) { KAI.toast(e.message); btn.disabled = false; }
    finally { btn.classList.remove("busy"); btn.textContent = label; }
  }
  function renderTrack(box, st, withRef, mode = "poll") {
    const tl = h("ul", { class: "kai-timeline" }, st.steps.map((s) => h("li", { class: s.state === "done" ? "done" : s.state === "now" ? "now" : "" },
      h("b", {}, s.title), h("div", { class: s.state === "todo" ? "kai-muted kai-small" : "kai-small" }, s.state === "todo" ? "Belum bermula" : s.text))));
    const tags = h("div", { class: "tags" }, h("span", { class: "kai-badge info" }, st.agency_label), h("span", { class: "kai-badge " + URG[st.urgency][0] }, "Segera: " + URG[st.urgency][1]));
    const head = withRef
      ? h("div", { class: "cmp-refbox" }, h("div", { class: "ok" }, "\u2713 Aduan anda diterima. Nombor rujukan:"), h("div", { class: "num", id: "cmp-refnum" }, st.ref),
        h("button", { class: "kai-btn navy small", type: "button", id: "cmp-copy", onclick: () => copyRef(st.ref) }, "Salin nombor"))
      : h("h3", {}, "Status " + st.ref);
    box.replaceChildren(head, tags,
      h("p", { class: "cmp-msg", id: "cmp-msg" }, h("b", {}, "Kemas kini terkini: "), st.message),
      h("div", { class: "kai-note warn kai-small", style: "margin-top:12px" }, "SIMULASI: " + st.note), tl,
      withRef ? h("div", { class: "again" }, h("button", { class: "kai-btn ghost", type: "button", onclick: reset }, "Aduan baharu")) : null);
    // the reference number rolls into place once; the timeline line fills down to the current step
    if (mode === "first" && withRef) KAI.roll(box.querySelector("#cmp-refnum"), st.ref);
    const lastDone = [...tl.querySelectorAll("li.done, li.now")].pop();
    if (lastDone) {
      tl.style.setProperty("--fill", `${lastDone.offsetTop + 11}px`);
      if (mode !== "poll") tl.classList.add("fill");
    }
  }
  async function copyRef(ref) {
    try { await navigator.clipboard.writeText(ref); KAI.toast("Nombor rujukan disalin."); } catch (_) { KAI.toast("Salin tidak disokong. Catat: " + ref); }
  }
  function reset() {
    stopPoll(); submitted = null; analysis = null;
    $("cmp-track").hidden = true; $("cmp-result").hidden = true; $("cmp-progress").hidden = true; $("cmp-route").hidden = true; $("cmp-text").value = "";
    setStep(1); KAI.scrollTo($("cmp-step1")); $("cmp-text").focus({ preventScroll: true });
  }
  function startPoll(box, ref, last) {
    stopPoll();
    poll = setInterval(async () => {
      try {
        const st = await api("/kesuma/api/complaints/status/" + ref);
        if (st.current !== last) { last = st.current; renderTrack(box, st, true, "step"); } // redraw only when the status moves on
        if (st.current === "keputusan") stopPoll();
      } catch (_) { stopPoll(); }
    }, 4000);
  }
  function stopPoll() { if (poll) clearInterval(poll); poll = null; }

  async function check() {
    const ref = $("cmp-ref").value.trim().toUpperCase(), out = $("cmp-check-out");
    if (!ref) { KAI.toast("Masukkan nombor rujukan."); return; }
    out.replaceChildren(h("p", { class: "kai-muted" }, "Menyemak..."));
    try {
      const st = await api("/kesuma/api/complaints/status/" + encodeURIComponent(ref));
      const box = h("div", { style: "margin-top:14px" }); out.replaceChildren(box);
      renderTrack(box, st, false, "lookup");
    } catch (e) { out.replaceChildren(h("p", { class: "kai-note danger", role: "alert", style: "margin-top:12px" }, e.message)); }
  }

  // ---- voice ---------------------------------------------------------------------------------------
  function toggleMic() {
    const btn = $("cmp-mic");
    if (stopMic) { stopMic(); return; }
    $("cmp-lang").dataset.manual = $("cmp-lang").value;
    stopMic = KAI.listen({
      lang: $("cmp-lang").value,
      onText: (t) => { $("cmp-text").value = t; },
      onEnd: () => { stopMic = null; btn.classList.remove("recording"); btn.lastChild.textContent = "Cakap"; $("cmp-mic-note").textContent = ""; if ($("cmp-text").value.trim()) run(); },
      onError: (m) => { stopMic = null; btn.classList.remove("recording"); btn.lastChild.textContent = "Cakap"; $("cmp-mic-note").textContent = m; },
    });
    if (stopMic) { btn.classList.add("recording"); btn.lastChild.textContent = "Berhenti"; $("cmp-mic-note").textContent = "Mendengar... tekan lagi untuk berhenti."; }
  }

  // ---- demo ----------------------------------------------------------------------------------------
  async function demo() {
    if (busy) return;
    stopPoll(); submitted = null; $("cmp-result").hidden = true; $("cmp-track").hidden = true; $("cmp-progress").hidden = true; $("cmp-route").hidden = true; $("cmp-text").value = "";
    delete $("cmp-lang").dataset.manual; setStep(1);
    bar = KAI.demoBar($("cmp"), 5);
    $("cmp-stepper").after(bar.el); // stepper stays above the demo strip
    KAI.scrollTo($("cmp-step1"));
    bar.step(1, "Pengadu menaip masalah dalam bahasa harian");
    for (let i = 1; i <= DEMO_TEXT.length; i++) { $("cmp-text").value = DEMO_TEXT.slice(0, i); await sleep(26); }
    await sleep(250);
    bar.step(2, "AI mengesan bahasa, jenis masalah, agensi dan tahap segera");
    await run({
      demo: true, pace: 380, fillSpeed: 7,
      onShown: () => bar.step(3, "Borang SISPAA terisi sendiri, dokumen disenaraikan"),
    });
    await sleep(500);
    bar.step(4, "Hantar aduan");
    await submit();
    if (submitted) bar.done("Selesai: nombor rujukan " + submitted.ref + " dan status pertama diterima.");
  }

  $("cmp-go").addEventListener("click", () => { delete $("cmp-lang").dataset.manual; run(); });
  $("cmp-mic").addEventListener("click", toggleMic);
  $("cmp-send").addEventListener("click", submit);
  $("cmp-check").addEventListener("click", check);
  $("cmp-ref").addEventListener("keydown", (e) => { if (e.key === "Enter") check(); });
  $("cmp-text").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) run(); });
  KAI.heroDemo(demo, "Main demo");

  loadSispaa().then(() => {
    if (KAI.demo) demo();
    else if (qs.get("text")) {
      $("cmp-text").value = qs.get("text").slice(0, 4000);
      if (qs.get("lang")) { $("cmp-lang").value = qs.get("lang"); $("cmp-lang").dataset.manual = qs.get("lang"); }
      run();
    }
  }).catch(() => { $("cmp-progress").hidden = false; $("cmp-progress").replaceChildren(h("li", { style: "list-style:none;padding:0" }, h("div", { class: "kai-note danger", role: "alert" }, "Borang SISPAA tidak dapat dimuatkan. Muat semula halaman."))); });
})();

