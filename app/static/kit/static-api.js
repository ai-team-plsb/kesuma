/* Static (GitHub Pages) build only: answers /api/ calls from recorded responses instead of the Python server.
   Recordings are made by tools/export_static.py from the real app. Loaded before kit.js on every AI page. */
(function () {
  "use strict";
  const BASE = window.KAI_STATIC_BASE || "/";
  const FUZZY = /\/api\/(assistant\/ask|data\/ask|data\/csv|complaints\/analyse|career\/analyse)/;
  const store = {};
  const realFetch = window.fetch.bind(window);

  const words = (s) => new Set(String(s || "").toLowerCase().match(/[\p{L}\p{N}]+/gu) || []);
  const jaccard = (a, b) => {
    if (!a.size || !b.size) return 0;
    let n = 0;
    a.forEach((w) => { if (b.has(w)) n++; });
    return n / (a.size + b.size - n);
  };
  function normBody(body) {
    if (body == null) return "";
    if (typeof body !== "string") {
      if (body instanceof FormData) {
        const o = {};
        for (const [k, v] of body.entries()) o[k] = typeof v === "string" ? v : `file:${v.name}`;
        return JSON.stringify(o, Object.keys(o).sort());
      }
      return "";
    }
    try {
      const o = JSON.parse(body), clean = {};
      Object.keys(o).sort().forEach((k) => { if (o[k] !== null && o[k] !== "" && o[k] !== undefined) clean[k] = o[k]; });
      return JSON.stringify(clean);
    } catch (_) { return body; }
  }
  async function load(mod) {
    if (!store[mod]) store[mod] = realFetch(`${BASE}ai/recordings/${mod}.json`).then((r) => (r.ok ? r.json() : [])).catch(() => []);
    return store[mod];
  }
  function reply(rec) {
    const headers = { "Content-Type": rec.ct || "application/json" };
    if (rec.b64) {
      const bin = atob(rec.b64), bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return new Response(new Blob([bytes], { type: headers["Content-Type"] }), { status: rec.status, headers });
    }
    return new Response(rec.body, { status: rec.status, headers });
  }

  window.fetch = async function (input, init = {}) {
    const raw = typeof input === "string" ? input : input.url;
    const url = new URL(raw, location.href);
    const at = url.pathname.indexOf("/api/");
    if (at < 0) return realFetch(input, init);
    const path = url.pathname.slice(at) + url.search;
    const method = (init.method || (typeof input !== "string" && input.method) || "GET").toUpperCase();
    const mod = path.split("/")[2];
    const recs = await load(mod);
    const body = normBody(init.body);
    const key = `${method} ${path} ${body}`;
    let hit = recs.find((r) => r.key === key) || recs.find((r) => r.method === method && r.path === path && !body);
    if (!hit && FUZZY.test(path)) {
      // nearest recorded question on the same endpoint
      const q = words(decodeURIComponent(body + " " + url.search));
      let best = 0;
      recs.filter((r) => r.method === method && r.path.split("?")[0] === path.split("?")[0]).forEach((r) => {
        const s = jaccard(q, words(decodeURIComponent(r.reqBody + " " + r.path)));
        if (s > best) { best = s; hit = r; }
      });
      if (best < 0.34) hit = null;
    }
    // an uploaded CV file: answer with the recorded sample-CV analysis
    if (!hit && body.includes('"file:')) hit = recs.find((r) => r.method === method && r.path === path && !r.reqBody);
    if (!hit && /\/api\/complaints\/status\//.test(path)) hit = recs.find((r) => r.path.startsWith("/api/complaints/status/"));
    if (hit) { await new Promise((r) => setTimeout(r, 180)); return reply(hit); }
    return new Response(JSON.stringify({ error: "Versi statik prototaip: input ini tiada dalam rakaman. Cuba \"Main demo\" atau contoh yang disediakan." }),
      { status: 404, headers: { "Content-Type": "application/json" } });
  };
})();
