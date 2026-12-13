"""Lessons written by hand and shipped with the app (no AI quota): added once at startup if missing."""
from __future__ import annotations

LINEAR_MOMENTUM = {
    "topic": "linear momentum and collisions",
    "course": "Physics 1",
    "week": 9,
    "title": "Linear Momentum and Collisions (Doğrusal Momentum ve Çarpışmalar)",
    "intro": "Momentum, bir cismin kütlesiyle hızının çarpımıdır ve bir vektördür. Dış kuvvet yoksa bir sistemin toplam "
             "momentumu korunur; çarpışma ve patlama sorularının hepsi bu tek fikre dayanır.",
    "sections": [
        {"title": "Linear momentum (doğrusal momentum)",
         "text": "Momentum $\\vec p = m\\vec v$ ile tanımlanır, birimi kg·m/s'dir. Hız gibi yönü vardır: sağa giden cisim "
                 "için +, sola giden için − işaret kullan. İki boyutta x ve y bileşenlerini ayrı ayrı yaz."},
        {"title": "Newton'un 2. yasası momentumla",
         "text": "Net kuvvet momentumun zamana göre değişimidir: $\\vec F_{net} = \\dfrac{d\\vec p}{dt}$. Kütle sabitse bu "
                 "$\\vec F = m\\vec a$ ile aynıdır."},
        {"title": "Impulse (itme) ve impulse–momentum teoremi",
         "text": "Bir kuvvetin zamana göre etkisi itmedir: $\\vec J = \\int \\vec F\\,dt = \\vec F_{ort}\\,\\Delta t$. "
                 "İtme, momentumdaki değişime eşittir: $\\vec J = \\Delta \\vec p$. Kuvvet–zaman grafiğinin altındaki alan itmeyi verir. "
                 "Hava yastığı çarpışma süresini uzatarak aynı $\\Delta p$ için ortalama kuvveti küçültür."},
        {"title": "Momentumun korunumu",
         "text": "Sisteme net dış kuvvet etki etmiyorsa (ya da çarpışma çok kısa sürdüğü için ihmal edilebiliyorsa) "
                 "toplam momentum sabittir: $m_1\\vec v_{1i} + m_2\\vec v_{2i} = m_1\\vec v_{1f} + m_2\\vec v_{2f}$. "
                 "İç kuvvetler (cisimlerin birbirine uyguladığı kuvvetler) momentumu değiştirmez."},
        {"title": "Çarpışma türleri",
         "text": "Esnek (elastic): momentum ve kinetik enerji korunur. Esnek olmayan (inelastic): momentum korunur, "
                 "kinetik enerjinin bir kısmı ısı/ses/şekil değişimine gider. Tamamen esnek olmayan (perfectly inelastic): "
                 "cisimler yapışıp birlikte hareket eder, kaybolan kinetik enerji en fazladır: $v_f = \\dfrac{m_1 v_{1i} + m_2 v_{2i}}{m_1+m_2}$."},
        {"title": "Tek boyutta esnek çarpışma (2. cisim duruyorsa)",
         "text": "$v_{1f} = \\dfrac{m_1-m_2}{m_1+m_2}v_{1i}$, $v_{2f} = \\dfrac{2m_1}{m_1+m_2}v_{1i}$. Kütleler eşitse cisimler "
                 "hızlarını değiş tokuş eder. Genel bir kontrol: esnek çarpışmada yaklaşma hızı = uzaklaşma hızı, "
                 "$v_{1i}-v_{2i} = -(v_{1f}-v_{2f})$."},
        {"title": "İki boyutta çarpışmalar ve kütle merkezi",
         "text": "Momentum her eksende ayrı korunur: $\\sum p_x$ ve $\\sum p_y$ sabit. Sonuç hızı $v=\\sqrt{v_x^2+v_y^2}$, "
                 "yönü $\\theta = \\tan^{-1}(v_y/v_x)$. Kütle merkezinin hızı $v_{cm} = \\dfrac{\\sum m_i v_i}{\\sum m_i}$; dış kuvvet "
                 "yoksa çarpışmadan önce ve sonra aynıdır."},
    ],
    "formulas": [
        {"name": "Momentum", "latex": "\\vec p = m\\vec v", "meaning": "p: momentum (kg·m/s), m: kütle (kg), v: hız (m/s)"},
        {"name": "Newton'un 2. yasası (momentum)", "latex": "\\vec F_{net} = \\frac{d\\vec p}{dt}", "meaning": "Net kuvvet = momentumun değişim hızı"},
        {"name": "İtme (impulse)", "latex": "\\vec J = \\int \\vec F\\,dt = \\vec F_{ort}\\,\\Delta t", "meaning": "J: itme (N·s = kg·m/s)"},
        {"name": "İtme–momentum teoremi", "latex": "\\vec J = \\Delta\\vec p = m\\vec v_f - m\\vec v_i", "meaning": "İtme momentum değişimine eşittir"},
        {"name": "Momentumun korunumu", "latex": "m_1 v_{1i} + m_2 v_{2i} = m_1 v_{1f} + m_2 v_{2f}", "meaning": "Net dış kuvvet yoksa"},
        {"name": "Tamamen esnek olmayan çarpışma", "latex": "v_f = \\frac{m_1 v_{1i} + m_2 v_{2i}}{m_1 + m_2}", "meaning": "Cisimler yapışıp birlikte hareket eder"},
        {"name": "Esnek çarpışma (m₂ duruyor)", "latex": "v_{1f} = \\frac{m_1 - m_2}{m_1 + m_2} v_{1i},\\quad v_{2f} = \\frac{2 m_1}{m_1 + m_2} v_{1i}",
         "meaning": "Tek boyut, momentum ve kinetik enerji korunur"},
        {"name": "Kinetik enerji", "latex": "K = \\tfrac12 m v^2 = \\frac{p^2}{2m}", "meaning": "Esnek olmayan çarpışmada K kaybını bulmak için"},
        {"name": "Kütle merkezi hızı", "latex": "v_{cm} = \\frac{\\sum m_i v_i}{\\sum m_i}", "meaning": "Dış kuvvet yoksa sabit kalır"},
    ],
    "examples": [
        {"title": "Duvara çarpıp geri dönen top (itme)",
         "question": "0.2 kg'lık top duvara 10 m/s ile çarpıp 8 m/s ile geri dönüyor. Temas 0.01 s sürüyor. Duvarın topa uyguladığı ortalama kuvvet?",
         "steps": [{"text": "Yön seç: duvara doğru −, geri dönüş +. $v_i = -10$ m/s, $v_f = +8$ m/s", "latex": ""},
                   {"text": "Momentum değişimi", "latex": "\\Delta p = m(v_f - v_i) = 0.2\\,(8-(-10)) = 3.6\\ \\text{kg}\\cdot\\text{m/s}"},
                   {"text": "Ortalama kuvvet", "latex": "F_{ort} = \\frac{\\Delta p}{\\Delta t} = \\frac{3.6}{0.01} = 360\\ \\text{N}"}],
         "answer": "360 N (duvardan dışarı doğru)"},
        {"title": "Patlama: geri tepme",
         "question": "Başta duran 4 kg'lık tüfek, 0.02 kg'lık mermiyi 500 m/s ile ateşliyor. Tüfeğin geri tepme hızı?",
         "steps": [{"text": "Başlangıç momentumu sıfır, dış kuvvet yok", "latex": "0 = m_m v_m + m_t v_t"},
                   {"text": "Tüfeğin hızı", "latex": "v_t = -\\frac{m_m v_m}{m_t} = -\\frac{0.02\\cdot 500}{4} = -2.5\\ \\text{m/s}"}],
         "answer": "2.5 m/s, merminin tersi yönde"},
    ],
    "mistakes": [
        "Hızın yönünü (işaretini) unutmak: geri dönen cisimde Δp = m(v_f − v_i) iki büyüklüğün toplamı olur, farkı değil.",
        "Esnek olmayan çarpışmada kinetik enerjiyi korunuyor sanmak: sadece momentum korunur.",
        "Tamamen esnek olmayan çarpışmada son kütleyi m₁+m₂ yerine tek kütle almak.",
        "İki boyutlu soruda hızları skaler toplamak: x ve y momentumları ayrı ayrı korunur.",
        "Balistik sarkaçta momentumun korunumunu sarkaç yükselirken de kullanmak: çarpışmada momentum, yükselişte enerji korunur.",
        "İtmenin birimini karıştırmak: N·s = kg·m/s.",
    ],
    "problems": [
        {"level": "kolay", "title": "Arabanın momentumu",
         "question": "1500 kg kütleli bir araba 20 m/s hızla gidiyor. Momentumunun büyüklüğü nedir?",
         "given": ["m = 1500 kg", "v = 20 m/s"], "answer": "30000 kg·m/s",
         "steps": [{"text": "Momentum formülünü uygula: p = m·v", "latex": "p = m v", "casio_expr": "1500*20",
                    "unit": "kg·m/s", "hint": "Kütleyi hızla çarp."}]},
        {"level": "kolay", "title": "İtme ve hız değişimi",
         "question": "0.5 kg'lık topa 0.05 s boyunca 200 N'luk ortalama kuvvet uygulanıyor. Topun hızındaki değişim nedir?",
         "given": ["m = 0.5 kg", "F = 200 N", "Δt = 0.05 s"], "answer": "20 m/s",
         "steps": [{"text": "Önce itmeyi bul: J = F·Δt", "latex": "J = F\\,\\Delta t", "casio_expr": "200*0.05",
                    "unit": "N·s", "hint": "Kuvvet çarpı süre."},
                   {"text": "İtme momentum değişimine eşit: Δv = J / m", "latex": "\\Delta v = \\frac{J}{m}", "casio_expr": "10/0.5",
                    "unit": "m/s", "hint": "J = mΔv olduğundan bulduğun itmeyi kütleye böl."}]},
        {"level": "orta", "title": "Yapışan arabalar: kaybolan enerji",
         "question": "2 kg'lık bir araba 6 m/s ile duran 4 kg'lık arabaya çarpıp yapışıyor. Çarpışmada kaybolan kinetik enerji kaç J'dür?",
         "given": ["m₁ = 2 kg, v₁ = 6 m/s", "m₂ = 4 kg, v₂ = 0"], "answer": "24 J",
         "steps": [{"text": "Çarpışmadan önceki toplam momentum", "latex": "p = m_1 v_1 + m_2 v_2", "casio_expr": "2*6+4*0",
                    "unit": "kg·m/s", "hint": "Duran arabanın momentumu sıfır."},
                   {"text": "Yapıştıktan sonraki ortak hız", "latex": "v_f = \\frac{p}{m_1+m_2}", "casio_expr": "12/(2+4)",
                    "unit": "m/s", "hint": "Toplam momentumu toplam kütleye böl."},
                   {"text": "Önceki kinetik enerji", "latex": "K_i = \\tfrac12 m_1 v_1^2", "casio_expr": "0.5*2*6^2",
                    "unit": "J", "hint": "Sadece hareket eden arabanın enerjisi var."},
                   {"text": "Sonraki kinetik enerji", "latex": "K_f = \\tfrac12 (m_1+m_2) v_f^2", "casio_expr": "0.5*(2+4)*2^2",
                    "unit": "J", "hint": "Artık 6 kg birlikte 2 m/s ile gidiyor."},
                   {"text": "Kaybolan enerji", "latex": "\\Delta K = K_i - K_f", "casio_expr": "36-12",
                    "unit": "J", "hint": "Önceki eksi sonraki."}]},
        {"level": "orta", "title": "Esnek çarpışma",
         "question": "1 kg'lık top 4 m/s ile duran 3 kg'lık topa esnek olarak (tek boyutta) çarpıyor. 3 kg'lık topun çarpışmadan sonraki hızı nedir?",
         "given": ["m₁ = 1 kg, v₁ᵢ = 4 m/s", "m₂ = 3 kg, v₂ᵢ = 0", "esnek çarpışma"], "answer": "2 m/s (ilk topun hareket yönünde)",
         "steps": [{"text": "1 kg'lık topun son hızı (işaretine dikkat)", "latex": "v_{1f} = \\frac{m_1 - m_2}{m_1 + m_2} v_{1i}",
                    "casio_expr": "((1-3)/(1+3))*4", "unit": "m/s", "hint": "Hafif top ağır topa çarpınca geri döner: negatif çıkmalı."},
                   {"text": "3 kg'lık topun son hızı", "latex": "v_{2f} = \\frac{2 m_1}{m_1 + m_2} v_{1i}",
                    "casio_expr": "(2*1/(1+3))*4", "unit": "m/s",
                    "hint": "Kontrol: 1·4 = 1·(−2) + 3·v₂f olmalı."}]},
        {"level": "zor", "title": "Balistik sarkaç",
         "question": "0.01 kg'lık mermi, ipe asılı 2 kg'lık tahta bloğa saplanıyor; blok ve mermi birlikte 0.2 m yükseliyor. "
                     "Merminin ilk hızı nedir? (g = 9.8 m/s²)",
         "given": ["m = 0.01 kg", "M = 2 kg", "h = 0.2 m", "g = 9.8 m/s²"], "answer": "≈ 398 m/s",
         "steps": [{"text": "Yükselişte enerji korunur: çarpışmadan hemen sonraki ortak hız V = √(2gh)",
                    "latex": "\\tfrac12 (m+M)V^2 = (m+M) g h \\Rightarrow V = \\sqrt{2 g h}", "casio_expr": "sqrt(2*9.8*0.2)",
                    "unit": "m/s", "hint": "Kütle sadeleşir; sadece g ve h gerekir."},
                   {"text": "Çarpışmada momentum korunur: m·v = (m+M)·V", "latex": "v = \\frac{m+M}{m} V",
                    "casio_expr": "(0.01+2)/0.01*1.9799", "unit": "m/s",
                    "hint": "Bir önceki adımda bulduğun V'yi (m+M)/m ile çarp."}]},
        {"level": "zor", "title": "İki boyutta yapışan cisimler",
         "question": "Doğuya 5 m/s ile giden 2 kg'lık cisim, kuzeye 4 m/s ile giden 3 kg'lık cisimle çarpışıp yapışıyor. "
                     "Ortak hızın yönü (doğudan kuzeye açı) ve büyüklüğü nedir?",
         "given": ["m₁ = 2 kg, v₁ = 5 m/s (doğu)", "m₂ = 3 kg, v₂ = 4 m/s (kuzey)"], "answer": "≈ 3.12 m/s, doğudan kuzeye ≈ 50.2°",
         "angle_mode": "Deg",
         "steps": [{"text": "x (doğu) yönündeki toplam momentum", "latex": "p_x = m_1 v_1", "casio_expr": "2*5",
                    "unit": "kg·m/s", "hint": "Kuzeye giden cismin x momentumu yok."},
                   {"text": "y (kuzey) yönündeki toplam momentum", "latex": "p_y = m_2 v_2", "casio_expr": "3*4",
                    "unit": "kg·m/s", "hint": "Doğuya giden cismin y momentumu yok."},
                   {"text": "Yön: θ = tan⁻¹(p_y / p_x)", "latex": "\\theta = \\tan^{-1}\\frac{p_y}{p_x}", "casio_expr": "atan(12/10)",
                    "unit": "°", "hint": "Hesap makinesi Deg modunda olmalı."},
                   {"text": "Ortak hızın büyüklüğü: v = √(p_x² + p_y²) / (m₁+m₂)", "latex": "v = \\frac{\\sqrt{p_x^2+p_y^2}}{m_1+m_2}",
                    "casio_expr": "sqrt(10^2+12^2)/5", "unit": "m/s", "hint": "Önce toplam momentumun büyüklüğünü bul, sonra 5 kg'a böl."}]},
    ],
}

def _all() -> list[dict]:
    out = [LINEAR_MOMENTUM]
    for mod in ("builtin_physics", "builtin_calculus", "builtin_chemistry"):
        try:
            out += __import__(f"core.{mod}", fromlist=["LESSONS"]).LESSONS
        except ModuleNotFoundError:
            pass
    return out


BUILTIN = _all()
COURSE_ICONS = {"Physics 1": "🧲", "Calculus 1": "📐", "General Chemistry 1": "⚗️"}


def _merge_old_math(db) -> None:
    """The old sample course "Mathematics" (Calculus Essentials) now lives in "Calculus 1"."""
    old = db.one("SELECT id FROM courses WHERE name=?", ("Mathematics",))
    if not old:
        return
    new = db.one("SELECT id FROM courses WHERE name=?", ("Calculus 1",))
    with db.tx() as c:
        if new:
            c.execute("UPDATE topics SET course_id=? WHERE course_id=?", (new["id"], old["id"]))
            c.execute("DELETE FROM courses WHERE id=?", (old["id"],))
        else:
            c.execute("UPDATE courses SET name=? WHERE id=?", ("Calculus 1", old["id"]))


def seed(db) -> list[int]:
    """Add missing built-in lessons and refresh existing ones (adds, never removes questions; deleting one re-adds it)."""
    from . import lessons
    from .service import pool_key
    _merge_old_math(db)
    added = []
    for les in BUILTIN:
        if les.get("course") in COURSE_ICONS:
            db.get_or_create_course(les["course"], COURSE_ICONS[les["course"]])
        key = pool_key(les["topic"])
        row = db.one("SELECT id FROM lessons WHERE pool_key=?", (key,))
        if not row:
            added.append(lessons.save(db, key, les, None, les.get("course")))
        else:
            lessons.sync(db, row["id"], les)  # text updates and new questions reach the live site too
    lessons.backfill_levels(db)
    return added
