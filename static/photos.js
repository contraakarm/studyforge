/* ThreeStudy – fotoğraf yükleme (tahta / defter) + tarayıcıda ücretsiz yazı tanıma (Tesseract.js) */
const PHOTO_RE = /\.(png|jpe?g|webp|heic|heif|bmp|gif|tiff?)$/i;
const isPhoto = (f) => PHOTO_RE.test(f.name) || (f.type || "").startsWith("image/");
const TESSERACT_URL = "https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js";

let _tessLoading = null;
function loadTesseract() {
  if (window.Tesseract) return Promise.resolve(window.Tesseract);
  if (!_tessLoading) {
    _tessLoading = new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = TESSERACT_URL; s.async = true;
      s.onload = () => res(window.Tesseract);
      s.onerror = () => { _tessLoading = null; rej(new Error("Yazı tanıma yüklenemedi (internet gerekli)")); };
      document.head.appendChild(s);
    });
  }
  return _tessLoading;
}

/** Run OCR on the stored (already upright, resized) photos and send the text back for extraction. */
async function ocrPages(topicId, pages, onStatus = () => {}) {
  const T = await loadTesseract();
  onStatus("🔎 Yazı tanıma hazırlanıyor… (ilk seferde ~10 MB indirilir)");
  const worker = await T.createWorker("eng", 1, {
    logger: (m) => { if (m.status === "recognizing text") onStatus(`🔎 Yazı tanınıyor: ${cur}/${pages.length} · %${Math.round(m.progress * 100)}`); },
  });
  let cur = 0;
  const texts = {}, conf = {};
  try {
    for (const p of pages) {
      cur++;
      onStatus(`🔎 Yazı tanınıyor: ${cur}/${pages.length}`);
      const { data } = await worker.recognize(p.url);
      texts[p.slide_id] = data.text || "";
      conf[p.slide_id] = data.confidence ?? 100;
    }
  } finally { await worker.terminate(); }
  onStatus("🧠 Formül ve tanımlar çıkarılıyor…");
  return api(`/api/topics/${topicId}/ocr`, { method: "POST", json: { texts, conf } });
}

let _aiPhotos = null;
async function aiPhotos() {
  if (_aiPhotos === null) {
    try { _aiPhotos = !!(await api("/api/health")).ai_photos; } catch (e) { _aiPhotos = false; }
    if (!_aiPhotos) { try { _aiPhotos = !!(await api("/api/auth/gemini-key")).has_key; } catch (e) {} }
  }
  return _aiPhotos;
}

/** Best reader available: the AI (formulas, handwriting, topic, questions) — Tesseract only as a fallback. */
async function readPhotos(topicId, pages, onStatus = () => {}) {
  if (await aiPhotos()) {
    onStatus("🤖 Yapay zekâ tahtayı okuyor: konu, formüller, zorluk ve yeni sorular… (20-60 sn)");
    // no silent fallback: the simple reader can't do handwriting and would only produce junk
    return await api(`/api/topics/${topicId}/analyze`, { method: "POST" });
  }
  return ocrPages(topicId, pages, onStatus);
}

/** Documents: let the AI find the topic, formulas, level and questions (keeps the file's own text). */
async function analyzeDoc(topicId, onStatus = () => {}) {
  if (!(await aiPhotos())) return null;
  onStatus("🤖 Yapay zekâ dokümanı inceliyor: konu, formüller, zorluk ve yeni sorular… (1-3 dk, sayfayı kapatma)");
  try { return await api(`/api/topics/${topicId}/analyze`, { method: "POST" }); }
  catch (e) { toast(`Doküman kaydedildi ama yapay zekâ analizi yapılamadı: ${esc(e.message)}`, "err"); return null; }
}

/** "📖 Physics 1 · Hafta 6 · Work and Kinetic Energy" when the notes matched a course lesson. */
function lessonLine(l) {
  if (!l) return "";
  return `<br>📖 Konu bulundu: <b>${esc(l.course || "")}${l.week ? ` · Hafta ${l.week}` : ""} · ${esc(l.title)}</b>`;
}

/** Questions the AI got wrong (written answer ≠ its own calculation) are dropped; say how many. */
function rejectedLine(c) { return c.rejected ? ` · <span class="text-amber-300">${c.rejected} soru cevabı tutmadığı için alınmadı</span>` : ""; }

function aiSummary(title, c = {}, lesson = null) {
  return `✅ <b>${esc(title)}</b>: ${c.equation || 0} formül · ${c.definition || 0} tanım · ${c.law || 0} yasa · ${c.flashcards || 0} kart · ${c.problems || 0} yeni soru${rejectedLine(c)}${lessonLine(lesson)}`;
}

/** Upload photos as one topic, then read them. Returns {topic_id, title, counts}. */
async function uploadPhotos(files, course, title, onStatus = () => {}) {
  const fd = new FormData();
  files.forEach((f) => fd.append("files", f));
  fd.append("course", course || "Uncategorized");
  fd.append("title", title || "");
  onStatus(`⬆︎ ${files.length} fotoğraf yükleniyor…`);
  const up = await api("/api/upload-images", { method: "POST", body: fd });
  let counts = up.counts, name = up.title, lesson = null;
  try {
    const r = await readPhotos(up.topic_id, up.pages, onStatus);
    counts = r.counts; name = r.title || name; lesson = r.lesson || null;
  } catch (e) {
    toast(`Fotoğraflar kaydedildi ama okunamadı: ${esc(e.message)}`, "err");
  }
  return { topic_id: up.topic_id, title: name, counts, lesson };
}

function photoSummary(r) {
  const c = r.counts || {};
  return `✅ <b>${esc(r.title)}</b>: ${c.pages || 0} fotoğraf · ${c.words || 0} kelime · ${c.equation || 0} formül · ${c.definition || 0} tanım · ${c.flashcards || 0} kart${c.problems ? ` · ${c.problems} yeni soru` : ""}${rejectedLine(c)}${lessonLine(r.lesson)}`;
}

/** Re-run OCR for an existing photo topic (button on the topic page). */
async function rerunOcr(t) {
  const pages = t.images.filter((i) => i.slide_id).map((i) => ({ slide_id: i.slide_id, url: i.url }));
  if (!pages.length) return;
  toast((await aiPhotos()) ? "🤖 Yapay zekâ fotoğrafları yeniden okuyor… (20-60 sn)" : "🔎 Yazı tanıma yeniden çalışıyor…");
  try {
    const r = await readPhotos(t.id, pages, () => {});
    toast(photoSummary({ title: r.title || t.title, counts: r.counts, lesson: r.lesson }));
    await openTopic(t.id);
  } catch (e) { toast(`❌ ${esc(e.message)}`, "err"); }
}

function photoGallery(t) {
  if (!t.images || !t.images.length) return "";
  const text = Object.fromEntries(t.slides.map((s) => [s.id, s.clean_text]));
  return `
    <div class="mt-6">
      <div class="flex items-center gap-2 mb-3">
        <h2 class="text-sm font-semibold text-slate-300">📷 Fotoğraflar (${t.images.length})</h2>
        <button class="${t.can_edit ? "" : "hidden"} btn-xs ml-auto" data-act="reocr">${_aiPhotos ? "🤖 Yapay zekâ ile yeniden oku" : "🔎 Yazıyı yeniden tanı"}</button>
      </div>
      <div class="keep-cols grid grid-cols-2 md:grid-cols-3 gap-3">
        ${t.images.map((im, i) => `
          <a href="${im.url}" target="_blank" class="block rounded-xl overflow-hidden border border-white/10 bg-black/30 hover:border-indigo-400 group" title="Tam boyut aç">
            <img src="${im.url}" loading="lazy" alt="Fotoğraf ${i + 1}" class="w-full aspect-[4/3] object-contain bg-black/40">
            <div class="px-3 py-2 text-xs text-slate-400 line-clamp-2">${esc((text[im.slide_id] || "").slice(0, 140)) || "Fotoğraf " + (i + 1)}</div>
          </a>`).join("")}
      </div>
    </div>`;
}
aiPhotos();
