/* ThreeStudy · created by cont — Final hazırlık: finalde çıkan konular, konu konu hazır olma, deneme sınavı */
const FIN = { data: null, course: null };

const readyColor = (p) => (p >= 70 ? "bg-emerald-400" : p >= 35 ? "bg-amber-400" : "bg-rose-400");
const bar = (p) => `<div class="h-1.5 rounded bg-white/5 overflow-hidden"><div class="h-full ${readyColor(p)} rounded" style="width:${Math.max(p ? 3 : 0, p)}%"></div></div>`;

async function openFinalTab() {
  const box = $("#finalView");
  box.innerHTML = `<div class="text-slate-500">Yükleniyor…</div>`;
  try { FIN.data = await api("/api/finals"); } catch (e) { box.innerHTML = `<div class="text-rose-300">${esc(e.message)}</div>`; return; }
  if (!FIN.data.length) { box.innerHTML = `<div class="text-slate-500">Henüz ders yok.</div>`; return; }
  if (!FIN.data.some((c) => c.course === FIN.course)) FIN.course = FIN.data[0].course;
  renderFinal();
}

function renderFinal() {
  const c = FIN.data.find((x) => x.course === FIN.course);
  const final = c.topics.filter((t) => t.in_final), other = c.topics.filter((t) => !t.in_final);
  const weak = final.find((t) => t.key === c.weakest);
  const row = (t) => `
    <div class="card p-4 grid sm:grid-cols-[1fr_9rem_auto] gap-3 items-center">
      <div class="min-w-0">
        <div class="text-white font-semibold">${t.week ? `<span class="text-xs text-indigo-300 mr-1">Week ${t.week}</span>` : ""}${esc(t.title)}</div>
        <div class="text-xs text-slate-500 mt-0.5">${t.solved}/${t.questions} soru doğru çözüldü${t.tries ? ` · ${t.tries} deneme, %${Math.round(100 * t.right / t.tries)} doğru` : ""}</div>
      </div>
      <div><div class="text-xs text-slate-400 mb-1">Hazırlık %${t.ready}</div>${bar(t.ready)}</div>
      <div class="flex gap-2"><button class="btn-ghost" data-fles="${t.lesson_id}">📖 Çalış</button>
        <button class="btn-ghost" data-fex="${t.topic_id}" title="Sadece bu konudan 5 soruluk kısa sınav">📝 5 soru</button></div>
    </div>`;
  $("#finalView").innerHTML = `<div class="max-w-4xl mx-auto">
    <h1 class="text-2xl md:text-3xl font-bold text-white">🎯 Final Hazırlık</h1>
    <p class="text-slate-400 mt-1">Finalde çıkan konular, her konuda ne kadar hazır olduğun ve gerçek sınav gibi süreli deneme.</p>
    <div class="flex flex-wrap gap-2 mt-5">${FIN.data.map((x) => `
      <button data-fcourse="${esc(x.course)}" class="${x.course === c.course ? "btn-primary" : "btn-ghost"}">${esc(x.course)}</button>`).join("")}</div>
    <div class="card p-5 mt-4">
      <div class="flex flex-wrap items-end justify-between gap-4">
        <div><div class="text-sm text-slate-400">Final konularında hazırlığın</div>
          <div class="text-4xl font-bold text-white mt-1">%${c.ready}</div></div>
        <div class="flex flex-wrap gap-2">
          <button class="btn-primary" data-fmock="10">🎯 Final denemesi (10 soru · 50 dk)</button>
          <button class="btn-ghost" data-fmock="5">⚡ Kısa deneme (5 soru · 25 dk)</button></div>
      </div>
      <div class="mt-3">${bar(c.ready)}</div>
      <p class="text-xs text-slate-500 mt-3">${c.known ? esc(c.note) : "Bu dersin final konuları henüz belli değil; hepsi gösteriliyor. Hocanın açıkladığı konuları yöneticiye bildir."}</p>
      ${weak && weak.ready < 70 ? `<p class="text-sm text-amber-200 mt-2">💡 Önce şuna çalış: <b>${esc(weak.title)}</b> (%${weak.ready}).</p>` : ""}
    </div>
    <h2 class="text-sm font-semibold text-slate-300 mt-6 mb-2">${c.known ? `Finalde çıkan konular (${final.length})` : `Bütün konular (${final.length})`}</h2>
    <div class="grid gap-2">${final.map(row).join("")}</div>
    ${other.length ? `<details class="mt-6"><summary class="cursor-pointer text-sm text-slate-400">Finalde çıkmayan konular (${other.length}) · bütünlemede çıkabilir</summary>
      <div class="grid gap-2 mt-2 opacity-70">${other.map(row).join("")}</div></details>` : ""}
  </div>`;
  const v = $("#finalView");
  v.querySelectorAll("[data-fcourse]").forEach((b) => (b.onclick = () => { FIN.course = b.dataset.fcourse; renderFinal(); }));
  v.querySelectorAll("[data-fles]").forEach((b) => (b.onclick = () => loadLesson(+b.dataset.fles)));
  v.querySelectorAll("[data-fex]").forEach((b) => (b.onclick = () => finalExam([+b.dataset.fex], 5, 25, c.course + " – " + c.topics.find((t) => t.topic_id === +b.dataset.fex).title)));
  v.querySelectorAll("[data-fmock]").forEach((b) => (b.onclick = () => {
    const n = +b.dataset.fmock;
    finalExam(final.map((t) => t.topic_id), n, n * 5, `${c.course} – Final denemesi`);
  }));
}

async function finalExam(topic_ids, count, minutes, title) {
  setTab("exam");
  await runExam({ topic_ids, courses: [], levels: [], count, minutes, fresh: 0, title, spread: true });
}
