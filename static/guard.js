/* StudyForge · created by cont (contraakarm) */
(function () {
  var host = location.hostname;
  // Local Mac app / development: no guard (pywebview has no DevTools anyway).
  if (host === "127.0.0.1" || host === "localhost" || host === "[::1]") return;

  var locked = false;
  var BIG = "font:900 clamp(56px,14vw,220px)/1 system-ui,-apple-system,Segoe UI,sans-serif;letter-spacing:-.04em;" +
    "background:linear-gradient(135deg,#b9fbe9,#5eead4 50%,#14b8a6);-webkit-background-clip:text;background-clip:text;color:transparent";

  function banner() {
    try {
      console.clear();
      console.log("%ccontraakarm", "font-size:96px;font-weight:900;color:#5eead4;text-shadow:0 4px 24px #0f766e");
      console.log("%cStudyForge · created by cont", "font-size:16px;color:#94a3b8");
    } catch (e) {}
  }

  function lock() {
    if (locked) return;
    locked = true;
    try { window.fetch = function () { return new Promise(function () {}); }; } catch (e) {}
    document.documentElement.innerHTML =
      '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>contraakarm</title></head>' +
      '<body style="margin:0;height:100vh;display:grid;place-items:center;background:#050707;overflow:hidden">' +
      '<div style="text-align:center"><div style="' + BIG + '">contraakarm</div>' +
      '<div style="margin-top:18px;font:600 16px system-ui,sans-serif;color:#64748b">StudyForge · created by cont</div></div></body>';
    banner();
  }

  // 1) Block the usual ways in: right-click, F12, Ctrl/Cmd+Shift+I/J/C, Cmd+Option+I/J/C/U, Ctrl/Cmd+U, Ctrl/Cmd+S
  window.addEventListener("contextmenu", function (e) { e.preventDefault(); }, true);
  window.addEventListener("keydown", function (e) {
    var k = (e.key || "").toLowerCase(), c = e.code || "";
    var mod = e.ctrlKey || e.metaKey;
    var devKey = c === "KeyI" || c === "KeyJ" || c === "KeyC";
    if (k === "f12" ||
        (mod && e.shiftKey && devKey) ||
        (e.metaKey && e.altKey && (devKey || c === "KeyU")) ||
        (mod && !e.shiftKey && !e.altKey && c === "KeyU")) {
      e.preventDefault(); e.stopPropagation(); lock();
    } else if (mod && !e.shiftKey && !e.altKey && c === "KeyS") {
      e.preventDefault();  // no "save page"
    }
  }, true);

  // 2) DevTools opened anyway (menu, extension…): a `debugger` statement only stalls while DevTools is open.
  function probe() {
    if (locked) return;
    var t = performance.now();
    // eslint-disable-next-line no-debugger
    debugger;
    if (performance.now() - t > 250) lock();
  }
  setInterval(probe, 1000);
  banner();
})();
