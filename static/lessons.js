/* StudyForge · created by cont — Konu anlatımı + adım adım çözdürme + çalışma kaydı */
const LV = new Proxy({}, { get: (_, l) => LEVEL_TXT[lvl(l)] || "" });  // Beginner / Intermediate / Advanced
const L = { lesson: null, pi: 0, step: 0, track: [], t0: 0, busy: false };

function numOk(input, value) {
  if (value === undefined || value === null || input === "") return false;
  const u = parseFloat(String(input).replace(",", ".").replace(/\s/g, "").replace(/[x×]10\^/i, "e"));
  if (!isFinite(u)) return false;
  return value === 0 ? Math.abs(u) < 1e-6 : Math.abs(u - value) <= Math.abs(value) * 0.02;
}

function lessonGroups(list) {
  const groups = {};
  for (const l of list) (groups[l.course || "Diğer"] ||= []).push(l);
  const order = ["Physics 1", "Calculus 1", "General Chemistry 1"];
  const names = Object.keys(groups).sort((a, b) => ((order.indexOf(a) + 1) || 99) - ((order.indexOf(b) + 1) || 99) || a.localeCompare(b));
  return names.map((n) => {
    const ls = groups[n].sort((a, b) => (a.week || 99) - (b.week || 99) || a.title.localeCompare(b.title));
    return `<details class="mb-3" ${names.length === 1 ? "open" : ""}><summary class="cursor-pointer text-white font-semibold py-2">${esc(n)} <span class="text-xs text-slate-500">(${ls.length})</span></summary>
      <div class="grid sm:grid-cols-2 gap-3 mt-2">${ls.map((l) => `
      <button class="card p-4 text-left hover:border-indigo-400" data-lesson="${l.id}">
        <div class="font-semibold text-white">${l.week ? `<span class="text-xs text-indigo-300 mr-1">Week ${l.week}</span>` : ""}${esc(l.title)}</div>
        <div class="text-xs text-slate-500 mt-1">${l.learners || 0} kişi çalıştı · ${l.views || 0} görüntülenme</div></button>`).join("")}</div></details>`;
  }).join("");
}

async function openLessonsTab() {
  if (L.lesson) return renderLesson();
  const box = $("#lessonView");
  box.innerHTML = `<div class="text-slate-500">Yükleniyor…</div>`;
  let d, me;
  try { [d, me] = await Promise.all([api("/api/lessons"), api("/api/study-sessions/mine")]); }
  catch (e) { box.innerHTML = `<div class="text-rose-300">${esc(e.message)}</div>`; return; }
  const s = me.summary;
  box.innerHTML = `<div class="max-w-4xl mx-auto">
    <h1 class="text-2xl md:text-3xl font-bold text-white">📖 Konu Anlatımı</h1>
    <p class="text-slate-400 mt-1">Bir konu yaz: önce anlatım, sonra sorular adım adım sana çözdürülür. Bir kez hazırlanan anlatım herkesin olur, tekrar üretilmez.</p>
    <form id="lessonAsk" class="flex flex-col sm:flex-row gap-2 mt-5">
      <input id="lessonQ" class="field flex-1 select-text" placeholder="ör. iş güç enerji, eğik atış, limit…" autocomplete="off">
      <input id="lessonCourse" class="field sm:w-44 select-text" placeholder="Ders (isteğe bağlı)" list="courseNames">
      <button class="btn-primary" id="lessonGo">📖 Anlat</button>
    </form>
    <div id="lessonMsg" class="text-sm mt-2"></div>
    <h2 class="text-sm font-semibold text-slate-300 mt-8 mb-3">Hazır anlatımlar (${d.lessons.length})</h2>
    ${lessonGroups(d.lessons) || `<div class="text-slate-500 text-sm">Henüz anlatım yok. İlk konuyu sen yaz!</div>`}
    <h2 class="text-sm font-semibold text-slate-300 mt-8 mb-3">Çalıştıklarım</h2>
    <div class="card p-4 text-sm text-slate-300">${s.solved ? `${s.solved} soru · %${s.success} doğru · ${s.minutes} dk · ${s.topics} konu`
      : "Henüz çözdüğün soru yok."}</div>
    <div class="grid gap-1 mt-2 text-sm">${me.recent.slice(0, 12).map((r) => `
      <div class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/[.03]"><span>${r.correct ? "✅" : "❌"}</span>
        <span class="flex-1 truncate">${esc(r.problem || "Soru")} <span class="text-slate-500">· ${esc(r.topic || "")}</span></span>
        <span class="text-xs text-slate-500">${r.hints ? r.hints + " ipucu · " : ""}${Math.round((r.seconds || 0) / 60)} dk</span></div>`).join("")}</div>
  </div>`;
  $("#lessonAsk").onsubmit = (e) => { e.preventDefault(); askLesson($("#lessonQ").value, $("#lessonCourse").value); };
  box.querySelectorAll("[data-lesson]").forEach((b) => b.onclick = () => loadLesson(+b.dataset.lesson));
}

async function askLesson(topic, course = "") {
  topic = (topic || "").trim();
  if (!topic || L.busy) return;
  const msg = $("#lessonMsg");
  L.busy = true; $("#lessonGo") && ($("#lessonGo").disabled = true);
  if (msg) msg.innerHTML = `<span class="text-sky-200">🤖 Hazır anlatım aranıyor; yoksa yapay zekâ hazırlıyor (1-3 dk, sayfayı kapatma)…</span>`;
  try {
    const r = await api("/api/lessons", { method: "POST", json: { topic, course } });
    if (r.reused) toast("📚 Bu konu daha önce anlatılmış, hazır anlatım açıldı (kota harcanmadı)");
    await loadLesson(r.id);
  } catch (e) { if (msg) msg.innerHTML = `<span class="text-rose-300">${esc(e.message)}</span>`; else toast(esc(e.message), "err"); }
  L.busy = false; $("#lessonGo") && ($("#lessonGo").disabled = false);
}

async function loadLesson(id) {
  L.lesson = await api(`/api/lessons/${id}`);
  L.pi = 0; resetSolve();
  setTab("lesson");
}

function resetSolve() { L.step = 0; L.track = []; L.t0 = Date.now(); }

function renderLesson() {
  const l = L.lesson, st = l.stats || {};
  const hard = (st.hard || []).map((h) => {
    const i = l.problems.findIndex((p) => p.id === h.problem_id);
    return i < 0 ? "" : `<li>${i + 1}. sorunun ${h.step}. adımı (%${h.stuck_pct} takılıyor)</li>`;
  }).join("");
  $("#lessonView").innerHTML = `<div class="max-w-4xl mx-auto">
    <button class="btn-ghost mb-3" data-lact="back">← Konular</button>
    <h1 class="text-2xl md:text-3xl font-bold text-white">📖 ${esc(l.title)}</h1>
    <p class="text-slate-400 mt-2 select-text">${esc(l.intro || "")}</p>
    <div class="text-xs text-slate-500 mt-2">${st.learners || 0} kişi çalıştı · ${st.sessions || 0} çözüm · başarı %${st.success || 0}
      <button class="admin-only btn-xs ml-2" data-lact="del">🗑 Anlatımı sil (yeniden üretmek için)</button></div>
    ${hard ? `<div class="card p-3 mt-3 text-sm border border-amber-400/20 text-amber-100">⚠️ En çok takılınan yerler:<ul class="list-disc pl-5 mt-1">${hard}</ul></div>` : ""}
    <div class="flex flex-wrap gap-2 mt-5 text-sm">
      <a href="#ls-teach" class="chip">📘 Anlatım</a><a href="#ls-formulas" class="chip">🧾 Formüller</a>
      <a href="#ls-examples" class="chip">✍️ Örnekler</a><a href="#ls-solve" class="chip on">🧮 Adım adım çöz</a></div>
    <div id="ls-teach" class="mt-6 grid gap-3 select-text">${(l.sections || []).map((s) => `
      <div class="card p-5"><h2 class="font-semibold text-white mb-2">${esc(s.title || "")}</h2>
        <div class="text-slate-300 leading-relaxed whitespace-pre-line">${esc(s.text || "")}</div>${window.lessonFig ? lessonFig(l, s) : ""}</div>`).join("")}</div>
    <h2 id="ls-formulas" class="text-lg font-semibold text-white mt-8 mb-3">🧾 Formüller</h2>
    <div class="grid grid-cols-2 gap-3">${(l.formulas || []).map((f) => `
      <div class="card item kind-equation p-4"><div class="font-semibold text-white">${esc(f.title)}</div>
        ${f.latex ? `<div class="mt-1">${tex(f.latex)}</div>` : ""}<div class="text-sm text-slate-400 mt-1">${esc(f.body || "")}</div></div>`).join("")}</div>
    <h2 id="ls-examples" class="text-lg font-semibold text-white mt-8 mb-3">✍️ Çözümlü örnekler</h2>
    <div class="grid gap-3 select-text">${(l.examples || []).map((x) => `
      <details class="card p-5"><summary class="cursor-pointer font-semibold text-white">${esc(x.title || "Örnek")}</summary>
        <div class="mt-3 text-slate-200">${esc(x.question || "")}</div>
        <ol class="mt-3 grid gap-2">${(x.steps || []).map((s, i) => `<li class="pl-2"><span class="text-indigo-300">${i + 1}.</span> ${esc(s.text || "")}
          ${s.latex ? `<div class="pl-5">${tex(s.latex)}</div>` : ""}</li>`).join("")}</ol>
        <div class="mt-3 text-emerald-300">Cevap: ${esc(x.answer || "")}</div></details>`).join("")}</div>
    ${(l.mistakes || []).length ? `<h2 class="text-lg font-semibold text-white mt-8 mb-3">🚫 Sık yapılan hatalar</h2>
      <ul class="card p-5 list-disc pl-8 text-slate-300 grid gap-1 select-text">${l.mistakes.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
    <h2 id="ls-solve" class="text-lg font-semibold text-white mt-10 mb-3">🧮 Adım adım çöz</h2>
    <div class="flex flex-wrap gap-2 mb-3">${l.problems.map((p, i) => `<button class="chip ${i === L.pi ? "on" : ""}" data-lpi="${i}">${i + 1}. ${LV[p.level] || ""}</button>`).join("")}</div>
    <div id="solveBox"></div>
  </div>`;
  mathify($("#lessonView"));
  if (window.initLessonFigs) initLessonFigs($("#lessonView"));
  renderSolve();
}

function renderSolve() {
  const p = L.lesson.problems[L.pi], box = $("#solveBox");
  if (!p) { box.innerHTML = `<div class="text-slate-500">Bu anlatımda soru yok.</div>`; return; }
  const steps = p.steps || [], done = L.step >= steps.length;
  box.innerHTML = `<div class="card p-5">
    <div class="text-xs text-slate-400">${LV[p.level] || ""} · ${esc(p.title || "")}</div>
    <div class="mt-2 text-slate-100 leading-relaxed select-text">${esc(p.question)}</div>
    ${window.problemFig ? problemFig(L.lesson.pool_key, p.title) : ""}
    ${p.given && p.given.length ? `<div class="flex flex-wrap gap-2 mt-3">${p.given.map((g) => `<span class="chip">${esc(g)}</span>`).join("")}</div>` : ""}
    <div class="grid gap-3 mt-4">${steps.map((s, i) => {
      if (i > L.step) return "";
      const t = L.track[i] || {}, cur = i === L.step && !done;
      return `<div class="rounded-xl border ${cur ? "border-indigo-400/50 bg-indigo-500/5" : "border-white/10"} p-4">
        <div class="flex gap-2"><span class="text-indigo-300 font-bold">${i + 1}.</span><span class="text-slate-200">${esc(s.text || "")}</span></div>
        ${t.hint || !cur ? (s.latex ? `<div class="pl-6 mt-1">${tex(s.latex)}</div>` : "") : ""}
        ${t.hint && s.hint ? `<div class="pl-6 mt-1 text-sm text-amber-200">💡 ${esc(s.hint)}</div>` : ""}
        ${cur ? (s.value !== undefined && s.value !== null ? `
          <div class="flex flex-wrap items-center gap-2 mt-3 pl-6">
            <input id="stepIn" class="field w-40 select-text" inputmode="decimal" placeholder="Sonucun${s.unit ? " (" + esc(s.unit) + ")" : ""}">
            <button class="btn-primary" data-lact="check">Kontrol et</button>
            <button class="btn-ghost" data-lact="hint">💡 İpucu</button>
            <button class="btn-ghost" data-lact="reveal">Göster</button>
            <span id="stepMsg" class="text-sm"></span></div>` : `
          <div class="flex gap-2 mt-3 pl-6"><button class="btn-primary" data-lact="ok">Anladım, devam</button>
            <button class="btn-ghost" data-lact="hint">💡 İpucu</button></div>`)
          : (s.result ? `<div class="pl-6 mt-1 text-sm ${t.ok && !t.reveal ? "text-emerald-300" : "text-slate-300"}">= ${esc(s.result)} ${esc(s.unit || "")} ${t.ok && !t.reveal ? "✓" : ""}</div>` : "")}
      </div>`;
    }).join("")}</div>
    ${done ? `<div class="mt-4 p-4 rounded-xl bg-emerald-500/10 border border-emerald-400/30">
        <div class="text-emerald-200 font-semibold">Cevap: ${esc(p.answer || "")}</div>
        <div class="text-sm text-slate-300 mt-1">${L.track.filter((t) => t.ok && !t.reveal).length} / ${steps.length} adımı kendin buldun · ${L.track.filter((t) => t.hint).length} ipucu</div>
        <div class="flex flex-wrap gap-2 mt-3">
          ${L.pi + 1 < L.lesson.problems.length ? `<button class="btn-primary" data-lact="next">Sonraki soru →</button>` : `<div class="text-white self-center">🎉 Bu konunun bütün sorularını bitirdin!</div>`}
          <button class="btn-ghost" data-lact="more">➕ ${esc((LEVEL_TXT[lvl(p.level)] || "").replace(/^\S+\s/, ""))} bir soru daha</button>
        </div></div>` : ""}
  </div>`;
  mathify(box);
  const inp = $("#stepIn"); if (inp) { inp.focus({ preventScroll: true }); inp.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); solveAct("check"); } }; }
}

async function finishProblem() {
  const p = L.lesson.problems[L.pi], steps = p.steps || [];
  const correct = steps.length > 0 && L.track.length === steps.length && !L.track[steps.length - 1].reveal;
  try {
    await api("/api/study-sessions", { method: "POST", json: {
      problem_id: p.id, correct, seconds: Math.round((Date.now() - L.t0) / 1000),
      steps: L.track.map((t) => ({ ok: !!t.ok && !t.reveal, hint: !!t.hint, tries: t.tries || 0 })) } });
  } catch (e) { /* kayıt başarısızsa çözüm yine de devam etsin */ }
}

/** Add one more question at the level just solved, right after the last question of that level. */
async function moreLessonQuestion(p) {
  if (L.busy) return;
  L.busy = true;
  const q = await moreQuestion(L.lesson.topic_id, p.level, L.lesson.problems.map((x) => x.id), $("[data-lact=more]"));
  L.busy = false;
  if (!q) return;
  const list = L.lesson.problems, level = lvl(p.level);
  let at = list.length;
  for (let i = list.length - 1; i >= 0; i--) if (lvl(list[i].level) === level) { at = i + 1; break; }
  list.splice(at, 0, q);
  L.pi = at; resetSolve(); renderLesson(); $("#ls-solve").scrollIntoView({ behavior: "smooth" });
}

function solveAct(act) {
  const p = L.lesson.problems[L.pi], s = (p.steps || [])[L.step];
  const t = (L.track[L.step] = L.track[L.step] || { tries: 0 });
  if (act === "hint") { t.hint = true; return renderSolve(); }
  if (act === "next") { L.pi++; resetSolve(); renderLesson(); $("#ls-solve").scrollIntoView({ behavior: "smooth" }); return; }
  if (act === "more") { moreLessonQuestion(p); return; }
  if (!s) return;
  if (act === "check") {
    const v = ($("#stepIn") || {}).value || "";
    t.tries++;
    if (!numOk(v, s.value)) {
      $("#stepMsg").innerHTML = `<span class="text-rose-300">Olmadı${t.tries >= 2 && !t.hint ? ", ipucuna bak" : ""}. Tekrar dene.</span>`;
      return;
    }
    t.ok = true;
  } else if (act === "reveal") { t.reveal = true; t.ok = true; }
  else if (act === "ok") { t.ok = true; }
  L.step++;
  if (L.step >= (p.steps || []).length) finishProblem();
  renderSolve();
}

document.addEventListener("click", async (e) => {
  const a = e.target.closest("[data-lact]"), pi = e.target.closest("[data-lpi]");
  if (pi) { L.pi = +pi.dataset.lpi; resetSolve(); renderLesson(); $("#ls-solve").scrollIntoView(); return; }
  if (!a) return;
  const act = a.dataset.lact;
  if (act === "back") { L.lesson = null; openLessonsTab(); return; }
  if (act === "del") {
    if (!confirm("Bu anlatım silinsin mi? (Sonra aynı konu yazılınca yeniden üretilir)")) return;
    await api(`/api/lessons/${L.lesson.id}`, { method: "DELETE" }); L.lesson = null; openLessonsTab(); return;
  }
  solveAct(act);
});

/** From a topic page: open its lesson (or prepare one) by the topic's shared name. */
async function lessonForTopic(t) {
  setTab("lesson");
  const name = (t.pool_key || t.title || "").replace(/^📖\s*/, "");
  const d = await api("/api/lessons?q=" + encodeURIComponent(name));
  if (d.match && d.match.lesson) return loadLesson(d.match.lesson.id);
  L.lesson = null; await openLessonsTab();
  $("#lessonQ").value = name; $("#lessonCourse").value = t.course || "";
  $("#lessonMsg").innerHTML = `<span class="text-slate-400">Bu konunun anlatımı henüz yok. “Anlat”a basınca hazırlanır.</span>`;
}
