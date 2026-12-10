/*!
 * GlimmerFall Nexus — shared 7-world switcher.
 * Identical file in every GlimmerFall site so the universe stays in sync.
 * Usage: <script src="/gf-nexus.js" data-world="crypts" defer></script>
 */
(function () {
  "use strict";
  var script = document.currentScript;
  var WORLD = (script && script.getAttribute("data-world")) || guessWorld();

  var WORLDS = [
    { id: "tcg",    name: "GlimmerFall TCG",        tag: "TCG & Store",   color: "#F2A900", url: "https://www.glimmerfalltcg.com" },
    { id: "mmorpg", name: "GlimmerFall Online",     tag: "2D MMORPG",     color: "#38BDF8", url: "https://www.glimmerfall.online" },
    { id: "manga",  name: "GlimmerFall Manga",      tag: "Season 1",      color: "#C084FC", url: "https://www.manga.glimmerfall.online" },
    { id: "idle",   name: "GlimmerFall Idle",       tag: "Idle RPG",      color: "#22E07B", url: "https://www.idle.glimmerfall.online" },
    { id: "crypts", name: "GlimmerFall: Crypts",    tag: "Roguelike",     color: "#F59E0B", url: "https://www.crypts.glimmerfall.online" },
    { id: "jrpg",   name: "GlimmerFall Chronicles", tag: "JRPG",          color: "#06B6D4", url: "https://www.jrpg.glimmerfall.online" },
    { id: "wiki",   name: "GlimmerFall Wiki",       tag: "Codex",         color: "#F4E3B8", url: "https://wiki.glimmerfall.online" }
  ];

  function guessWorld() {
    var h = location.hostname;
    if (h.indexOf("glimmerfalltcg") > -1) return "tcg";
    if (h.indexOf("wiki.") === 0) return "wiki";
    if (h.indexOf("manga.") === 0) return "manga";
    if (h.indexOf("idle.") === 0) return "idle";
    if (h.indexOf("crypts") > -1) return "crypts";
    if (h.indexOf("jrpg") > -1) return "jrpg";
    return "mmorpg";
  }

  // Shared control-mode protocol: ?controls= beats the gf_controls cookie.
  function controlMode() {
    var q = new URLSearchParams(location.search).get("controls");
    if (q === "touch" || q === "equipment") return q;
    var m = document.cookie.match(/(?:^|;\s*)gf_controls=(equipment|touch)/);
    if (m) return m[1];
    try {
      var ls = localStorage.getItem("glimmerfall_control_mode");
      if (ls === "touch" || ls === "equipment") return ls;
    } catch (e) {}
    return window.matchMedia && window.matchMedia("(pointer: coarse)").matches ? "touch" : "equipment";
  }

  function withMode(url) {
    return url + (url.indexOf("?") > -1 ? "&" : "?") + "controls=" + controlMode();
  }

  if (document.getElementById("gf-nexus-root")) return;

  var css = [
    "#gf-nexus-root{position:fixed;left:16px;bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:2147483000;font-family:'Inter',system-ui,-apple-system,sans-serif;-webkit-tap-highlight-color:transparent}",
    "#gf-nexus-btn{display:flex;align-items:center;gap:9px;height:42px;padding:0 16px 0 13px;border-radius:999px;cursor:pointer;",
    "background:rgba(7,8,13,.86);border:1px solid rgba(242,169,0,.42);color:#F4E3B8;font-size:10.5px;font-weight:600;",
    "letter-spacing:1.5px;text-transform:uppercase;backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);",
    "box-shadow:0 10px 30px -12px rgba(0,0,0,.9),inset 0 1px 0 rgba(255,255,255,.06);transition:border-color .18s,transform .18s}",
    "#gf-nexus-btn:hover{border-color:rgba(242,169,0,.9);transform:translateY(-1px)}",
    "#gf-nexus-btn:focus-visible{outline:2px solid #F2A900;outline-offset:3px}",
    "#gf-nexus-btn .gem{width:7px;height:7px;transform:rotate(45deg);background:#F2A900;box-shadow:0 0 10px 2px rgba(242,169,0,.65)}",
    "#gf-nexus-btn .lbl{display:none}@media(min-width:520px){#gf-nexus-btn .lbl{display:inline}}",
    "#gf-nexus-panel{position:absolute;left:0;bottom:54px;width:min(330px,calc(100vw - 32px));max-height:min(74vh,540px);overflow-y:auto;",
    "padding:14px;border-radius:16px;background:linear-gradient(180deg,rgba(11,14,23,.98),rgba(7,8,13,.98));",
    "border:1px solid rgba(242,169,0,.3);box-shadow:0 28px 60px -20px rgba(0,0,0,.95);opacity:0;transform:translateY(8px);",
    "pointer-events:none;transition:opacity .16s ease,transform .16s ease}",
    "#gf-nexus-panel[data-open='true']{opacity:1;transform:translateY(0);pointer-events:auto}",
    "#gf-nexus-panel h2{margin:0 0 2px;font-family:Cinzel,Georgia,serif;font-size:13px;font-weight:700;letter-spacing:.16em;",
    "text-transform:uppercase;color:#FCE39D}",
    "#gf-nexus-panel .sub{margin:0 0 11px;font-size:9.5px;letter-spacing:.22em;text-transform:uppercase;color:rgba(244,227,184,.5)}",
    "#gf-nexus-panel a{display:flex;align-items:center;gap:10px;padding:9px 10px;border-radius:10px;text-decoration:none;",
    "color:#EDE8DB;border:1px solid transparent;transition:background .14s,border-color .14s}",
    "#gf-nexus-panel a:hover{background:rgba(242,169,0,.08);border-color:rgba(242,169,0,.22)}",
    "#gf-nexus-panel a:focus-visible{outline:2px solid #F2A900;outline-offset:1px}",
    "#gf-nexus-panel a[aria-current='page']{background:rgba(242,169,0,.11);border-color:rgba(242,169,0,.4)}",
    "#gf-nexus-panel .dot{width:6px;height:6px;border-radius:50%;flex:0 0 auto}",
    "#gf-nexus-panel .nm{font-size:12px;font-weight:600;line-height:1.2}",
    "#gf-nexus-panel .tg{font-size:9px;letter-spacing:.14em;text-transform:uppercase;color:rgba(244,227,184,.45);margin-top:2px}",
    "#gf-nexus-panel .here{margin-left:auto;font-size:8px;letter-spacing:.12em;text-transform:uppercase;",
    "color:#F2A900;border:1px solid rgba(242,169,0,.45);border-radius:999px;padding:2px 6px}",
    "#gf-nexus-panel .foot{margin:11px 2px 0;padding-top:10px;border-top:1px solid rgba(242,169,0,.14);",
    "font-size:9px;letter-spacing:.14em;text-transform:uppercase;color:rgba(244,227,184,.38)}",
    "@media(prefers-reduced-motion:reduce){#gf-nexus-btn,#gf-nexus-panel{transition:none}}"
  ].join("");

  var root = document.createElement("div");
  root.id = "gf-nexus-root";
  var style = document.createElement("style");
  style.textContent = css;
  root.appendChild(style);

  var btn = document.createElement("button");
  btn.id = "gf-nexus-btn";
  btn.type = "button";
  btn.setAttribute("aria-expanded", "false");
  btn.setAttribute("aria-controls", "gf-nexus-panel");
  btn.setAttribute("aria-label", "Open the GlimmerFall seven-world navigator");
  btn.innerHTML = '<span class="gem" aria-hidden="true"></span><span class="lbl">7 Worlds</span>';

  var panel = document.createElement("nav");
  panel.id = "gf-nexus-panel";
  panel.setAttribute("data-open", "false");
  panel.setAttribute("aria-label", "GlimmerFall worlds");

  var rows = WORLDS.map(function (w) {
    var here = w.id === WORLD;
    return (
      '<a href="' + withMode(w.url) + '"' + (here ? ' aria-current="page"' : "") + ">" +
      '<span class="dot" style="background:' + w.color + ';box-shadow:0 0 8px ' + w.color + '88"></span>' +
      '<span><span class="nm">' + w.name + "</span><span class=\"tg\" style=\"display:block\">" + w.tag + "</span></span>" +
      (here ? '<span class="here">Here</span>' : "") +
      "</a>"
    );
  }).join("");

  panel.innerHTML =
    "<h2>The Fractured Nexus</h2>" +
    '<p class="sub">One universe · seven worlds</p>' +
    rows +
    '<p class="foot">Progress and Glimmer Pass carry across every world</p>';

  root.appendChild(panel);
  root.appendChild(btn);

  function mount() {
    document.body.appendChild(root);
  }
  if (document.body) mount();
  else document.addEventListener("DOMContentLoaded", mount);

  function setOpen(open) {
    panel.setAttribute("data-open", open ? "true" : "false");
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {
      var first = panel.querySelector("a");
      if (first) first.focus({ preventScroll: true });
    }
  }

  btn.addEventListener("click", function (e) {
    e.stopPropagation();
    setOpen(panel.getAttribute("data-open") !== "true");
  });

  document.addEventListener("click", function (e) {
    if (!root.contains(e.target)) setOpen(false);
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && panel.getAttribute("data-open") === "true") {
      setOpen(false);
      btn.focus();
    }
  });
})();
