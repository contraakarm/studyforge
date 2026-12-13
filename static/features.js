/* ThreeStudy v1.1 features: subtopics & formula cards, drag-and-drop anywhere, offline problem
   generator, timed exam simulation, interactive graph and unit converter. Uses helpers from app.js. */
"use strict";

// ================================================================ subtopics & formula cards
async function renderTopicAlt() {
  const box = $("#topicAlt"); if (!box || !state.topic) return;
  if (state.topicView === "formulas") {
    const f = state.topic.items.filter((i) => i.latex && (i.kind === "equation" || i.kind === "law" || i.kind === "definition"));
    box.innerHTML = f.length ? `<div class="grid grid-cols-3 gap-3">${f.map((i) => `
      <div class="card item kind-${i.kind} p-4 cursor-pointer hover:bg-white/[.04]" data-copytex="${esc(i.latex)}" title="Tıkla: LaTeX kopyala">
        <div class="text-xs font-semibold text-slate-300">${esc(i.title)}</div>
        <div class="mt-2 text-white">${tex(i.latex)}</div>
        ${i.body ? `<div class="text-[11px] text-slate-500 mt-1">${esc(i.body).slice(0, 120)}</div>` : ""}
      </div>`).join("")}</div>` : `<div class="text-slate-500">Bu konuda formül bulunamadı.</div>`;
    return;
  }
  const groups = await api(`/api/topics/${state.topic.id}/subtopics`);
  box.innerHTML = groups.map((g, gi) => `
    <section class="mb-6">
      <div class="flex items-center gap-3 mb-2">
        <span class="grid place-items-center w-7 h-7 rounded-lg bg-indigo-500/20 text-indigo-200 text-xs font-bold">${gi + 1}</span>
        <h3 class="text-lg font-semibold text-white flex-1">${esc(g.title)}</h3>
        <span class="text-xs text-slate-500">${g.items.length} öğe</span>
        ${g.slide_id ? `<button class="btn-xs" data-slideprompt="${g.slide_id}">📋 Bu alt başlık için soru istemi</button>` : ""}
      </div>
      <div class="grid grid-cols-2 gap-2 pl-10">${g.items.map((i) => `
        <div class="card item kind-${i.kind} px-4 py-3">
          <span class="kind-badge">${KIND_TR[i.kind] || i.kind}</span> <span class="font-semibold text-white text-sm">${esc(i.title)}</span>
          ${i.latex ? `<div class="mt-1">${tex(i.latex)}</div>` : ""}
          ${i.body ? `<div class="text-xs text-slate-400 mt-1 whitespace-pre-line">${esc(i.body)}</div>` : ""}
        </div>`).join("")}</div>
    </section>`).join("") || `<div class="text-slate-500">Alt başlık bulunamadı.</div>`;
}

// ================================================================ drag & drop anywhere
function guessCourse(name) {
  const n = name.toLowerCase();
  if (/phys|fizik|kinemat|mechanic|vector/.test(n)) return "Physics 1";
  if (/chem|kimya|stoich|mole/.test(n)) return "General Chemistry 1";
  if (/math|calc|matemat|algebra|integral|deriv/.test(n)) return "Calculus 1";
  return (state.topic && state.topic.course) || "Uncategorized";
}
async function uploadMany(files) {
  const ok = [];
  const photos = files.filter(isPhoto);
  for (const f of files) {
    if (isPhoto(f)) continue;
    if (!/\.(pdf|pptx|docx|md|txt)$/i.test(f.name)) { toast(`Atlandı: ${esc(f.name)}`, "err"); continue; }
    const fd = new FormData(); fd.append("file", f); fd.append("course", guessCourse(f.name)); fd.append("title", "");
    toast(`⏳ ${esc(f.name)} ayrıştırılıyor…`);
    try {
      const r = await api("/api/upload", { method: "POST", body: fd });
      ok.push(r); const c = r.counts;
      toast(`✅ <b>${esc(r.title)}</b> → ${esc(guessCourse(f.name))}: ${c.equation || 0} formül · ${c.definition || 0} tanım · ${c.flashcards} kart`);
    } catch (e) { toast(`❌ ${esc(f.name)}: ${esc(e.message)}`, "err"); }
  }
  if (photos.length) {
    const course = (state.topic && state.topic.course) || guessCourse(photos[0].name);
    let lastMsg = 0;
    try {
      const r = await uploadPhotos(photos, course, "", (m) => { const now = Date.now(); if (now - lastMsg > 2500) { lastMsg = now; toast(esc(m)); } });
      ok.push(r); toast(photoSummary(r));
    } catch (e) { toast(`❌ Fotoğraflar: ${esc(e.message)}`, "err"); }
  }
  if (ok.length) { state.topicId = ok[ok.length - 1].topic_id; state.topicView = "items"; await loadLibrary(); setTab("library"); }
}
function bindDrop() {
  let depth = 0;
  const ov = $("#dropOverlay");
  const hasFiles = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  window.addEventListener("dragenter", (e) => { if (!hasFiles(e)) return; depth++; ov.classList.remove("hidden"); });
  window.addEventListener("dragleave", () => { depth = Math.max(0, depth - 1); if (!depth) ov.classList.add("hidden"); });
  window.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
  window.addEventListener("drop", (e) => {
    if (!hasFiles(e)) return;
    if (e.target.closest && e.target.closest("#drop")) { depth = 0; ov.classList.add("hidden"); return; } // upload modal handles it
    e.preventDefault(); depth = 0; ov.classList.add("hidden");
    uploadMany([...e.dataTransfer.files]);
  });
}

// ================================================================ offline generator
let genCatalog = [];
async function initGenerator() {
  genCatalog = await api("/api/generators");
  const fill = () => {
    const c = $("#genCourse").value;
    $("#genKey").innerHTML = `<option value="">🎲 Karışık (tüm türler)</option>` +
      genCatalog.filter((g) => g.course === c).map((g) => `<option value="${g.key}">${esc(g.title)}</option>`).join("");
  };
  $("#genCourse").onchange = fill; fill();
  $("#genGo").onclick = async () => {
    const key = $("#genKey").value;
    const body = { course: $("#genCourse").value, count: +$("#genCount").value || 5 };
    if (key) body.keys = [key];
    $("#genGo").disabled = true;
    try {
      const r = await api("/api/generate", { method: "POST", json: body });
      toast(`⚡ ${r.problems.length} yeni soru üretildi`);
      await loadLibrary();
      $("#probTopic").value = String(r.topic_id);
      await loadProblems();
      const first = state.problems.findIndex((p) => p.id === r.problem_ids[0]);
      if (first >= 0) { state.probIdx = first; renderProbList(); renderProblem(); }
    } catch (e) { toast(esc(e.message), "err"); }
    $("#genGo").disabled = false;
  };
}

// ================================================================ exam simulation
let examTimer = null;
async function renderExamSetup() {
  if (!$("#examRun").classList.contains("hidden")) return; // exam in progress
  $("#examTree").innerHTML = state.lib.filter((c) => c.topics.length).map((c) => `<div>
      <label class="radio font-semibold text-white"><input type="checkbox" data-exc="${esc(c.name)}"> ${esc(c.icon + " " + c.name)}</label>
      <div class="pl-6 grid gap-1">${c.topics.map((t) => `<label class="radio"><input type="checkbox" data-ext="${t.id}" data-cn="${esc(c.name)}"> ${esc(t.title)} <span class="text-xs text-slate-500">${t.problems} soru</span></label>`).join("")}</div></div>`).join("");
  const hist = await api("/api/exams");
  $("#examHistory").innerHTML = hist.length ? `<div class="font-semibold text-slate-300 mb-1">Geçmiş sınavlar</div>` + hist.slice(0, 8).map((h) =>
    `<div class="flex justify-between py-0.5"><span class="truncate mr-2">${esc(h.title)}</span><span class="${h.score / h.total >= 0.6 ? "text-emerald-300" : "text-rose-300"}">${h.score}/${h.total}</span></div>`).join("") : "";
}
async function startExam() {
  const topic_ids = $$("[data-ext]:checked").map((x) => +x.dataset.ext);
  const courses = $$("[data-exc]:checked").map((x) => x.dataset.exc);
  const levels = $$("[data-exl]:checked").map((x) => x.dataset.exl);
  if (!levels.length) return toast("En az bir seviye seç", "err");
  const body = { topic_ids, courses: topic_ids.length ? [] : courses, levels: levels.length === 3 ? [] : levels, count: +$("#exCount").value || 8,
    minutes: +$("#exMinutes").value || 30, fresh: +$("#exFresh").value || 0 };
  if (!topic_ids.length && !courses.length) return toast("En az bir ders ya da konu seç", "err");
  return runExam(body);
}
/** Start an exam from a ready request body (exam tab form, or the final prep page). */
async function runExam(body) {
  let ex;
  try { ex = await api("/api/exams", { method: "POST", json: body }); } catch (e) { return toast(esc(e.message), "err"); }
  $("#examSetup").classList.add("hidden");
  const run = $("#examRun"); run.classList.remove("hidden");
  run.innerHTML = `<div class="sticky top-0 z-10 -mx-2 px-2 py-3 bg-[#070909]/95 backdrop-blur flex items-center gap-4 border-b border-white/5">
      <h2 class="text-xl font-bold text-white flex-1">${esc(ex.title)}</h2>
      <span id="exClock" class="font-mono text-2xl text-amber-300"></span>
      <button id="exSubmit" class="btn-primary">✔ Teslim et</button></div>
    <div class="grid gap-4 mt-4">${ex.questions.map((q, i) => `
      <div class="card p-5">
        <div class="text-xs text-indigo-300 uppercase tracking-wider">Soru ${i + 1} · ${esc(q.course)} · ${esc(q.topic)}</div>
        <div class="text-slate-100 mt-2 leading-relaxed exq">${esc(q.question)}</div>
        ${window.problemFig ? problemFig(q.pool_key, q.title) : ""}
        ${q.given && q.given.length ? `<div class="flex flex-wrap gap-2 mt-2">${q.given.map((g) => `<span class="chip">${esc(g)}</span>`).join("")}</div>` : ""}
        <div class="mt-3 text-sm text-slate-400">İstenen değer: <span class="text-slate-200">${esc(q.ask || "son sonuç")}</span></div>
        <div class="flex items-center gap-2 mt-2"><input data-ans="${q.id}" class="field font-mono w-56 select-text" placeholder="sayı, ör. 34.6 veya 8.36e23"><span class="text-slate-400 text-sm">${esc(q.unit || "")}</span></div>
      </div>`).join("")}</div>`;
  $$(".exq", run).forEach(mathify);
  const end = Date.now() + ex.minutes * 60000;
  const tick = () => {
    const left = Math.max(0, end - Date.now());
    $("#exClock").textContent = `${String(Math.floor(left / 60000)).padStart(2, "0")}:${String(Math.floor(left / 1000) % 60).padStart(2, "0")}`;
    if (left < 60000) $("#exClock").classList.replace("text-amber-300", "text-rose-400");
    if (!left) submitExam(ex.id, true);
  };
  clearInterval(examTimer); examTimer = setInterval(tick, 500); tick();
  $("#exSubmit").onclick = () => submitExam(ex.id, false);
}
async function submitExam(id, timeout) {
  clearInterval(examTimer);
  const answers = {}; $$("[data-ans]").forEach((i) => (answers[i.dataset.ans] = i.value.trim()));
  const r = await api(`/api/exams/${id}/submit`, { method: "POST", json: { answers } });
  const run = $("#examRun");
  run.innerHTML = `<div class="card p-6 mt-2 flex items-center gap-6">
      <div class="text-5xl font-bold ${r.percent >= 60 ? "text-emerald-300" : "text-rose-300"}">${r.percent}%</div>
      <div><div class="text-white text-lg">${r.score} / ${r.total} doğru ${timeout ? "· ⏰ süre doldu" : ""}</div>
      <div class="text-slate-400 text-sm">Yanlışların altında adım adım çözüm ve Casio tuşları var. ±%2 tolerans.</div></div>
      <button id="exAgain" class="btn-ghost ml-auto">↺ Yeni sınav</button></div>
    <div class="grid gap-3 mt-4">${r.results.map((q, i) => `
      <details class="card p-4 ${q.ok ? "" : "border-rose-500/30"}" ${q.ok ? "" : "open"}>
        <summary class="cursor-pointer flex items-center gap-3"><span class="text-lg">${q.ok ? "✅" : "❌"}</span>
          <span class="flex-1 text-slate-200">${i + 1}. ${esc(q.title)}</span>
          <span class="text-xs font-mono text-slate-400">sen: ${esc(q.your_answer || "—")} · doğru: ${esc(fmtNum(q.correct_value))} ${esc(q.unit || "")}</span></summary>
        <div class="mt-3 text-sm text-slate-300 exq">${esc(q.question)}</div>
        <div class="grid gap-3 mt-3">${q.steps.map((s, k) => `<div class="pl-3 border-l border-white/10">
          <div class="text-sm text-slate-200">${k + 1}. ${esc(s.text || "")}</div>${s.latex ? tex(s.latex) : ""}${casioBox(s)}</div>`).join("")}</div>
        <div class="mt-2 text-emerald-300 text-sm">Cevap: ${esc(q.answer || "")}</div>
      </details>`).join("")}</div>`;
  $$(".exq", run).forEach(mathify);
  $("#exAgain").onclick = () => { run.classList.add("hidden"); $("#examSetup").classList.remove("hidden"); renderExamSetup(); };
}
function fmtNum(v) { if (v === null || v === undefined) return "—"; const a = Math.abs(v); return a !== 0 && (a >= 1e6 || a < 1e-3) ? v.toExponential(3) : String(+v.toPrecision(5)); }

// ================================================================ expression parser (no eval)
function compileExpr(src) {
  const s = src.replace(/\s+/g, "").replace(/\*\*/g, "^").replace(/π/g, "pi").replace(/√/g, "sqrt").replace(/·|×/g, "*").replace(/−/g, "-");
  let i = 0;
  const peek = () => s[i], eat = (c) => { if (s[i] === c) { i++; return true; } return false; };
  const F = { sin: Math.sin, cos: Math.cos, tan: Math.tan, asin: Math.asin, acos: Math.acos, atan: Math.atan, sqrt: Math.sqrt,
    ln: Math.log, log: Math.log10, exp: Math.exp, abs: Math.abs, sinh: Math.sinh, cosh: Math.cosh, tanh: Math.tanh };
  function expr() { let n = term(); for (;;) { if (eat("+")) { const a = n, b = term(); n = (v) => a(v) + b(v); } else if (eat("-")) { const a = n, b = term(); n = (v) => a(v) - b(v); } else return n; } }
  function term() { let n = unary(); for (;;) {
      if (eat("*")) { const a = n, b = unary(); n = (v) => a(v) * b(v); }
      else if (eat("/")) { const a = n, b = unary(); n = (v) => a(v) / b(v); }
      else if (peek() && /[0-9a-z(.]/i.test(peek())) { const a = n, b = unary(); n = (v) => a(v) * b(v); }
      else return n; } }
  function unary() { if (eat("-")) { const a = unary(); return (v) => -a(v); } if (eat("+")) return unary(); return power(); }
  function power() { const b = atom(); if (eat("^")) { const e = unary(); return (v) => Math.pow(b(v), e(v)); } return b; }
  function atom() {
    if (eat("(")) { const n = expr(); if (!eat(")")) throw new Error("')' eksik"); return n; }
    const m = /^(\d+\.?\d*(?:e[+-]?\d+)?|\.\d+)/i.exec(s.slice(i));
    if (m) { i += m[0].length; const c = parseFloat(m[0]); return () => c; }
    const w = /^[a-z]+/i.exec(s.slice(i));
    if (w) {
      const name = w[0].toLowerCase();
      // longest known prefix (so "xsin(x)" or "ax" work)
      for (let L = name.length; L > 0; L--) {
        const k = name.slice(0, L);
        if (F[k] && s[i + L] === "(") { i += L; eat("("); const a = expr(); if (!eat(")")) throw new Error("')' eksik"); const fn = F[k]; return (v) => fn(a(v)); }
        if (L === 1 || k === "pi") {
          if (["x", "a", "b", "c", "t"].includes(k)) { i += 1; return (v) => v[k === "t" ? "x" : k]; }
          if (k === "e") { i += 1; return () => Math.E; }
          if (k === "pi") { i += 2; return () => Math.PI; }
        }
      }
      throw new Error("Bilinmeyen: " + name);
    }
    throw new Error("Beklenmeyen: " + (peek() || "son"));
  }
  const fn = expr(); if (i < s.length) throw new Error("Fazla: " + s.slice(i));
  return fn;
}

// ================================================================ interactive graph
const G = { funcs: [], view: { cx: 0, cy: 0, sx: 40, sy: 40 }, params: { a: 1, b: 1, c: 0 }, ready: false, hover: null };
const GCOL = ["#5eead4", "#f472b6", "#34d399", "#fbbf24"];
const PRESETS = {
  proj: { f: ["x*tan(a*pi/180) - 9.81*x^2/(2*b^2*cos(a*pi/180)^2)"], p: { a: [45, 5, 85, 1, "θ (°)"], b: [20, 5, 40, 1, "v₀ (m/s)"], c: [0, -5, 5, 1, "—"] }, v: { cx: 20, cy: 8, sx: 14, sy: 14 } },
  kin: { f: ["c + b*x + 0.5*a*x^2", "b + a*x"], p: { a: [2, -5, 5, 0.1, "a (m/s²)"], b: [3, -10, 10, 0.5, "v₀ (m/s)"], c: [0, -10, 10, 0.5, "x₀ (m)"] }, v: { cx: 4, cy: 10, sx: 50, sy: 12 } },
  decay: { f: ["b*exp(-a*x)", "b/2"], p: { a: [0.3, 0.05, 2, 0.05, "k (1/s)"], b: [1, 0.1, 2, 0.1, "[A]₀ (M)"], c: [0, 0, 1, 1, "—"] }, v: { cx: 6, cy: 0.5, sx: 50, sy: 250 } },
  gas: { f: ["a*8.314*b/x"], p: { a: [1, 0.1, 5, 0.1, "n (mol)"], b: [300, 100, 600, 10, "T (K)"], c: [0, 0, 1, 1, "—"] }, v: { cx: 25, cy: 250, sx: 14, sy: 0.6 } },
  trig: { f: ["a*sin(b*x+c)", "a*b*cos(b*x+c)"], p: { a: [1, 0.1, 3, 0.1, "a (genlik)"], b: [1, 0.2, 4, 0.1, "b (frekans)"], c: [0, -3.14, 3.14, 0.05, "c (faz)"] }, v: { cx: 0, cy: 0, sx: 50, sy: 60 } },
  poly: { f: ["x^3 - 4x + 1", "(a^3-4a+1) + (3a^2-4)(x-a)"], p: { a: [2, -3, 3, 0.1, "teğet noktası a"], b: [1, 0, 1, 1, "—"], c: [0, 0, 1, 1, "—"] }, v: { cx: 0, cy: 0, sx: 60, sy: 20 } },
};
let sliderDefs = { a: [1, -10, 10, 0.1, "a"], b: [1, -10, 10, 0.1, "b"], c: [0, -10, 10, 0.1, "c"] };
function initTools() {
  initUnits();
  if (G.ready) { drawGraph(); return; }
  G.ready = true;
  setFuncs(["sin(x)", "a*x^2 + b*x + c"]);
  renderSliders();
  const cv = $("#graph");
  new ResizeObserver(drawGraph).observe(cv);
  let drag = null;
  cv.addEventListener("mousedown", (e) => (drag = { x: e.clientX, y: e.clientY, cx: G.view.cx, cy: G.view.cy }));
  window.addEventListener("mouseup", () => (drag = null));
  cv.addEventListener("mousemove", (e) => {
    const r = cv.getBoundingClientRect(); G.hover = { x: e.clientX - r.left, y: e.clientY - r.top };
    if (drag) { G.view.cx = drag.cx - (e.clientX - drag.x) / G.view.sx; G.view.cy = drag.cy + (e.clientY - drag.y) / G.view.sy; }
    drawGraph();
  });
  cv.addEventListener("mouseleave", () => { G.hover = null; drawGraph(); });
  cv.addEventListener("wheel", (e) => {
    e.preventDefault();
    const k = e.deltaY < 0 ? 1.15 : 1 / 1.15, r = cv.getBoundingClientRect();
    const mx = (e.clientX - r.left - r.width / 2) / G.view.sx + G.view.cx, my = -(e.clientY - r.top - r.height / 2) / G.view.sy + G.view.cy;
    if (e.shiftKey) G.view.sy *= k; else if (e.altKey) G.view.sx *= k; else { G.view.sx *= k; G.view.sy *= k; }
    G.view.cx = mx - (e.clientX - r.left - r.width / 2) / G.view.sx; G.view.cy = my + (e.clientY - r.top - r.height / 2) / G.view.sy;
    drawGraph();
  }, { passive: false });
  $("#gReset").onclick = () => { G.view = { cx: 0, cy: 0, sx: 40, sy: 40 }; drawGraph(); };
  $("#gPreset").onchange = (e) => {
    const p = PRESETS[e.target.value]; if (!p) return;
    sliderDefs = p.p; G.params = { a: p.p.a[0], b: p.p.b[0], c: p.p.c[0] }; G.view = { ...p.v };
    setFuncs(p.f); renderSliders(); drawGraph();
  };
}
function setFuncs(list) {
  G.funcs = [0, 1, 2, 3].map((k) => ({ src: list[k] || "", fn: null, err: "" }));
  $("#gFuncs").innerHTML = G.funcs.map((f, k) => `<div class="flex items-center gap-2">
      <span class="w-3 h-3 rounded-full" style="background:${GCOL[k]}"></span><span class="font-mono text-xs text-slate-400">y${k + 1} =</span>
      <input data-fn="${k}" class="field flex-1 font-mono text-sm py-1 select-text" value="${esc(f.src)}" placeholder="ör. 2*x^2 - 3">
      <span data-err="${k}" class="text-[11px] text-rose-300 w-40 truncate"></span></div>`).join("");
  $$("[data-fn]").forEach((inp) => (inp.oninput = () => { compileFn(+inp.dataset.fn, inp.value); drawGraph(); }));
  G.funcs.forEach((f, k) => compileFn(k, f.src));
}
function compileFn(k, src) {
  const f = G.funcs[k]; f.src = src; f.fn = null; f.err = "";
  if (src.trim()) { try { f.fn = compileExpr(src); } catch (e) { f.err = e.message; } }
  const el = $(`[data-err="${k}"]`); if (el) el.textContent = f.err;
}
function renderSliders() {
  $("#gSliders").innerHTML = ["a", "b", "c"].map((p) => { const [v, mn, mx, st, label] = sliderDefs[p];
    return `<label class="text-xs text-slate-400"><span class="flex justify-between"><span>${esc(label)}</span><span class="font-mono text-slate-200" data-pv="${p}">${G.params[p] ?? v}</span></span>
      <input type="range" data-p="${p}" min="${mn}" max="${mx}" step="${st}" value="${G.params[p] ?? v}" class="w-full accent-indigo-400"></label>`; }).join("");
  $$("[data-p]").forEach((r) => (r.oninput = () => { G.params[r.dataset.p] = +r.value; $(`[data-pv="${r.dataset.p}"]`).textContent = r.value; drawGraph(); }));
}
function niceStep(pxPerUnit) { const raw = 80 / pxPerUnit, p = Math.pow(10, Math.floor(Math.log10(raw))); return [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw); }
function drawGraph() {
  const cv = $("#graph"); if (!cv || !cv.clientWidth) return;
  const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const { cx, cy, sx, sy } = G.view;
  const X = (x) => W / 2 + (x - cx) * sx, Y = (y) => H / 2 - (y - cy) * sy;
  const x0 = cx - W / 2 / sx, x1 = cx + W / 2 / sx, y0 = cy - H / 2 / sy, y1 = cy + H / 2 / sy;
  g.fillStyle = "#090c0b"; g.fillRect(0, 0, W, H);
  g.font = "11px ui-monospace, Menlo, monospace";
  const stx = niceStep(sx), sty = niceStep(sy);
  for (let x = Math.ceil(x0 / stx) * stx; x <= x1; x += stx) { g.strokeStyle = "rgba(255,255,255,.06)"; g.beginPath(); g.moveTo(X(x), 0); g.lineTo(X(x), H); g.stroke(); g.fillStyle = "#64748b"; g.fillText(+x.toPrecision(6), X(x) + 3, Math.min(H - 4, Math.max(12, Y(0) + 13))); }
  for (let y = Math.ceil(y0 / sty) * sty; y <= y1; y += sty) { g.strokeStyle = "rgba(255,255,255,.06)"; g.beginPath(); g.moveTo(0, Y(y)); g.lineTo(W, Y(y)); g.stroke(); if (Math.abs(y) > sty / 2) { g.fillStyle = "#64748b"; g.fillText(+y.toPrecision(6), Math.min(W - 40, Math.max(4, X(0) + 4)), Y(y) - 3); } }
  g.strokeStyle = "rgba(255,255,255,.35)"; g.lineWidth = 1.2;
  g.beginPath(); g.moveTo(0, Y(0)); g.lineTo(W, Y(0)); g.moveTo(X(0), 0); g.lineTo(X(0), H); g.stroke();
  const P = { ...G.params };
  G.funcs.forEach((f, k) => {
    if (!f.fn) return;
    g.strokeStyle = GCOL[k]; g.lineWidth = 2.2; g.beginPath(); let pen = false;
    for (let px = 0; px <= W; px += 1) {
      const x = x0 + px / sx; let y; try { y = f.fn({ ...P, x }); } catch (e) { y = NaN; }
      if (!isFinite(y) || Math.abs(Y(y)) > 1e5) { pen = false; continue; }
      if (pen) g.lineTo(px, Y(y)); else { g.moveTo(px, Y(y)); pen = true; }
    }
    g.stroke();
  });
  if (G.hover) {
    const x = x0 + G.hover.x / sx;
    g.strokeStyle = "rgba(255,255,255,.2)"; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(G.hover.x, 0); g.lineTo(G.hover.x, H); g.stroke(); g.setLineDash([]);
    const parts = [`x = ${x.toPrecision(5)}`];
    G.funcs.forEach((f, k) => { if (!f.fn) return; const y = f.fn({ ...P, x }); if (isFinite(y)) { g.fillStyle = GCOL[k]; g.beginPath(); g.arc(G.hover.x, Y(y), 4, 0, 7); g.fill(); parts.push(`y${k + 1} = ${y.toPrecision(5)}`); } });
    $("#gReadout").textContent = parts.join("   ");
  } else $("#gReadout").textContent = "";
}

// ================================================================ unit converter
const UNITS = {
  "Uzunluk": { m: 1, km: 1e3, cm: 1e-2, mm: 1e-3, "µm": 1e-6, nm: 1e-9, "Å": 1e-10, in: 0.0254, ft: 0.3048, mi: 1609.344 },
  "Kütle": { kg: 1, g: 1e-3, mg: 1e-6, "µg": 1e-9, t: 1e3, lb: 0.45359237, u: 1.66053906660e-27 },
  "Zaman": { s: 1, ms: 1e-3, "µs": 1e-6, min: 60, h: 3600, gün: 86400 },
  "Hız": { "m/s": 1, "km/h": 1 / 3.6, "cm/s": 0.01, mph: 0.44704, knot: 0.514444 },
  "İvme": { "m/s²": 1, g: 9.80665, "cm/s²": 0.01, "ft/s²": 0.3048 },
  "Kuvvet": { N: 1, kN: 1e3, dyn: 1e-5, kgf: 9.80665, lbf: 4.4482216 },
  "Enerji": { J: 1, kJ: 1e3, cal: 4.184, kcal: 4184, eV: 1.602176634e-19, kWh: 3.6e6, "L·atm": 101.325 },
  "Güç": { W: 1, kW: 1e3, hp: 745.699872 },
  "Basınç": { Pa: 1, kPa: 1e3, bar: 1e5, atm: 101325, mmHg: 133.322387, torr: 133.322368, psi: 6894.757 },
  "Hacim": { "m³": 1, L: 1e-3, mL: 1e-6, "cm³": 1e-6, "dm³": 1e-3, gal: 3.785411784e-3 },
  "Madde miktarı": { mol: 1, mmol: 1e-3, "µmol": 1e-6, tanecik: 1 / 6.02214076e23 },
  "Derişim": { "mol/L (M)": 1, "mmol/L (mM)": 1e-3, "mol/m³": 1e-3 },
  "Açı": { "°": Math.PI / 180, rad: 1, rev: 2 * Math.PI, grad: Math.PI / 200 },
  "Sıcaklık": { "°C": "C", K: "K", "°F": "F" },
};
let unitsReady = false;
function initUnits() {
  if (unitsReady) return; unitsReady = true;
  $("#uCat").innerHTML = Object.keys(UNITS).map((c) => `<option>${c}</option>`).join("");
  const fillUnits = () => { const u = Object.keys(UNITS[$("#uCat").value]); $("#uFrom").innerHTML = $("#uTo").innerHTML = u.map((x) => `<option>${x}</option>`).join(""); $("#uTo").selectedIndex = Math.min(1, u.length - 1); convertUnits(); };
  $("#uCat").onchange = fillUnits; $("#uVal").oninput = convertUnits; $("#uFrom").onchange = convertUnits; $("#uTo").onchange = convertUnits;
  $("#uSwap").onclick = () => { const a = $("#uFrom").value; $("#uFrom").value = $("#uTo").value; $("#uTo").value = a; convertUnits(); };
  fillUnits();
}
function toKelvin(v, u) { return u === "K" ? v : u === "°C" ? v + 273.15 : (v - 32) * 5 / 9 + 273.15; }
function fromKelvin(k, u) { return u === "K" ? k : u === "°C" ? k - 273.15 : (k - 273.15) * 9 / 5 + 32; }
function unitConvert(cat, v, from, to) {
  if (cat === "Sıcaklık") return fromKelvin(toKelvin(v, from), to);
  return v * UNITS[cat][from] / UNITS[cat][to];
}
function fmtU(x) { if (!isFinite(x)) return "—"; const a = Math.abs(x); return a !== 0 && (a >= 1e7 || a < 1e-4) ? x.toExponential(5).replace("e", " × 10^") : String(+x.toPrecision(8)); }
function convertUnits() {
  const cat = $("#uCat").value, v = parseFloat(($("#uVal").value || "").replace(",", ".").replace(/×\s*10\^/, "e"));
  if (!isFinite(v)) { $("#uOut").textContent = "—"; $("#uAll").innerHTML = ""; return; }
  $("#uOut").textContent = fmtU(unitConvert(cat, v, $("#uFrom").value, $("#uTo").value));
  $("#uAll").innerHTML = Object.keys(UNITS[cat]).map((u) => `<div class="flex justify-between border-b border-white/5 py-0.5"><span>${fmtU(unitConvert(cat, v, $("#uFrom").value, u))}</span><span class="text-slate-500">${esc(u)}</span></div>`).join("");
}

// ================================================================ boot
window.addEventListener("DOMContentLoaded", () => {
  bindDrop();
  initGenerator().catch(() => {});
  $("#examStart").onclick = startExam;
  $("#examTree").addEventListener("change", (e) => { const c = e.target.dataset.exc; if (c) $$(`[data-cn="${c}"]`).forEach((x) => (x.checked = e.target.checked)); });
});
