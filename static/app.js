/* StudyForge front-end (vanilla JS, Tailwind utility classes, KaTeX) */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const KIND_TR = { definition: "Tanım", law: "Yasa / İlke", equation: "Formül", example: "Örnek", note: "Not" };

const state = { tab: "library", lib: [], topicId: null, topic: null, kindFilter: "all", platform: "", topicView: "items",
  cards: [], cardIdx: 0, problems: [], allProblems: [], probIdx: 0, stepShown: 0, levelFilter: "all" };

// question difficulty (Beginner / Intermediate / Advanced); old data may still say kolay / orta / zor
const LEVELS = ["beginner", "intermediate", "advanced"];
const LEVEL_TXT = { beginner: "🟢 Beginner", intermediate: "🟡 Intermediate", advanced: "🔴 Advanced" };
const LEVEL_OLD = { kolay: "beginner", orta: "intermediate", zor: "advanced" };
const lvl = (l) => LEVEL_OLD[l] || l;
function levelTag(l) { l = lvl(l); return LEVEL_TXT[l] ? `<span class="level-tag level-${l}">${LEVEL_TXT[l]}</span>` : ""; }

/** “One more question” at a level: from the shared pool if there is an unused one, otherwise the AI writes it. */
async function moreQuestion(topicId, level, exclude, btn) {
  const label = btn ? btn.innerHTML : "";
  if (btn) { btn.disabled = true; btn.innerHTML = "⏳ Soru hazırlanıyor…"; }
  try {
    const r = await api("/api/problems/more", { method: "POST", json: { topic_id: topicId, level: lvl(level), exclude } });
    toast(r.source === "ai" ? "🤖 Yeni bir soru yazıldı ve havuza eklendi" : "📚 Havuzdan yeni bir soru geldi");
    return r.problem;
  } catch (e) { toast(esc(e.message), "err"); return null; }
  finally { if (btn) { btn.disabled = false; btn.innerHTML = label; } }
}

// ------------------------------------------------------------------ helpers
async function api(path, opts = {}) {
  const o = { ...opts };
  if (o.json !== undefined) { o.body = JSON.stringify(o.json); o.headers = { "Content-Type": "application/json" }; delete o.json; }
  const r = await fetch(path, o);
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.text();
  if (r.status === 401 && !path.startsWith("/api/auth/") && window.SFAuth) { SFAuth.show(); }
  if (!r.ok) throw new Error((data && data.detail) || r.statusText);
  return data;
}
function toast(msg, kind = "ok") {
  const d = document.createElement("div");
  d.className = "toast " + (kind === "err" ? "text-rose-300" : "text-slate-200");
  d.innerHTML = msg;
  $("#toasts").appendChild(d);
  if (kind === "err") { d.style.cursor = "pointer"; d.title = "Kapat"; d.onclick = () => d.remove(); }
  setTimeout(() => d.remove(), kind === "err" ? 12000 : 3500);
}
function tex(latex, display = true) {
  if (!latex) return "";
  try { return katex.renderToString(latex, { displayMode: display, throwOnError: false, strict: "ignore", trust: false }); }
  catch (e) { return `<code>${esc(latex)}</code>`; }
}
function mathify(el) {
  if (window.renderMathInElement) renderMathInElement(el, { delimiters: [
    { left: "$$", right: "$$", display: true }, { left: "$", right: "$", display: false },
    { left: "\\(", right: "\\)", display: false }, { left: "\\[", right: "\\]", display: true }], throwOnError: false });
}
async function copyText(text) {
  if (state.platform === "darwin") {
    try { const r = await api("/api/clipboard", { method: "POST", json: { text } }); if (r.ok) return true; } catch (e) {}
  }
  try { await navigator.clipboard.writeText(text); return true; } catch (e) {}
  const ta = $("#clipHelper"); ta.value = text; ta.select();
  try { return document.execCommand("copy"); } catch (e) { return false; }
}
function allTopics() { return state.lib.flatMap((c) => c.topics.map((t) => ({ ...t, course: c.name, icon: c.icon }))); }
function topicOptions(sel, { all = false, none = false } = {}) {
  const opts = [];
  if (all) opts.push(`<option value="">Tüm konular</option>`);
  if (none) opts.push(`<option value="">➕ Yeni konu oluştur (AI Generated)</option>`);
  for (const c of state.lib) {
    if (!c.topics.length) continue;
    opts.push(`<optgroup label="${esc(c.icon + " " + c.name)}">` + c.topics.map((t) => `<option value="${t.id}">${esc(t.title)}</option>`).join("") + `</optgroup>`);
  }
  const prev = sel.value; sel.innerHTML = opts.join("");
  if ([...sel.options].some((o) => o.value === prev)) sel.value = prev;
}

// ------------------------------------------------------------------ casio keys
function keyClass(k) {
  if (/^[0-9.]+$/.test(k)) return "num";
  if (k === "SHIFT") return "shift";
  if (k === "=") return "eq";
  if (k === "(" || k === ")") return "paren";
  if (k === "(-)") return "neg";
  return "";
}
function groupKeys(keys) {
  const out = []; let num = "";
  for (const k of keys) { if (/^[0-9.]$/.test(k)) { num += k; continue; } if (num) { out.push(num); num = ""; } out.push(k); }
  if (num) out.push(num);
  return out;
}
function keysHtml(keys) {
  return groupKeys(keys).map((k) => `<span class="key ${keyClass(k)}">${esc(k)}</span>`).join("");
}
function casioBox(step) {
  if (step.casio_error) return `<div class="casio text-xs text-rose-300">Casio ifadesi çevrilemedi: ${esc(step.casio_error)}</div>`;
  if (!step.casio_keys || !step.casio_keys.length) return "";
  const opens = step.casio_keys.filter((k) => k === "(").length;
  const warn = (step.casio_warnings || []).map((w) => `<li>${esc(w)}</li>`).join("");
  return `<div class="casio mt-3">
    <div class="flex items-center justify-between mb-2">
      <span class="text-[11px] font-semibold tracking-widest text-slate-400">CASIO fx-82MS · TUŞ SIRASI</span>
      <span class="text-[11px] text-slate-500">${opens ? `${opens} parantez aç / ${opens} kapat` : "parantez yok"}</span>
    </div>
    <div class="flex flex-wrap items-center">${keysHtml(step.casio_keys)}</div>
    <div class="flex items-center gap-3 mt-3">
      <div class="lcd flex-1">${esc(step.result || "")}</div>
      ${step.unit ? `<span class="text-sm text-slate-400">${esc(step.unit)}</span>` : ""}
    </div>
    ${warn ? `<ul class="mt-2 text-[11px] text-amber-300/80 list-disc pl-4">${warn}</ul>` : ""}
  </div>`;
}

// ------------------------------------------------------------------ tabs
function setTab(name) {
  state.tab = name;
  $$("#tabs .tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === name);
    if (b.dataset.tab === name && $("#pageTitle")) $("#pageTitle").textContent = $(".tl", b).textContent;
  });
  $$(".tabpane").forEach((p) => p.classList.toggle("hidden", p.id !== "tab-" + name));
  if (name === "cards") loadCards();
  if (name === "practice") loadProblems();
  if (name === "bridge") refreshBridge();
  if (name === "export") renderExportTree();
  if (name === "exam") renderExamSetup();
  if (name === "tools") initTools();
  if (name === "lesson") openLessonsTab();
  if (name === "final") openFinalTab();
}

// ------------------------------------------------------------------ library
async function loadLibrary() {
  state.lib = await api("/api/library");
  renderTree();
  $("#courseNames").innerHTML = state.lib.map((c) => `<option value="${esc(c.name)}">`).join("");
  for (const s of ["#cardTopic", "#probTopic", "#brTopic"]) topicOptions($(s), { all: s !== "#brTopic" });
  topicOptions($("#imTopic"), { none: true });
  if (!state.topicId) { const first = allTopics()[0]; if (first) state.topicId = first.id; }
  if (state.topicId) openTopic(state.topicId); else $("#topicView").innerHTML = emptyLibrary();
}
function emptyLibrary() {
  return `<div class="h-full grid place-items-center text-center text-slate-400"><div><div class="text-5xl mb-3">📚</div>Henüz konu yok. Sol üstten bir ders PDF'i yükle.</div></div>`;
}
const COURSE_DOTS = ["#5eead4", "#fbbf24", "#f472b6", "#38bdf8", "#a3e635", "#c084fc"];
function renderSideCourses() {
  const box = $("#sideCourses"); if (!box) return;
  box.innerHTML = state.lib.map((c, i) => `<button class="side-course" data-sidecourse="${c.id}">
      <span class="dot" style="background:${COURSE_DOTS[i % COURSE_DOTS.length]}"></span>
      <span class="truncate">${esc(c.name)}</span><span class="n">${c.topics.length}</span></button>`).join("");
}
function renderTree() {
  renderSideCourses();
  $("#courseTree").innerHTML = state.lib.map((c, ci) => `
    <div class="course-group" style="--cc:${COURSE_DOTS[ci % COURSE_DOTS.length]}">
      <div class="course-head group">
        <span class="truncate">${esc(c.icon)} ${esc(c.name)}</span><span class="course-n">${c.topics.length}</span>
        ${c.topics.length ? "" : `<button class="admin-only opacity-0 group-hover:opacity-100 text-slate-500 hover:text-rose-400" data-delcourse="${c.id}" title="Boş dersi sil">✕</button>`}
      </div>
      ${c.topics.map((t) => `<div class="tree-topic ${t.id === state.topicId ? "active" : ""}" data-topic="${t.id}">
          <span class="truncate flex-1">${t.mine ? `<span title="Sadece sen görüyorsun">🔒</span> ` : ""}${esc(t.title)}</span>
          <span class="text-[10px] text-slate-500">${t.formulas}ƒ · ${t.cards}🃏</span></div>`).join("") ||
        `<div class="px-3 py-1 text-xs text-slate-600 italic">boş</div>`}
    </div>`).join("");
}
async function openTopic(id) {
  state.topicId = id;
  $$(".tree-topic").forEach((e) => e.classList.toggle("active", +e.dataset.topic === id));
  try { state.topic = await api(`/api/topics/${id}`); } catch (e) { state.topicId = null; $("#topicView").innerHTML = emptyLibrary(); return; }
  renderTopic();
}
function renderTopic() {
  const t = state.topic; if (!t) return;
  const counts = {}; t.items.forEach((i) => (counts[i.kind] = (counts[i.kind] || 0) + 1));
  const kinds = ["all", "equation", "definition", "law", "example", "note"].filter((k) => k === "all" || counts[k]);
  const items = t.items.filter((i) => state.kindFilter === "all" || i.kind === state.kindFilter);
  const courseOpts = state.lib.map((c) => `<option value="${c.id}" ${c.id === t.course_id ? "selected" : ""}>${esc(c.icon + " " + c.name)}</option>`).join("");
  $("#topicView").innerHTML = `
    <div class="max-w-5xl mx-auto">
      <button class="mobile-only btn-ghost mb-3" data-act="back">← Konular</button>
      <div class="topic-head flex items-start gap-4">
        <div class="flex-1">
          <div class="text-xs font-semibold tracking-widest text-indigo-300 uppercase">${esc(t.icon)} ${esc(t.course)}</div>
          <h1 class="text-2xl md:text-3xl font-bold text-white mt-1 break-words">${esc(t.title)}</h1>
          <p class="text-slate-400 mt-2 max-w-3xl">${esc(t.summary || "")}</p>
          ${t.lesson ? `<button class="lesson-link mt-3" data-act="lesson" title="Bu notlar bu haftanın konusu">📖 ${esc(t.lesson.course || "")}${t.lesson.week ? ` · Hafta ${t.lesson.week}` : ""} · <b>${esc(t.lesson.title)}</b> <span class="opacity-70">→ Konu anlatımını aç</span></button>` : ""}
          <div class="text-xs text-slate-500 mt-2">Kaynak: ${esc(t.source_file || "-")} · ${t.photo_count ? t.photo_count + " fotoğraf" : t.slides.length + " slayt"} · ${t.items.length} öğe · ${t.flashcard_count} kart · ${t.problem_count} soru${t.mine ? ` · <span class="text-amber-300">🔒 Sadece sen görüyorsun</span>` : ""}${t.level ? ` · 📊 Zorluk: ${levelTag(t.level)}` : ""}</div>
        </div>
        <div class="topic-actions flex flex-col gap-2 shrink-0">
          <button class="btn-primary" data-act="study">🧠 Kartları çalış</button>
          <button class="btn-ghost" data-act="practice">🧮 Pratik yap</button>
          <button class="btn-ghost" data-act="prompt">📋 Tüm konu için istem</button>
          <button class="btn-ghost" data-act="pdf">📄 iPad PDF</button>
          <button class="btn-ghost" data-act="lesson">📖 Konu anlatımı</button>
          ${t.can_edit && !(t.images && t.images.length) && typeof _aiPhotos !== "undefined" && _aiPhotos ? `<button class="btn-ghost" data-act="aidoc">🤖 Yapay zekâ ile analiz et</button>` : ""}
        </div>
      </div>
      ${typeof photoGallery === "function" ? photoGallery(t) : ""}
      <div class="flex gap-1 mt-6 p-1 rounded-xl bg-white/5 w-fit text-sm">
        ${[["items", "🗂 Tüm öğeler"], ["sub", "📑 Alt başlıklar"], ["formulas", "🧾 Formül kartları"]].map(([k, l]) =>
          `<button class="px-3 py-1.5 rounded-lg ${state.topicView === k ? "bg-indigo-500/30 text-white" : "text-slate-400 hover:text-white"}" data-view="${k}">${l}</button>`).join("")}
      </div>
      <div id="topicAlt" class="${state.topicView === "items" ? "hidden" : ""} mt-5"></div>
      <div class="${state.topicView === "items" ? "" : "hidden"}">
      <div class="flex flex-wrap items-center gap-2 mt-6 mb-4">
        ${kinds.map((k) => `<button class="chip ${state.kindFilter === k ? "on" : ""}" data-kind="${k}">${k === "all" ? "Tümü" : KIND_TR[k]} ${k === "all" ? t.items.length : counts[k]}</button>`).join("")}
        <div class="${t.can_edit ? "" : "hidden"} ml-auto flex items-center gap-2 text-xs text-slate-500">Ders: <select class="field py-1 text-xs" id="moveCourse">${courseOpts}</select>
          <button class="btn-xs hover:!bg-rose-500/20" data-act="delete">🗑 Sil</button></div>
      </div>
      <div class="grid grid-cols-2 gap-3">
        ${items.map((i) => `<div class="card item kind-${i.kind} p-4">
            <div class="kind-badge">${KIND_TR[i.kind] || i.kind}</div>
            <div class="font-semibold text-white mt-1">${esc(i.title)}</div>
            ${i.latex ? `<div class="mt-1 text-slate-100">${tex(i.latex)}</div>` : ""}
            ${i.body && !(i.kind === "equation" && i.latex && i.body.length < 4) ? `<div class="text-sm text-slate-400 mt-1 whitespace-pre-line">${esc(i.body)}</div>` : ""}
          </div>`).join("") || `<div class="text-slate-500 text-sm">Bu filtrede öğe yok.</div>`}
      </div>
      </div>
      ${poolSection(t)}
      <h2 class="text-lg font-semibold text-white mt-10 mb-3">${t.photo_count ? "Fotoğraflardaki yazı" : "Slaytlar"}</h2>
      <div class="grid gap-2">
        ${t.slides.map((s) => `<details class="card px-4 py-3">
            <summary class="cursor-pointer flex items-center gap-3"><span class="text-xs text-slate-500 w-10">#${s.page_no}</span>
              <span class="flex-1 text-slate-200">${esc(s.title || "(başlıksız slayt)")}</span>
              <button class="btn-xs" data-slideprompt="${s.id}">📋 Soru Üretme İstemini Kopyala</button></summary>
            <pre class="mt-3 text-xs text-slate-400 whitespace-pre-wrap font-sans select-text">${esc(s.clean_text)}</pre></details>`).join("")}
      </div>
    </div>`;
  if (state.topicView !== "items") renderTopicAlt();
}

function poolSection(t) {
  const p = t.pool || {};
  if (!p.topics) return "";
  return `
      <div class="mt-10 card p-4 border border-sky-400/20">
        <div class="flex flex-wrap items-center gap-2">
          <h2 class="text-lg font-semibold text-white">🌐 Ortak havuz</h2>
          <span class="text-xs text-slate-400">Aynı konudaki ${p.topics} başka yüklemeden · ${p.items.length} ek formül/tanım · ${p.problems} soru (pratik ve kartlara eklendi)</span>
          ${p.problems ? `<button class="btn-xs ml-auto" data-act="practice">🧮 Havuz sorularıyla pratik</button>` : ""}
        </div>
        <div class="grid grid-cols-2 gap-3 mt-3">
          ${p.items.map((i) => `<div class="card item kind-${i.kind} p-4">
            <div class="kind-badge">${KIND_TR[i.kind] || i.kind}</div>
            <div class="font-semibold text-white mt-1">${esc(i.title)}</div>
            ${i.latex ? `<div class="mt-1 text-slate-100">${tex(i.latex)}</div>` : ""}
            ${i.body ? `<div class="text-sm text-slate-400 mt-1 whitespace-pre-line">${esc(i.body)}</div>` : ""}
          </div>`).join("")}
        </div>
      </div>`;
}

// ------------------------------------------------------------------ flashcards
async function loadCards() {
  const tid = $("#cardTopic").value;
  const q = new URLSearchParams(); if (tid) q.set("topic_id", tid); if ($("#cardDue").checked) q.set("due_only", "true");
  state.cards = await api("/api/flashcards?" + q);
  state.cardIdx = Math.min(state.cardIdx, Math.max(0, state.cards.length - 1));
  renderCard();
}
function renderCard(flipped = false) {
  const fc = $("#flashcard"); fc.classList.toggle("flipped", flipped);
  const c = state.cards[state.cardIdx];
  const n = state.cards.length;
  $("#cardCounter").textContent = n ? `Kart ${state.cardIdx + 1} / ${n}` : "Kart yok";
  $("#cardProgress").style.width = n ? ((state.cardIdx + 1) / n) * 100 + "%" : "0";
  if (!c) { $("#cardFront").textContent = "Bu seçimde kart yok 🎉"; $("#cardBackLatex").innerHTML = ""; $("#cardBackText").textContent = ""; $("#cardBox").textContent = ""; $("#cardTopicLabel").textContent = ""; return; }
  $("#cardTopicLabel").textContent = `${c.course} · ${c.topic}`;
  $("#cardBox").innerHTML = `Kutu ${"●".repeat(c.box)}${"○".repeat(5 - c.box)} · ${c.origin === "ai" ? "🤖 AI" : c.origin}`;
  $("#cardFront").innerHTML = esc(c.front); mathify($("#cardFront"));
  setTimeout(() => {  // render back after flip starts so it doesn't flash
    $("#cardBackLatex").innerHTML = c.back_latex ? tex(c.back_latex) : "";
    $("#cardBackText").innerHTML = esc(c.back_text || ""); mathify($("#cardBackText"));
  }, flipped ? 0 : 120);
}
function flipCard() { $("#flashcard").classList.toggle("flipped"); }
function moveCard(d) { if (!state.cards.length) return; state.cardIdx = (state.cardIdx + d + state.cards.length) % state.cards.length; renderCard(); }
async function gradeCard(g) {
  const c = state.cards[state.cardIdx]; if (!c) return;
  const r = await api(`/api/flashcards/${c.id}/review`, { method: "POST", json: { grade: g } });
  c.box = r.box; toast(["🔁 Tekrar kutusuna (1)", "🟡 Aynı kutuda", "✅ Bir üst kutuya"][g] + ` · Kutu ${r.box}`);
  moveCard(1);
}
function shuffleCards() { for (let i = state.cards.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [state.cards[i], state.cards[j]] = [state.cards[j], state.cards[i]]; } state.cardIdx = 0; renderCard(); toast("🔀 Karıştırıldı"); }

// ------------------------------------------------------------------ practice
async function loadProblems() {
  const tid = $("#probTopic").value;
  state.allProblems = await api("/api/problems" + (tid ? `?topic_id=${tid}` : ""));
  applyLevelFilter();
}
/** Practice list = the loaded questions at the chosen level, Beginner first. */
function applyLevelFilter(keepIdx = true) {
  const f = state.levelFilter;
  const rank = (p) => LEVELS.indexOf(lvl(p.level));
  state.problems = state.allProblems.filter((p) => f === "all" || lvl(p.level) === f)
    .map((p, i) => [p, i]).sort((a, b) => rank(a[0]) - rank(b[0]) || a[1] - b[1]).map((x) => x[0]);
  state.probIdx = keepIdx ? Math.min(state.probIdx, Math.max(0, state.problems.length - 1)) : 0;
  renderLevelChips(); renderProbList(); renderProblem();
}
function renderLevelChips() {
  const n = (l) => state.allProblems.filter((p) => l === "all" || lvl(p.level) === l).length;
  $("#probLevels").innerHTML = ["all", ...LEVELS].map((l) => `<button class="chip ${state.levelFilter === l ? "on" : ""}" data-lvl="${l}">${l === "all" ? "Tümü" : LEVEL_TXT[l]} ${n(l)}</button>`).join("");
}
function renderProbList() {
  $("#probList").innerHTML = state.problems.map((p, i) => `<div class="tree-topic ${i === state.probIdx ? "active" : ""}" data-prob="${i}">
      <span class="text-xs text-slate-500 w-5">${i + 1}</span><span class="flex-1 truncate">${esc(p.title)}</span>
      <span class="level-dot level-${lvl(p.level)}" title="${esc(LEVEL_TXT[lvl(p.level)] || "")}"></span>
      ${p.origin === "ai" ? `<span title="AI">🤖</span>` : ""}</div>`).join("") || `<div class="p-3 text-slate-500 text-sm">${state.allProblems.length ? "Bu seviyede soru yok. Başka bir seviye seç." : "Soru yok. AI Köprüsü ile soru paketi içe aktarabilirsin."}</div>`;
}
function renderProblem() {
  const p = state.problems[state.probIdx];
  state.stepShown = 0;
  if (!p) { $("#probView").innerHTML = `<div class="text-slate-500">Soru seçilmedi.</div>`; return; }
  $("#probView").innerHTML = `<div class="max-w-4xl mx-auto">
      <button class="mobile-only btn-ghost mb-3" data-act="probback">← Sorular</button>
      <div class="text-xs font-semibold tracking-widest text-indigo-300 uppercase">${esc(p.topic)} · Açı modu: ${esc(p.angle_mode || "Deg")}</div>
      <h1 class="text-2xl font-bold text-white mt-1">${esc(p.title)}</h1>
      <div class="mt-2">${levelTag(p.level)}</div>
      <div class="card p-5 mt-4 text-[1.02rem] leading-relaxed text-slate-100 select-text" id="pq">${esc(p.question)}</div>
      ${window.problemFig ? problemFig(p.pool_key, p.title) : ""}
      ${p.given && p.given.length ? `<div class="flex flex-wrap gap-2 mt-3">${p.given.map((g) => `<span class="chip">${esc(g)}</span>`).join("")}</div>` : ""}
      <div class="flex flex-wrap items-center gap-2 mt-6">
        <button class="btn-primary" id="nextStep">▶ Sonraki adım (N)</button>
        <button class="btn-ghost" id="allSteps">Tümünü göster (A)</button>
        <button class="btn-ghost" id="resetSteps">↺ Sıfırla</button>
        <button class="btn-ghost" id="moreProb" title="Aynı konu ve seviyede yeni bir soru">➕ ${esc((LEVEL_TXT[lvl(p.level)] || "").replace(/^\S+\s/, ""))} bir soru daha</button>
        <span class="ml-auto text-xs text-slate-500" id="stepCounter"></span>
        ${p.origin === "ai" ? `<button class="admin-only btn-xs" id="delProb">🗑 Sil</button>` : ""}
      </div>
      <div id="steps" class="grid gap-4 mt-5">
        ${p.steps.map((s, i) => `<div class="step card p-5" data-step="${i}">
            <div class="flex items-center gap-3"><span class="grid place-items-center w-7 h-7 rounded-full bg-indigo-500/20 text-indigo-200 text-sm font-bold">${i + 1}</span>
            <span class="text-slate-200">${esc(s.text || "")}</span></div>
            ${s.latex ? `<div class="mt-2 pl-10">${tex(s.latex)}</div>` : ""}
            ${s.result && !(s.casio_keys && s.casio_keys.length) ? `<div class="pl-10 text-sm text-slate-300">= ${esc(s.result)} ${esc(s.unit || "")}</div>` : ""}
            <div class="pl-10">${casioBox(s)}</div>
          </div>`).join("")}
      </div>
      <div id="answer" class="step card p-5 mt-4 border-emerald-500/30"><span class="kind-badge" style="--k:#34d399">Cevap</span><div class="text-lg text-white mt-1">${esc(p.answer || "-")}</div></div>
    </div>`;
  mathify($("#pq")); mathify($("#steps"));
  updateSteps();
}
function updateSteps() {
  const p = state.problems[state.probIdx]; if (!p) return;
  $$("#steps .step").forEach((el, i) => { el.classList.toggle("shown", i < state.stepShown); el.style.display = i < state.stepShown ? "" : "none"; });
  const done = state.stepShown >= p.steps.length;
  $("#answer").classList.toggle("shown", done); $("#answer").style.display = done ? "" : "none";
  $("#stepCounter").textContent = `${Math.min(state.stepShown, p.steps.length)} / ${p.steps.length} adım`;
  const last = $$("#steps .step")[state.stepShown - 1]; if (last) last.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
function nextStep() { const p = state.problems[state.probIdx]; if (p && state.stepShown <= p.steps.length) { state.stepShown++; updateSteps(); } }
let casioTimer;
function casioLive() {
  clearTimeout(casioTimer);
  casioTimer = setTimeout(async () => {
    const expr = $("#casioExpr").value.trim(); if (!expr) { $("#casioOut").innerHTML = ""; return; }
    try { const r = await api("/api/casio?expr=" + encodeURIComponent(expr)); $("#casioOut").innerHTML = `<div class="flex flex-wrap">${keysHtml(r.keys)}</div><div class="lcd mt-2">${esc(r.result)}</div>`; }
    catch (e) { $("#casioOut").innerHTML = `<span class="text-rose-300">${esc(e.message)}</span>`; }
  }, 250);
}

// ------------------------------------------------------------------ AI bridge
async function refreshBridge() {
  const tid = $("#brTopic").value || (allTopics()[0] || {}).id; if (!tid) return;
  $("#brTopic").value = tid;
  const t = await api(`/api/topics/${tid}`);
  const prevSlide = $("#brSlide").value;
  $("#brSlide").innerHTML = `<option value="">Tüm slaytlar</option>` + t.slides.map((s) => `<option value="${s.id}">#${s.page_no} ${esc(s.title || "")}</option>`).join("");
  if ([...$("#brSlide").options].some((o) => o.value === prevSlide)) $("#brSlide").value = prevSlide;
  if (!$("#imTopic").value) $("#imTopic").value = tid;
  await loadPrompt();
}
async function loadPrompt() {
  const q = new URLSearchParams({ topic_id: $("#brTopic").value, n: $("#brN").value || 5 });
  if ($("#brSlide").value) q.set("slide_id", $("#brSlide").value);
  $("#brPrompt").value = (await api("/api/prompt?" + q)).prompt;
}
async function copyPrompt(topicId, slideId) {
  const q = new URLSearchParams({ topic_id: topicId, n: 5 }); if (slideId) q.set("slide_id", slideId);
  const { prompt } = await api("/api/prompt?" + q);
  (await copyText(prompt)) ? toast("📋 İstem kopyalandı. Yapay zekaya yapıştır, dönen JSON'u <b>AI Köprüsü</b>'ne aktar.") : toast("Kopyalanamadı", "err");
}
async function doImport(raw) {
  const tid = $("#imTopic").value;
  try {
    const r = await api("/api/import", { method: "POST", json: { json: raw, topic_id: tid ? +tid : null } });
    $("#imResult").innerHTML = `<span class="text-emerald-300">✅ ${r.problems} soru, ${r.flashcards} kart içe aktarıldı.</span>` +
      (r.warnings.length ? `<ul class="text-amber-300 text-xs mt-1 list-disc pl-4">${r.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>` : "");
    await loadLibrary(); $("#imTopic").value = String(r.topic_id);
  } catch (e) { $("#imResult").innerHTML = `<span class="text-rose-300">❌ ${esc(e.message)}</span>`; }
}

// ------------------------------------------------------------------ export
function renderExportTree() {
  $("#exTree").innerHTML = state.lib.filter((c) => c.topics.length).map((c) => `<div>
      <label class="radio font-semibold text-white"><input type="checkbox" data-excourse="${c.id}"> ${esc(c.icon + " " + c.name)}</label>
      <div class="pl-6 grid gap-1">${c.topics.map((t) => `<label class="radio"><input type="checkbox" data-extopic="${t.id}" data-c="${c.id}" ${t.id === state.topicId ? "checked" : ""}> ${esc(t.title)} <span class="text-xs text-slate-500">${t.formulas} formül</span></label>`).join("")}</div></div>`).join("");
}
async function doExport() {
  const ids = $$("[data-extopic]:checked").map((e) => +e.dataset.extopic);
  if (!ids.length) return toast("En az bir konu seç", "err");
  $("#exGo").disabled = true; $("#exResult").textContent = "Oluşturuluyor…";
  try {
    const r = await api("/api/export", { method: "POST", json: { topic_ids: ids, page: $("input[name=page]:checked").value, include_problems: $("#exProblems").checked } });
    $("#exResult").innerHTML = `<div class="text-emerald-300">✅ Hazır</div>${state.platform === "web" ? `<div class="my-2"></div>` : `<div class="text-xs text-slate-400 break-all my-2 select-text">${esc(r.path)}</div>`}
      <div class="flex gap-2 flex-wrap">${state.platform === "darwin" ? `<button class="btn-xs" data-open="${esc(r.path)}">Aç</button><button class="btn-xs" data-reveal="${esc(r.path)}">Finder'da göster</button>` : ""}
      <a class="btn-xs" href="${r.url}" target="_blank" download>İndir</a></div>`;
  } catch (e) { $("#exResult").innerHTML = `<span class="text-rose-300">${esc(e.message)}</span>`; }
  $("#exGo").disabled = false;
}

// ------------------------------------------------------------------ search
let searchTimer;
function onSearch() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    const q = $("#search").value.trim(); const box = $("#searchResults");
    if (!q) { box.classList.add("hidden"); return; }
    const res = await api("/api/search?q=" + encodeURIComponent(q));
    box.innerHTML = res.length ? res.map((r) => `<div class="px-4 py-3 border-b border-white/5 hover:bg-white/5 cursor-pointer" data-goto="${r.topic_id}" data-type="${r.type}">
        <div class="text-[10px] uppercase tracking-wider text-indigo-300">${esc(KIND_TR[r.type] || ({ topic: "Konu", flashcard: "Kart", problem: "Soru" }[r.type]) || r.type)} · ${esc(r.topic || "")}</div>
        <div class="text-sm text-white">${esc(r.title)}</div>
        ${r.latex ? `<div class="text-sm">${tex(r.latex, false)}</div>` : ""}
        <div class="text-xs text-slate-400 line-clamp-2">${esc((r.snippet || "").slice(0, 160))}</div></div>`).join("")
      : `<div class="p-4 text-sm text-slate-500">Sonuç yok</div>`;
    box.classList.remove("hidden");
  }, 200);
}

// ------------------------------------------------------------------ upload
function openUpload() {
  $("#uploadModal").classList.remove("hidden"); $("#upStatus").textContent = ""; if (state.topic) $("#upCourse").value = state.topic.course;
  api("/api/my-usage").then((u) => {
    if (!u.limited) { $("#upUsage").textContent = ""; return; }
    const left = Math.max(0, u.ai_per_day - u.ai_today);
    $("#upUsage").innerHTML = `Alanın: ${u.used_mb} / ${u.quota_mb} MB · son 24 saatte ${u.uploads_today} / ${u.uploads_per_day} yükleme · PDF en fazla ${u.doc_mb} MB, fotoğraf ${u.photo_mb} MB (tek seferde ${u.photos_per_upload} adet)` +
      (u.own_key ? `<br><span class="text-emerald-300">🤖 Kendi Gemini anahtarınla okunuyor, ortak sınır yok.</span>` :
        `<span class="block mt-2 px-3 py-2 rounded-lg bg-amber-500/10 border border-amber-400/30 text-amber-200">🤖 Ortak anahtarla bugün <b>${left} / ${u.ai_per_day}</b> yapay zekâ okuma hakkın kaldı.
         <button type="button" id="upAddKey" class="underline font-semibold">Kendi ücretsiz anahtarını ekle</button>, sınırsız oku.</span>`);
    const b = $("#upAddKey"); if (b) b.onclick = () => window.SFAuth && SFAuth.keyModal();
  }).catch(() => {});
}
async function doUpload(ev) {
  ev.preventDefault();
  const files = [...$("#upFile").files]; if (!files.length) return toast("Önce bir dosya seç", "err");
  const course = $("#upCourse").value || "Uncategorized", title = $("#upTitle").value;
  const photos = files.filter(isPhoto), docs = files.filter((f) => !isPhoto(f));
  const status = (m) => { $("#upStatus").textContent = m; };
  $("#upGo").disabled = true;
  let last = null;
  try {
    for (const f of docs) {
      const fd = new FormData(); fd.append("file", f); fd.append("course", course); fd.append("title", docs.length === 1 ? title : "");
      status(`⏳ ${f.name} ayrıştırılıyor…`);
      const r = await api("/api/upload", { method: "POST", body: fd });
      const ai = await analyzeDoc(r.topic_id, status);
      if (ai) { toast(aiSummary(ai.title || r.title, ai.counts, ai.lesson)); last = r; continue; }
      const c = r.counts;
      toast(`✅ <b>${esc(r.title)}</b>: ${c.pages} sayfa · ${c.equation || 0} formül · ${c.definition || 0} tanım · ${c.law || 0} yasa · ${c.example || 0} örnek · ${c.flashcards} kart`);
      last = r;
    }
    if (photos.length) {
      const r = await uploadPhotos(photos, course, docs.length ? "" : title, status);
      toast(photoSummary(r));
      last = r;
    }
    $("#uploadModal").classList.add("hidden"); $("#uploadForm").reset(); $("#upName").textContent = "PDF / PPTX / DOCX ya da tahta fotoğrafları (JPG, PNG, HEIC) sürükle veya tıkla";
    if (last) { state.topicId = last.topic_id; await loadLibrary(); }
  } catch (e) { $("#upStatus").innerHTML = `<span class="text-rose-300">❌ ${esc(e.message)}</span>`; }
  $("#upGo").disabled = false;
}

// ------------------------------------------------------------------ events
function bind() {
  $("#tabs").addEventListener("click", (e) => { const b = e.target.closest("[data-tab]"); if (b) setTab(b.dataset.tab); });
  $("#sideCourses")?.addEventListener("click", (e) => {
    const b = e.target.closest("[data-sidecourse]"); if (!b) return;
    const c = state.lib.find((x) => String(x.id) === b.dataset.sidecourse);
    setTab("library");
    if (c && c.topics.length) openTopic(c.topics[0].id);
  });
  (function headerDate() {
    const d = new Date();
    const day = d.toLocaleDateString("tr-TR", { weekday: "short" }).toLocaleUpperCase("tr-TR");
    const date = d.toLocaleDateString("tr-TR", { day: "numeric", month: "short" }).toLocaleUpperCase("tr-TR");
    if ($("#dateText")) $("#dateText").textContent = `${day} · ${date}`;
  })();
  $("#courseTree").addEventListener("click", async (e) => {
    const d = e.target.closest("[data-delcourse]");
    if (d) { await api(`/api/courses/${d.dataset.delcourse}`, { method: "DELETE" }); return loadLibrary(); }
    const t = e.target.closest("[data-topic]"); if (t) { state.kindFilter = "all"; openTopic(+t.dataset.topic); $("#tab-library").classList.add("detail"); $("#topicView").scrollTop = 0; }
  });
  $("#topicView").addEventListener("click", async (e) => {
    const k = e.target.closest("[data-kind]"); if (k) { state.kindFilter = k.dataset.kind; renderTopic(); return; }
    const v = e.target.closest("[data-view]"); if (v) { state.topicView = v.dataset.view; renderTopic(); return; }
    const fc = e.target.closest("[data-copytex]"); if (fc) { (await copyText(fc.dataset.copytex)) && toast("LaTeX kopyalandı"); return; }
    const sp = e.target.closest("[data-slideprompt]"); if (sp) { e.preventDefault(); copyPrompt(state.topicId, +sp.dataset.slideprompt); return; }
    const a = e.target.closest("[data-act]"); if (!a) return;
    const act = a.dataset.act;
    if (act === "study") { $("#cardTopic").value = state.topicId; state.cardIdx = 0; setTab("cards"); }
    if (act === "practice") { $("#probTopic").value = state.topicId; state.probIdx = 0; setTab("practice"); }
    if (act === "prompt") copyPrompt(state.topicId);
    if (act === "pdf") setTab("export");
    if (act === "reocr") rerunOcr(state.topic);
    if (act === "lesson") lessonForTopic(state.topic);
    if (act === "aidoc") {
      toast("🤖 Yapay zekâ dokümanı inceliyor… (1-3 dk, sayfayı kapatma)");
      const r = await analyzeDoc(state.topicId);
      if (r) { toast(aiSummary(r.title, r.counts, r.lesson)); await loadLibrary(); }
    }
    if (act === "back") $("#tab-library").classList.remove("detail");
    if (act === "delete" && confirmDelete()) { await api(`/api/topics/${state.topicId}`, { method: "DELETE" }); state.topicId = null; toast("Konu silindi"); loadLibrary(); }
  });
  $("#topicView").addEventListener("change", async (e) => {
    if (e.target.id === "moveCourse") { await api(`/api/topics/${state.topicId}`, { method: "PATCH", json: { course_id: +e.target.value } }); toast("Konu taşındı"); loadLibrary(); }
  });
  $("#btnUpload").onclick = openUpload;
  $("#upCancel").onclick = () => $("#uploadModal").classList.add("hidden");
  $("#uploadForm").onsubmit = doUpload;
  $("#upFile").onchange = () => {
    const fs = [...$("#upFile").files]; if (!fs.length) return;
    const n = fs.filter(isPhoto).length;
    $("#upName").textContent = fs.length === 1 ? fs[0].name : `${fs.length} dosya seçildi${n ? ` (${n} fotoğraf → tek konu)` : ""}`;
    if (!$("#upTitle").value) $("#upTitle").placeholder = "Konu başlığı (boş = otomatik" + (fs.length === 1 ? ": " + fs[0].name.replace(/\.[^.]+$/, "") : "") + ")";
  };
  const drop = $("#drop");
  ["dragover", "dragenter"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("border-indigo-400"); }));
  drop.addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files.length) { $("#upFile").files = e.dataTransfer.files; $("#upFile").onchange(); } });
  $("#btnNewCourse").onclick = () => {
    const tree = $("#courseTree");
    if ($("#newCourseRow")) return;
    tree.insertAdjacentHTML("afterbegin", `<form id="newCourseRow" class="flex gap-1 mt-2"><input class="field flex-1 text-xs select-text" placeholder="Ders adı (ör. Linear Algebra)" autofocus><button class="btn-xs">Ekle</button></form>`);
    $("#newCourseRow").onsubmit = async (e) => { e.preventDefault(); const v = $("#newCourseRow input").value.trim(); if (v) { await api("/api/courses", { method: "POST", json: { name: v, icon: "📘" } }); toast("Ders eklendi"); } loadLibrary(); };
    $("#newCourseRow input").focus();
  };
  // cards
  $("#flashcard").onclick = flipCard;
  $("#cardTopic").onchange = () => { state.cardIdx = 0; loadCards(); };
  $("#cardDue").onchange = () => { state.cardIdx = 0; loadCards(); };
  $("#cardShuffle").onclick = shuffleCards;
  $$("[data-grade]").forEach((b) => (b.onclick = () => gradeCard(+b.dataset.grade)));
  $("#cardAddToggle").onclick = () => $("#cardAdd").classList.toggle("hidden");
  $("#cardAdd").onsubmit = async (e) => {
    e.preventDefault(); const tid = +$("#cardTopic").value || state.topicId; if (!tid) return toast("Önce konu seç", "err");
    const f = new FormData(e.target);
    await api("/api/flashcards", { method: "POST", json: { topic_id: tid, front: f.get("front"), back_latex: f.get("back_latex"), back_text: f.get("back_text") } });
    e.target.reset(); toast("Kart eklendi"); loadCards();
  };
  // practice
  $("#probTopic").onchange = () => { state.probIdx = 0; loadProblems(); };
  $("#probLevels").onclick = (e) => { const b = e.target.closest("[data-lvl]"); if (b) { state.levelFilter = b.dataset.lvl; applyLevelFilter(false); } };
  $("#probList").onclick = (e) => { const p = e.target.closest("[data-prob]"); if (p) { state.probIdx = +p.dataset.prob; renderProbList(); renderProblem(); $("#tab-practice").classList.add("detail"); $("#probView").scrollTop = 0; } };
  $("#probView").addEventListener("click", (e) => { if (e.target.closest("[data-act=probback]")) $("#tab-practice").classList.remove("detail"); });
  $("#probView").addEventListener("click", async (e) => {
    if (e.target.id === "nextStep") nextStep();
    if (e.target.id === "allSteps") { state.stepShown = 999; updateSteps(); }
    if (e.target.id === "resetSteps") { state.stepShown = 0; updateSteps(); }
    const more = e.target.closest("#moreProb");
    if (more) {
      const p = state.problems[state.probIdx];
      const tid = +$("#probTopic").value || (!p.pool && p.topic_id);
      if (!tid) return toast("Önce soldan bir konu seç", "err");
      const q = await moreQuestion(tid, p.level, state.allProblems.map((x) => x.id), more);
      if (!q) return;
      state.allProblems.push(q);
      applyLevelFilter();
      state.probIdx = Math.max(0, state.problems.findIndex((x) => x.id === q.id));
      renderProbList(); renderProblem();
      return;
    }
    if (e.target.id === "delProb" && confirmDelete()) { await api(`/api/problems/${state.problems[state.probIdx].id}`, { method: "DELETE" }); loadProblems(); }
  });
  $("#casioExpr").oninput = casioLive;
  // bridge
  $("#brTopic").onchange = () => { $("#brSlide").value = ""; refreshBridge(); };
  $("#brSlide").onchange = loadPrompt; $("#brN").onchange = loadPrompt;
  $("#brCopy").onclick = async () => ((await copyText($("#brPrompt").value)) ? toast("📋 İstem kopyalandı") : toast("Kopyalanamadı", "err"));
  $("#imGo").onclick = () => { const v = $("#imJson").value.trim(); if (!v) return toast("JSON yapıştır", "err"); doImport(v); };
  $("#imFile").onchange = async (e) => { const f = e.target.files[0]; if (f) { $("#imJson").value = await f.text(); doImport($("#imJson").value); } };
  // export
  $("#exGo").onclick = doExport;
  $("#exTree").addEventListener("change", (e) => { const c = e.target.dataset.excourse; if (c) $$(`[data-c="${c}"]`).forEach((x) => (x.checked = e.target.checked)); });
  $("#exResult").addEventListener("click", (e) => {
    const o = e.target.dataset.open, r = e.target.dataset.reveal;
    if (o) api("/api/reveal", { method: "POST", json: { path: o } });
    if (r) api("/api/reveal", { method: "POST", json: { path: r, reveal: "1" } });
  });
  // search
  $("#search").oninput = onSearch;
  $("#searchResults").onclick = (e) => {
    const r = e.target.closest("[data-goto]"); if (!r) return;
    $("#searchResults").classList.add("hidden"); setTab("library"); state.kindFilter = "all"; openTopic(+r.dataset.goto);
  };
  document.addEventListener("click", (e) => { if (!e.target.closest("#searchResults") && e.target.id !== "search") $("#searchResults").classList.add("hidden"); });
  // keyboard
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("#search").focus(); return; }
    if (e.key === "Escape") { $("#uploadModal").classList.add("hidden"); $("#searchResults").classList.add("hidden"); }
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (state.tab === "cards") {
      if (e.key === " " || e.key === "Enter") { e.preventDefault(); flipCard(); }
      else if (e.key === "ArrowRight") moveCard(1);
      else if (e.key === "ArrowLeft") moveCard(-1);
      else if (["1", "2", "3"].includes(e.key)) gradeCard(+e.key - 1);
      else if (e.key.toLowerCase() === "s") shuffleCards();
    } else if (state.tab === "practice") {
      if (e.key.toLowerCase() === "n" || e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); nextStep(); }
      else if (e.key.toLowerCase() === "a") { state.stepShown = 999; updateSteps(); }
      else if (e.key === "ArrowDown" && state.probIdx < state.problems.length - 1) { state.probIdx++; renderProbList(); renderProblem(); }
      else if (e.key === "ArrowUp" && state.probIdx > 0) { state.probIdx--; renderProbList(); renderProblem(); }
    }
  });
}
function confirmDelete() { try { return window.confirm("Silinsin mi? Bu işlem geri alınamaz."); } catch (e) { return true; } }

window.addEventListener("DOMContentLoaded", async () => {
  bind();
  if (matchMedia("(max-width: 767px)").matches) $("#search").placeholder = "Ara: formül, kavram, soru…";
  if (window.SFAuth) await SFAuth.gate();
  try { state.platform = (await api("/api/health")).platform; } catch (e) {}
  await loadLibrary();
  setTab("library");
});
