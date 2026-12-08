/* Added to every page of the local copy: "KESUMA AI" menu entry + the assistant button. */
(function () {
  "use strict";
  const ITEMS = [
    ["/kesuma/kesuma-ai/pembantu", "PEMBANTU SUARA KESUMA AI"],
    ["/kesuma/kesuma-ai/aduan", "ADUAN PINTAR"],
    ["/kesuma/kesuma-ai/semak-hak", "SEMAK HAK SAYA"],
    ["/kesuma/kesuma-ai/kerjaya", "CAREER COPILOT"],
    ["/kesuma/kesuma-ai/tanya-data", "TANYA DATA"],
    ["/kesuma/kesuma-ai/amaran-awal", "AMARAN AWAL (DALAMAN)"],
  ];
  const onAi = location.pathname.startsWith("/kesuma/kesuma-ai");
  if (new URLSearchParams(location.search).get("embed") === "1") return;

  function addMenu() {
    const top = document.querySelector("ul.sp-megamenu-parent");
    if (top && !top.querySelector(".kai-menu")) {
      const li = document.createElement("li");
      li.className = "sp-menu-item sp-has-child kai-menu" + (onAi ? " active current-item" : "");
      li.innerHTML = `<a href="/kesuma/kesuma-ai">KESUMA AI <span class="kai-new">BARU</span></a>
        <div class="sp-dropdown sp-dropdown-main sp-menu-right" style="width: 300px;"><div class="sp-dropdown-inner">
        <ul class="sp-dropdown-items">${ITEMS.map(([u, t]) =>
          `<li class="sp-menu-item${location.pathname === u ? " active" : ""}"><a href="${u}">${t}</a></li>`).join("")}</ul></div></div>`;
      top.append(li);
      if (onAi) top.querySelectorAll(":scope > li.current-item:not(.kai-menu), :scope > li.active:not(.kai-menu)")
        .forEach((x) => x.classList.remove("active", "current-item"));
    }
    const off = document.querySelector(".offcanvas-menu ul.menu");
    if (off && !off.querySelector(".kai-menu")) {
      const li = document.createElement("li");
      li.className = "kai-menu menu-parent";
      li.innerHTML = `<a href="/kesuma/kesuma-ai">KESUMA AI <span class="kai-new">BARU</span></a>
        <ul class="menu-child kai-open">${ITEMS.map(([u, t]) => `<li><a href="${u}">${t}</a></li>`).join("")}</ul>`;
      off.append(li);
    }
  }

  function addAssistant() {
    if (location.pathname === "/kesuma/kesuma-ai/pembantu" || document.querySelector(".kai-fab")) return;
    const fab = document.createElement("button");
    fab.className = "kai-fab" + (onAi ? " compact" : ""); // icon only on the AI pages, so it covers less content
    fab.type = "button";
    fab.setAttribute("aria-label", "Tanya KESUMA AI");
    fab.innerHTML = `<span class="kai-fab-dot"></span><svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">
      <path fill="currentColor" d="M12 3C6.5 3 2 6.6 2 11c0 2.4 1.3 4.6 3.4 6.1L4.6 21l4.2-2.2c1 .3 2.1.4 3.2.4 5.5 0 10-3.6 10-8.1S17.5 3 12 3Zm-4 9.3a1.3 1.3 0 1 1 0-2.6 1.3 1.3 0 0 1 0 2.6Zm4 0a1.3 1.3 0 1 1 0-2.6 1.3 1.3 0 0 1 0 2.6Zm4 0a1.3 1.3 0 1 1 0-2.6 1.3 1.3 0 0 1 0 2.6Z"/></svg>
      <span class="kai-fab-label">Tanya KESUMA AI</span>`;
    const panel = document.createElement("div");
    panel.className = "kai-panel";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "KESUMA AI");
    panel.innerHTML = `<div class="kai-panel-head"><strong>KESUMA AI</strong><span>BM · EN · 中文 · தமிழ் · বাংলা · नेपाली · မြန်မာ</span>
      <a href="/kesuma/kesuma-ai/pembantu" title="Buka halaman penuh" class="kai-panel-full">&#x2197;</a>
      <button type="button" class="kai-panel-close" aria-label="Tutup">&times;</button></div>`;
    fab.addEventListener("click", () => {
      if (!panel.querySelector("iframe")) {
        const f = document.createElement("iframe");
        f.src = "/kesuma/kesuma-ai/pembantu/embed/?embed=1";
        f.title = "KESUMA AI";
        f.allow = "microphone; autoplay";
        panel.append(f);
      }
      panel.classList.toggle("open");
    });
    panel.querySelector(".kai-panel-close").addEventListener("click", () => panel.classList.remove("open"));
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") panel.classList.remove("open"); });
    document.body.append(panel, fab);
  }

  function init() { addMenu(); addAssistant(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
