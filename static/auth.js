/* StudyForge – giriş ekranı, kullanıcı menüsü ve yönetici paneli */
(function () {
  const E = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const q = (s, r = document) => r.querySelector(s);

  async function call(path, method = "GET", json) {
    const o = { method, headers: {} };
    if (json !== undefined) { o.body = JSON.stringify(json); o.headers["Content-Type"] = "application/json"; }
    const r = await fetch(path, o);
    const ct = r.headers.get("content-type") || "";
    const data = ct.includes("json") ? await r.json() : await r.text();
    if (!r.ok) {
      let msg = data && data.detail;
      if (Array.isArray(msg)) msg = msg.map((d) => d.msg).join(", ");
      throw new Error(msg || r.statusText);
    }
    return data;
  }

  const input = "w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm outline-none focus:border-indigo-400 select-text";
  const btn = "px-4 py-2 rounded-lg bg-indigo-300 hover:bg-indigo-200 text-[#04130f] text-sm font-semibold disabled:opacity-50";
  const ghost = "px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-xs";

  let me = null;
  let resolveGate = null;

  /* ---------- giriş / ilk kurulum ekranı ---------- */
  function overlay(setup) {
    let o = q("#authOverlay");
    if (o) o.remove();
    o = document.createElement("div");
    o.id = "authOverlay";
    o.className = "fixed inset-0 z-[100] grid place-items-center bg-[#070909]";
    o.innerHTML = `
      <form id="authForm" class="w-[22rem] max-w-[calc(100vw-2rem)] rounded-2xl border border-white/10 bg-[#111615] p-7 shadow-2xl space-y-4">
        <div class="flex items-center gap-3">
          <span class="grid place-items-center w-11 h-11 sf-logo w-11 h-11 rounded-xl">SF</span>
          <div><div class="text-lg font-semibold text-white">StudyForge</div>
          <div class="text-xs text-slate-400">${setup ? "İlk kurulum: yönetici hesabını oluştur" : "Devam etmek için giriş yap"}</div></div>
        </div>
        ${setup ? `<input name="display_name" placeholder="Adın (isteğe bağlı)" class="${input}">` : ""}
        <input name="username" placeholder="Kullanıcı adı" autocomplete="username" required class="${input}">
        <input name="password" type="password" placeholder="Şifre" autocomplete="${setup ? "new-password" : "current-password"}" required class="${input}">
        ${setup ? `<input name="password2" type="password" placeholder="Şifre (tekrar)" autocomplete="new-password" required class="${input}">
        <p class="text-xs text-slate-400">Bu hesapla üyeleri ekleyip yönetebileceksin. Şifre en az 8 karakter olmalı.</p>` : ""}
        <div id="authErr" class="hidden text-sm text-rose-300"></div>
        <button class="${btn} w-full">${setup ? "Yönetici hesabını oluştur" : "Giriş yap"}</button>
        <div class="pt-2 text-center text-xs text-slate-500">Created by <span class="font-semibold text-slate-300">cont</span></div>
      </form>`;
    document.body.appendChild(o);
    const f = q("#authForm", o);
    setTimeout(() => f.querySelector("input[name=" + (setup ? "display_name" : "username") + "]").focus(), 30);
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const d = Object.fromEntries(new FormData(f));
      const err = q("#authErr", o);
      err.classList.add("hidden");
      try {
        if (setup && d.password !== d.password2) throw new Error("Şifreler aynı değil");
        const res = setup
          ? await call("/api/auth/setup", "POST", { username: d.username, password: d.password, display_name: d.display_name || "" })
          : await call("/api/auth/login", "POST", { username: d.username, password: d.password });
        o.remove();
        const wasGate = !!resolveGate;
        setUser(res.user || res);
        if (wasGate) { const r = resolveGate; resolveGate = null; r(); }
        else location.reload();
      } catch (e) {
        err.textContent = e.message;
        err.classList.remove("hidden");
      }
    });
  }

  function setUser(u) {
    me = u;
    const name = u.display_name || u.username;
    q("#userName").textContent = name;
    q("#userAvatar").textContent = name.slice(0, 1).toUpperCase();
    const g = q("#greet");
    if (g) {
      const h = new Date().getHours();
      const hi = h < 5 ? "İyi geceler" : h < 12 ? "Günaydın" : h < 18 ? "İyi günler" : "İyi akşamlar";
      g.textContent = `${hi}, ${name}. Bugün neye çalışıyoruz?`;
    }
    q("#userRole").textContent = (u.role === "admin" ? "Yönetici" : "Üye") + " · @" + u.username;
    q("#openAdmin").classList.toggle("hidden", u.role !== "admin");
    document.body.classList.toggle("is-member", u.role !== "admin");
  }

  async function gate() {
    bindMenu();
    let st;
    try { st = await call("/api/auth/status"); } catch (e) { st = { needs_setup: false, user: null }; }
    if (st.user) { setUser(st.user); return; }
    return new Promise((res) => { resolveGate = res; overlay(st.needs_setup); });
  }

  function show() {
    if (q("#authOverlay")) return;
    overlay(false);
  }

  /* ---------- kullanıcı menüsü ---------- */
  let bound = false;
  function bindMenu() {
    if (bound) return; bound = true;
    const menu = q("#userMenu");
    q("#userBtn").addEventListener("click", (e) => { e.stopPropagation(); menu.classList.toggle("hidden"); });
    document.addEventListener("click", (e) => { if (!menu.contains(e.target)) menu.classList.add("hidden"); });
    q("#doLogout").addEventListener("click", async () => {
      try { await call("/api/auth/logout", "POST"); } catch (e) {}
      location.reload();
    });
    q("#openPw").addEventListener("click", () => { menu.classList.add("hidden"); pwModal(); });
    q("#openKey").addEventListener("click", () => { menu.classList.add("hidden"); keyModal(); });
    q("#openAdmin").addEventListener("click", () => { menu.classList.add("hidden"); adminModal(); });
  }

  function modal(id, title, body, wide) {
    q("#" + id)?.remove();
    const m = document.createElement("div");
    m.id = id;
    m.className = "fixed inset-0 z-[90] grid place-items-center bg-black/60 backdrop-blur-sm";
    m.innerHTML = `<div class="${wide ? "w-[52rem]" : "w-[24rem]"} max-w-[95vw] max-h-[88vh] overflow-auto rounded-2xl border border-white/10 bg-[#111615] p-6 shadow-2xl">
      <div class="flex items-center mb-4"><h2 class="text-lg font-semibold text-white">${title}</h2>
      <button data-close class="ml-auto text-slate-400 hover:text-white text-xl leading-none">×</button></div>${body}</div>`;
    document.body.appendChild(m);
    m.addEventListener("click", (e) => { if (e.target === m || e.target.hasAttribute("data-close")) m.remove(); });
    return m;
  }
  function note(msg, err) {
    if (window.toast) toast(E(msg), err ? "err" : "ok"); else console.log(msg);
  }

  function pwModal() {
    const m = modal("pwModal", "Şifremi değiştir", `
      <form class="space-y-3">
        <input name="old" type="password" placeholder="Mevcut şifre" required class="${input}">
        <input name="new" type="password" placeholder="Yeni şifre (en az 8)" required class="${input}">
        <input name="new2" type="password" placeholder="Yeni şifre (tekrar)" required class="${input}">
        <div data-err class="hidden text-sm text-rose-300"></div>
        <button class="${btn} w-full">Kaydet</button>
      </form>`);
    const f = q("form", m);
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const d = Object.fromEntries(new FormData(f));
      const err = q("[data-err]", m);
      try {
        if (d.new !== d.new2) throw new Error("Yeni şifreler aynı değil");
        await call("/api/auth/password", "POST", { old: d.old, new: d.new });
        m.remove(); note("Şifren değişti");
      } catch (e) { err.textContent = e.message; err.classList.remove("hidden"); }
    });
  }

  async function keyModal() {
    let st = { has_key: false, hint: "" };
    try { st = await call("/api/auth/gemini-key"); } catch (e) {}
    const m = modal("keyModal", "🤖 Gemini anahtarım", `
      <p class="text-sm text-slate-300 mb-3">İstersen kendi <b>ücretsiz</b> Google Gemini anahtarını ekle. Fotoğraf ve PDF okumalarında
        önce senin anahtarın kullanılır, günlük yapay zekâ sınırın kalkar. Eklemesen de ortak anahtarla çalışmaya devam eder.</p>
      <ol class="text-sm text-slate-400 list-decimal pl-5 space-y-1 mb-4">
        <li><a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener" class="text-indigo-300 underline">aistudio.google.com/apikey</a> sayfasını aç, Google hesabınla gir.</li>
        <li><b>Create API key</b> (API anahtarı oluştur) butonuna bas.</li>
        <li>Çıkan anahtarı (AIza… ile başlar) kopyala, aşağıya yapıştır, Kaydet.</li>
      </ol>
      <div class="text-sm mb-3">${st.has_key ? `<span class="text-emerald-300">✓ Kayıtlı anahtar: ${E(st.hint)}</span>` : `<span class="text-slate-400">Kayıtlı anahtarın yok.</span>`}</div>
      <form class="space-y-3">
        <input name="key" type="password" autocomplete="off" placeholder="AIza…" class="${input}">
        <div data-err class="hidden text-sm text-rose-300"></div>
        <div class="flex gap-2"><button class="${btn} flex-1">Kaydet</button>
          ${st.has_key ? `<button type="button" data-del class="px-3 py-2 rounded-lg border border-white/10 text-rose-300 hover:bg-white/5">Sil</button>` : ""}</div>
      </form>
      <p class="text-[11px] text-slate-500 mt-3">Anahtarın sunucuda şifreli saklanır ve bir daha ekranda gösterilmez.</p>
      <div data-prefs class="mt-5 pt-4 border-t border-white/10"></div>`);
    renderPrefs(q("[data-prefs]", m), st.has_key);
    const f = q("form", m), err = q("[data-err]", m);
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const key = new FormData(f).get("key").trim();
      if (!key) return;
      try { await call("/api/auth/gemini-key", "POST", { key }); m.remove(); note("Anahtarın kaydedildi ✓"); if (!st.has_key) setTimeout(() => location.reload(), 800); }
      catch (e) { err.textContent = e.message; err.classList.remove("hidden"); }
    });
    q("[data-del]", m)?.addEventListener("click", async () => {
      try { await call("/api/auth/gemini-key", "DELETE"); m.remove(); note("Anahtarın silindi"); } catch (e) { note(e.message, true); }
    });
  }

  async function renderPrefs(box, hasKey) {
    let d;
    try { d = await call("/api/auth/ai-settings"); } catch (e) { return; }
    const s = d.settings, dis = hasKey ? "" : "disabled";
    box.innerHTML = `
      <h3 class="text-sm font-semibold text-white mb-1">⚙️ Okuma ayarların</h3>
      <p class="text-xs text-slate-400 mb-3">${hasKey ? `Kendi anahtarınla bugün ${d.used_today} okuma yaptın.`
        : `Ayarlar kendi anahtarını eklediğinde açılır. Ortak anahtarla bugün ${d.used_today}${d.shared_per_day ? " / " + d.shared_per_day : ""} okuma yaptın.`}</p>
      <form class="space-y-3 ${hasKey ? "" : "opacity-50"}">
        <div class="space-y-1.5">${Object.entries(d.modes).map(([k, label]) => `
          <label class="flex items-start gap-2 text-sm text-slate-300"><input type="radio" name="mode" value="${k}" ${s.mode === k ? "checked" : ""} ${dis} class="mt-1">
            <span>${E(label)}</span></label>`).join("")}</div>
        <label class="flex items-center justify-between gap-3 text-sm text-slate-300">Her okumada üretilecek yeni soru
          <select name="questions" ${dis} class="${input} !w-24">${[1, 2, 3, 4, 5, 6, 8].map((n) => `<option ${s.questions === n ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <label class="flex items-center justify-between gap-3 text-sm text-slate-300">Kendi günlük sınırım (0 = sınırsız)
          <input name="daily_cap" type="number" min="0" max="500" value="${s.daily_cap}" ${dis} class="${input} !w-24"></label>
        <p class="text-[11px] text-slate-500">Google'ın ücretsiz kotası modele göre değişir; dolarsa ne zaman açılacağını sana söyleriz.</p>
        <button ${dis} class="${btn} w-full">Ayarları kaydet</button>
      </form>`;
    const f = q("form", box);
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(f);
      try { await call("/api/auth/ai-settings", "POST", { mode: fd.get("mode"), questions: +fd.get("questions"), daily_cap: +fd.get("daily_cap") }); note("Ayarların kaydedildi ✓"); }
      catch (e) { note(e.message, true); }
    });
  }

  /* ---------- yönetici paneli ---------- */
  function fmt(ts) {
    if (!ts) return "—";
    const d = new Date(typeof ts === "number" ? ts * 1000 : ts);
    return isNaN(d) ? E(ts) : d.toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" });
  }

  async function renderStudy(box) {
    let rows;
    try { rows = await call("/api/admin/study"); } catch (e) { box.textContent = e.message; return; }
    box.innerHTML = `
      <h3 class="text-sm font-semibold text-white mb-2">📊 Kim ne çalışıyor</h3>
      <div class="overflow-x-auto"><table class="w-full text-sm">
        <thead class="text-xs text-slate-400 text-left"><tr><th class="py-1.5">Üye</th><th>Çözdüğü</th><th>Başarı</th><th>Süre</th><th>Son çalışma</th><th>En çok çalıştığı konular</th></tr></thead>
        <tbody>${rows.map((r) => `<tr class="border-t border-white/5">
          <td class="py-2">${E(r.display_name || r.username)}<div class="text-xs text-slate-500">@${E(r.username)}</div></td>
          <td>${r.solved}</td><td>${r.solved ? "%" + r.success : "—"}</td><td>${r.minutes} dk</td>
          <td class="text-xs text-slate-400">${fmt(r.last)}</td>
          <td class="text-xs text-slate-300">${r.top_topics.map((t) => `${E(t.topic)} <span class="text-slate-500">(${t.correct}/${t.solved})</span>`).join(", ") || "—"}</td></tr>`).join("")}</tbody>
      </table></div>`;
  }

  /* ---------- kullanım istatistikleri ---------- */
  const DAYS_TR = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
  const nf = (n) => Number(n || 0).toLocaleString("tr-TR");

  function hbars(items, label, value, sub) {
    const max = Math.max(1, ...items.map(value));
    if (!items.length) return `<p class="text-xs text-slate-500">Henüz veri yok.</p>`;
    return `<div class="space-y-1.5">${items.map((it) => `
      <div class="text-xs"><div class="flex justify-between gap-2 mb-0.5"><span class="text-slate-300 truncate">${label(it)}</span>
        <span class="text-slate-400 shrink-0">${nf(value(it))}${sub ? ` <span class="text-slate-500">· ${sub(it)}</span>` : ""}</span></div>
        <div class="h-1.5 rounded bg-white/5 overflow-hidden"><div class="h-full bg-indigo-300 rounded" style="width:${Math.max(2, Math.round(100 * value(it) / max))}%"></div></div></div>`).join("")}</div>`;
  }

  function vbars(vals, names, peakNote) {
    const max = Math.max(1, ...vals);
    const peak = vals.indexOf(Math.max(...vals));
    return `<div class="flex items-end gap-[2px] h-24">${vals.map((v, i) => `
      <div class="flex-1 h-full flex flex-col justify-end" title="${E(names[i])}: ${nf(v)}">
        <div class="rounded-t ${i === peak && v ? "bg-indigo-300" : "bg-indigo-300/40"}" style="height:${v ? Math.max(3, Math.round(100 * v / max)) : 0}%"></div></div>`).join("")}</div>
      <div class="flex justify-between text-[10px] text-slate-500 mt-1"><span>${E(names[0])}</span><span>${peakNote}</span><span>${E(names[names.length - 1])}</span></div>`;
  }

  async function renderUsage(box, days = 30, admins = false) {
    let d;
    try { d = await call(`/api/admin/usage?days=${days}&admins=${admins}`); } catch (e) { box.textContent = e.message; return; }
    const k = d.kpi;
    const card = (t, v, s) => `<div class="rounded-xl bg-white/5 border border-white/10 p-3"><div class="text-[11px] text-slate-400">${t}</div>
      <div class="text-2xl font-semibold text-white mt-0.5">${v}</div><div class="text-[11px] text-slate-500">${s}</div></div>`;
    const hourNames = Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00`);
    const peakH = d.hours.indexOf(Math.max(...d.hours));
    const peakD = d.weekdays.indexOf(Math.max(...d.weekdays));
    const any = k.actions > 0;
    const sec = (t, body) => `<div class="rounded-xl bg-white/[0.03] border border-white/10 p-3"><h4 class="text-xs font-semibold text-slate-200 mb-2">${t}</h4>${body}</div>`;
    box.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h3 class="text-sm font-semibold text-white">📈 Kullanım istatistikleri</h3>
        <div class="flex items-center gap-2 text-xs">
          <label class="flex items-center gap-1 text-slate-400"><input type="checkbox" data-admins ${admins ? "checked" : ""}> Yöneticiler dahil</label>
          ${[7, 30, 90].map((n) => `<button data-days="${n}" class="${ghost} ${n === days ? "!bg-indigo-300 !text-[#04130f] font-semibold" : ""}">${n} gün</button>`).join("")}
        </div></div>
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-3">
        ${card("Bugün aktif", nf(k.today), "üye")}
        ${card("Son 7 gün aktif", nf(k.week), `${k.members} üyeden`)}
        ${card("Son 30 gün aktif", nf(k.month), `${k.members ? Math.round(100 * k.month / k.members) : 0}% üye`)}
        ${card(`İşlem (${d.days} gün)`, nf(k.actions), "sayfa/özellik kullanımı")}
      </div>
      ${any ? "" : `<p class="text-xs text-slate-400 mb-3">Sayım bugün başladı. Üyeler kullandıkça burası dolacak.</p>`}
      <div class="grid md:grid-cols-2 gap-3">
        ${sec("Günlük aktif üye", vbars(d.daily.map((x) => x.users), d.daily.map((x) => x.day.slice(5).split("-").reverse().join(".")), ""))}
        ${sec("Hangi özellik ne kadar kullanılıyor", hbars(d.features, (f) => E(f.label), (f) => f.actions, (f) => `${f.users} kişi`))}
        ${sec("Ders bazında ilgi", hbars(d.courses.slice(0, 10), (c) => E(c.course), (c) => c.views))}
        ${sec("En çok açılan konular", hbars(d.topics.slice(0, 10), (t) => `${E(t.title)} <span class="text-slate-500">${E(t.course)}</span>`, (t) => t.views, (t) => `${t.users} kişi`)
          + (d.private_topics.views ? `<p class="text-[11px] text-slate-500 mt-2">Üyelerin kendi yüklemeleri: ${nf(d.private_topics.views)} açılma (${d.private_topics.topics} konu, adları gizli).</p>` : ""))}
        ${sec("En çok okunan konu anlatımları", hbars(d.lessons.slice(0, 10), (l) => `${E(l.title)} <span class="text-slate-500">${E(l.course)}</span>`, (l) => l.views, (l) => `${l.users} kişi`))}
        ${sec("En aktif üyeler", hbars(d.members_top, (m) => `${E(m.name)} <span class="text-slate-500">@${E(m.username)}</span>`, (m) => m.actions, (m) => `${m.active_days} gün`))}
        ${sec("Saatlere göre (Türkiye saati)", vbars(d.hours, hourNames, any ? `en yoğun ${hourNames[peakH]}` : ""))}
        ${sec("Günlere göre", vbars(d.weekdays, DAYS_TR, any ? `en yoğun ${DAYS_TR[peakD]}` : ""))}
      </div>
      <p class="text-[11px] text-slate-500 mt-2">Sayımlar kendi veritabanında tutulur, dışarıya hiçbir izleyici gönderilmez. ${admins ? "" : "Senin (yönetici) kullanımın hariç."}</p>`;
    box.querySelectorAll("[data-days]").forEach((b) => b.addEventListener("click", () => renderUsage(box, +b.dataset.days, admins)));
    q("[data-admins]", box).addEventListener("change", (e) => renderUsage(box, days, e.target.checked));
  }

  async function renderAiLimits(box) {
    let d;
    try { d = await call("/api/admin/ai-limits"); } catch (e) { box.textContent = e.message; return; }
    const pct = Math.min(100, Math.round(100 * d.members / Math.max(1, d.site_per_day)));
    box.innerHTML = `
      <h3 class="text-sm font-semibold text-white mb-1">🤖 Ortak Gemini anahtarı (senin anahtarın)</h3>
      <p class="text-xs text-slate-400 mb-3">Son 24 saat: üyeler <b class="text-white">${d.members} / ${d.site_per_day}</b> okuma · sen ${d.admins} okuma (sen hiç engellenmezsin).
        Kendi anahtarını ekleyen üyeler bu kotayı harcamaz.</p>
      <div class="h-2 rounded bg-white/5 mb-4 overflow-hidden"><div class="h-full ${pct > 85 ? "bg-rose-400" : pct > 60 ? "bg-amber-400" : "bg-emerald-400"}" style="width:${pct}%"></div></div>
      <form class="flex flex-wrap items-end gap-3 text-sm">
        <label class="text-slate-300">Üye başına günlük<input name="member_per_day" type="number" min="0" max="200" value="${d.member_per_day}" class="${input} !w-24 mt-1"></label>
        <label class="text-slate-300">Tüm üyeler toplam günlük<input name="site_per_day" type="number" min="0" max="2000" value="${d.site_per_day}" class="${input} !w-28 mt-1"></label>
        <button class="${btn}">Kaydet</button>
      </form>
      <p class="text-[11px] text-slate-500 mt-2">Google'ın ücretsiz kotası model başına günde birkaç yüz istek; bir okuma 1-3 istek harcar. 0 = üyeler ortak anahtarı hiç kullanamaz.</p>`;
    const f = q("form", box);
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(f);
      try { await call("/api/admin/ai-limits", "POST", { member_per_day: +fd.get("member_per_day"), site_per_day: +fd.get("site_per_day") }); note("Limitler kaydedildi"); renderAiLimits(box); }
      catch (e) { note(e.message, true); }
    });
  }

  /* ---------- girişler: hangi IP, hangi cihaz (hesap paylaşımını görmek için) ---------- */
  function loginCell(s) {
    if (!s) return `<span class="text-slate-500">—</span>`;
    const warn = s.shared ? "text-amber-300" : "text-slate-300";
    return `<button data-logins class="${warn} hover:underline text-left" title="Girişleri göster">
      ${s.shared ? "⚠️ " : ""}${s.devices} cihaz · ${s.ips} IP${s.open ? ` · ${s.open} açık` : ""}<br>
      <span class="text-slate-500">${E(s.last_device)} · ${E(s.last_ip || "?")}</span></button>`;
  }

  async function toggleLogins(b) {
    const tr = b.closest("tr"), next = tr.nextElementSibling;
    if (next && next.dataset.loginsOf) { next.remove(); return; }
    let rows;
    try { rows = await call(`/api/admin/users/${tr.dataset.id}/logins`); } catch (e) { note(e.message, true); return; }
    const row = document.createElement("tr");
    row.dataset.loginsOf = tr.dataset.id;
    row.innerHTML = `<td colspan="7" class="pb-3"><div class="rounded-lg bg-white/[0.03] border border-white/10 p-2 overflow-x-auto">
      ${rows.length ? `<table class="w-full text-xs"><thead class="text-slate-500 text-left"><tr><th class="py-1">Zaman</th><th>IP</th><th>Cihaz</th><th>Oturum</th></tr></thead>
        <tbody>${rows.map((r) => `<tr class="border-t border-white/5" title="${E(r.ua)}"><td class="py-1 text-slate-400">${fmt(r.at + "Z")}</td>
          <td class="font-mono text-slate-300">${E(r.ip || "?")}</td><td class="text-slate-300">${E(r.device)}</td>
          <td>${r.open ? `<span class="text-emerald-300">açık</span>` : `<span class="text-slate-500">kapalı</span>`}</td></tr>`).join("")}</tbody></table>`
        : `<p class="text-xs text-slate-500">Bu özellik eklendiğinden beri giriş yok.</p>`}
      <p class="text-[11px] text-slate-500 mt-1">Son 90 gün tutulur. Aynı anda 3+ cihazda açık ya da 30 günde 3+ farklı cihaz → ⚠️. Şifre sıfırlamak bütün açık oturumları kapatır.</p></div></td>`;
    tr.after(row);
  }

  async function adminModal() {
    const m = modal("adminModal", "🛡️ Yönetici Paneli", `
      <form id="addUser" class="grid grid-cols-[1fr_1fr_1fr_auto_auto] gap-2 items-center mb-5">
        <input name="username" placeholder="Kullanıcı adı" required class="${input}">
        <input name="display_name" placeholder="Ad Soyad" class="${input}">
        <input name="password" placeholder="Şifre (en az 8)" required class="${input}">
        <select name="role" class="${input} w-28"><option value="member">Üye</option><option value="admin">Yönetici</option></select>
        <button class="${btn}">+ Üye ekle</button>
      </form>
      <div id="userList" class="text-sm overflow-x-auto"></div>
      <p class="mt-4 text-xs text-slate-500">Dondurulan üye hemen çıkış yapar ve giriş yapamaz. Şifresi sıfırlanan üyenin açık oturumları kapanır.</p>
      <div id="usageView" class="mt-6 pt-4 border-t border-white/10"></div>
      <div id="studyView" class="mt-6 pt-4 border-t border-white/10"></div>
      <div id="aiLimits" class="mt-6 pt-4 border-t border-white/10"></div>`, true);
    renderAiLimits(q("#aiLimits", m));
    renderUsage(q("#usageView", m));
    renderStudy(q("#studyView", m));
    const f = q("#addUser", m);
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const d = Object.fromEntries(new FormData(f));
      try {
        await call("/api/admin/users", "POST", d);
        f.reset(); note("Üye eklendi: " + d.username); render();
      } catch (e) { note(e.message, true); }
    });

    async function render() {
      let users;
      try { users = await call("/api/admin/users"); } catch (e) { q("#userList", m).textContent = e.message; return; }
      const shared = users.filter((u) => u.logins && u.logins.shared);
      q("#userList", m).innerHTML = `
        ${shared.length ? `<div class="mb-3 rounded-lg border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-xs text-amber-200">
          ⚠️ Paylaşılıyor olabilir: ${shared.map((u) => "@" + E(u.username)).join(", ")}. Satırdaki cihaz bilgisine tıklayıp girişlere bak.</div>` : ""}
        <table class="w-full">
          <thead class="text-xs text-slate-400 text-left"><tr>
            <th class="py-2">Kullanıcı</th><th>Rol</th><th>Durum</th><th>Son giriş</th><th>Cihaz / IP (30 gün)</th><th>Kullanım</th><th class="text-right">İşlemler</th></tr></thead>
          <tbody>${users.map((u) => `
            <tr class="border-t border-white/5" data-id="${u.id}">
              <td class="py-2.5"><div class="text-white">${E(u.display_name || u.username)}</div><div class="text-xs text-slate-400">@${E(u.username)}${u.id === me.id ? " · sen" : ""}</div></td>
              <td>${u.role === "admin" ? `<span class="text-amber-300">Yönetici</span>` : "Üye"}</td>
              <td>${u.active ? `<span class="text-emerald-300">Aktif</span>` : `<span class="text-rose-300">Dondurulmuş</span>`}</td>
              <td class="text-xs text-slate-400">${fmt(u.last_login)}</td>
              <td class="text-xs whitespace-nowrap">${loginCell(u.logins)}</td>
              <td class="text-xs text-slate-400 whitespace-nowrap">${u.role === "admin" ? "sınırsız" : u.usage ? `${u.usage.used_mb} / ${u.usage.quota_mb} MB · ${u.usage.topics} konu<br>bugün ${u.usage.uploads_today} / ${u.usage.uploads_per_day} yükleme` : ""}</td>
              <td class="text-right space-x-1 whitespace-nowrap">${u.id === me.id ? `<span class="text-xs text-slate-500">—</span>` : `
                <button data-act="toggle" class="${ghost}">${u.active ? "Dondur" : "Aktifleştir"}</button>
                <button data-act="role" class="${ghost}">${u.role === "admin" ? "Üye yap" : "Yönetici yap"}</button>
                <button data-act="reset" class="${ghost}">Şifre sıfırla</button>
                <button data-act="del" class="${ghost} text-rose-300">Sil</button>`}</td>
            </tr>`).join("")}</tbody>
        </table>`;
      q("#userList", m).querySelectorAll("button[data-logins]").forEach((b) => b.addEventListener("click", () => toggleLogins(b)));
      q("#userList", m).querySelectorAll("button[data-act]").forEach((b) => b.addEventListener("click", async () => {
        const tr = b.closest("tr"), id = +tr.dataset.id, u = users.find((x) => x.id === id);
        try {
          if (b.dataset.act === "toggle") await call(`/api/admin/users/${id}`, "PATCH", { active: !u.active });
          if (b.dataset.act === "role") await call(`/api/admin/users/${id}`, "PATCH", { role: u.role === "admin" ? "member" : "admin" });
          if (b.dataset.act === "reset") {
            const cell = b.parentElement;
            cell.innerHTML = `<input type="text" placeholder="Yeni şifre" class="${input} !w-40 !py-1 inline-block">
              <button data-ok class="${ghost}">Kaydet</button><button data-no class="${ghost}">Vazgeç</button>`;
            const inp = cell.querySelector("input"); inp.focus();
            const save = async () => {
              try { await call(`/api/admin/users/${id}`, "PATCH", { password: inp.value }); note("Şifre sıfırlandı: @" + u.username); render(); }
              catch (e) { note(e.message, true); }
            };
            cell.querySelector("[data-ok]").onclick = save;
            inp.onkeydown = (e) => { if (e.key === "Enter") save(); if (e.key === "Escape") render(); };
            cell.querySelector("[data-no]").onclick = render;
            return;
          }
          if (b.dataset.act === "del") {
            if (!b.dataset.sure) { b.dataset.sure = "1"; b.textContent = "Emin misin? Tekrar tıkla"; setTimeout(() => { if (b.isConnected) { delete b.dataset.sure; b.textContent = "Sil"; } }, 4000); return; }
            await call(`/api/admin/users/${id}`, "DELETE");
            note("Üye silindi: @" + u.username);
          }
          render();
        } catch (e) { note(e.message, true); }
      }));
    }
    render();
  }

  window.SFAuth = { gate, show, keyModal, user: () => me };
})();
