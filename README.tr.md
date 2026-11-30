# StudyForge App

Apple Silicon Mac'te **tamamen yerel ve çevrimdışı** çalışan ders çalışma masası. İngilizce mühendislik
slaytlarını (Physics 1, General Chemistry 1, Mathematics…) yükle; formül, tanım, yasa ve örnek soruları
otomatik ayıklasın, flashcard ve Casio fx-82MS tuş sıralı adım adım pratiğe dönüştürsün, iPad'e uygun PDF üretsin.
API anahtarı yok, internet gerekmez (KaTeX ve Tailwind `static/vendor` içinde gömülü).

## Kurulum (tek adım)
```bash
cd StudyForge
./setup.sh          # .venv + bağımlılıklar + örnek PDF'ler + testler
./run.sh            # macOS penceresinde açar (pywebview)
./run.sh --browser  # tarayıcıda açar
./build_mac_app.sh  # dist/StudyForge.app  (--install ile /Applications'a kopyalar)
```
Gereksinim: Python 3.10+ (`brew install python@3.12`). macOS'un yerleşik 3.9'u yetmez.

## Klasör yapısı
```
app.py               pywebview penceresi + arka planda FastAPI (uvicorn)
backend/api.py       REST API (/api/...), statik arayüzü sunar
core/                SQLite katmanı, iş mantığı, Casio fx-82MS tuş dönüştürücü
parser/              PyMuPDF + MarkItDown ayrıştırıcı, başlık/tanım/yasa/denklem/örnek sınıflandırıcı, LaTeX dönüştürücü
exporter/            ReportLab + matplotlib mathtext ile iPad (3:4) / A4 formül-özet PDF'i
static/              HTML + Tailwind + KaTeX (+mhchem) arayüz, karanlık tema
sample_data/         Gömülü örnekler: Vectors & Kinematics, Stoichiometry (+ test PDF'leri)
tests/               pytest: ayrıştırıcı, Casio, API, AI köprüsü, PDF
tools/               örnek slayt PDF üretici, .app ikonu
```

## Giriş ve Yönetici Paneli (v1.2)

- İlk açılışta **yönetici hesabı** oluşturulur (kullanıcı adı + şifre).
- Sonraki her açılışta program kullanıcı adı ve şifre ister.
- Sağ üstteki isim menüsünden **🛡️ Yönetici Paneli**:
  - üye ekle
  - dondur / aktifleştir
  - yönetici yap
  - şifre sıfırla
  - sil
- Herkes kendi şifresini **🔑 Şifremi değiştir** ile değiştirebilir.
- Şifreler PBKDF2-SHA256 ile özetlenerek saklanır, düz metin tutulmaz. 5 hatalı denemeden sonra 60 sn bekleme gelir.
- Not: hesaplar bu Mac'teki yerel veritabanında durur (`studyforge.sqlite3`). Bu yalnızca o Mac'teki uygulamayı korur.

## Fotoğraf yükleme (tahta / defter)

- **PDF / Foto Yükle** ile JPG, PNG, HEIC (iPhone), WEBP fotoğrafları seçilebilir. Birden fazla fotoğraf tek konu olur.
- Fotoğraflar düzeltilip (yön, en fazla 2000 px) JPEG olarak veritabanına kaydedilir. Konu sayfasında galeri olarak görünür.
- Yazı, tarayıcıda ücretsiz **Tesseract.js** ile okunur (ilk seferde ~10 MB indirilir, internet gerekir).
- Okunan metinden PDF'lerdeki gibi formül, tanım ve kart çıkarılır.
- El yazısında tanıma sınırlıdır. Fotoğraf her durumda saklanır, **Yazıyı yeniden tanı** ile tekrar denenebilir.

## Online sürüm (ücretsiz: Render + Neon)

Aynı kod tarayıcıdan da çalışır (Windows, Mac, telefon):
- **Neon** (ücretsiz Postgres): hesaplar, dersler ve her üyenin ilerlemesi burada tutulur.
- **Render** (ücretsiz web servisi): uygulama burada çalışır, `web.py` + `requirements-web.txt`. Depodaki `render.yaml` ayarları hazır.
- Yönetici dersleri ve PDF'leri yükler, herkes aynı içeriği görür. Flashcard ilerlemesi ve sınav geçmişi üyeye özeldir.
- Üyeler içeriği değiştiremez: yükleme, silme ve içe aktarma yönetici işidir.
- Online modda yüklenen PDF ayrıştırıldıktan sonra silinir, sadece çıkarılan içerik saklanır.
- Ücretsiz plan sınırları:
  - 15 dk kullanılmazsa servis uyur, ilk açılış ~1 dk sürer.
  - Neon'da 0,5 GB yer var.
  - Sunucu 512 MB RAM'li.
- Yerelde Postgres ile test: `SF_TEST_PG=postgresql://... pytest`

## Sekmeler
- **Kütüphane**: ders klasörleri, konu kartları (Formül/Tanım/Yasa/Örnek filtreleri), slaytlar, ⌘K arama, PDF/PPTX/DOCX yükleme (sürükle-bırak).
- **Flashcards**: Leitner kutuları. `Boşluk/Enter` çevir, `←/→` gezin, `1/2/3` değerlendir, `S` karıştır.
- **Adım Adım Pratik**: `N` sonraki adım, `A` tümü, `↑/↓` soru değiştir. Her adımda formül + Casio fx-82MS tuş sırası + beklenen ekran sonucu. Soldaki çeviriciye kendi ifadeni yaz.
- **Sınav**: ders/konu seç, soru sayısı ve süre belirle; istersen yeni üretilmiş sorular karıştır. Sayısal cevaplar ±%2 toleransla puanlanır, sonra her sorunun adım adım çözümü ve Casio tuşları gösterilir. Geçmiş sınav skorları saklanır.
- **Araçlar**: interaktif grafik (4 fonksiyon, a/b/c kaydırıcıları, yakınlaştır/kaydır, hazır fizik-kimya-matematik grafikleri) ve 14 kategorili birim dönüştürücü.
- **Soru üretici** (Pratik sekmesi, "⚡ Yeni soru üret"): Physics 1, General Chemistry 1 ve Mathematics için 18 türde, rastgele sayılı, adım adım çözümlü ve Casio tuşlu sorular; tamamen çevrimdışı.
- **Sürükle-bırak**: PDF'leri pencerenin herhangi bir yerine bırak (çoklu dosya). Ders adı dosya adından tahmin edilir. Konu sayfasında "Alt başlıklar" ve "Formül kartları" görünümleri var.
- **AI Köprüsü**: "Soru Üretme İstemini Kopyala" → ChatGPT/Claude/Gemini'ye yapıştır → dönen JSON'u "Soru Paketi İçe Aktar". `casio_expr` alanlarından tuş sıraları otomatik üretilir; kod bloklu veya tek ters bölü hatalı JSON da tolere edilir.
- **iPad PDF**: konu seç → iPad 11″ (3:4) veya A4; sağda %33 ve altta %16 çizgili not alanı.

## Veri konumları (macOS)
- Veritabanı ve yüklemeler: `~/Library/Application Support/StudyForge/`
- PDF çıktıları: `~/Documents/StudyForge/Exports/`
- Değiştirmek için: `STUDYFORGE_DATA`, `STUDYFORGE_EXPORTS` ortam değişkenleri.

## Notlar
- Ayrıştırma sezgiseldir: slayt düzenine göre bazı formüller "Not" ya da "Tanım" olarak düşebilir; KaTeX dönüşümü en iyi çaba esaslıdır. Taranmış (görüntü) PDF'lerde metin yoksa OCR yapılmaz.
- Casio tuşları fx-82MS içindir: π = `SHIFT EXP`, eˣ = `SHIFT ln`, sin⁻¹ = `SHIFT sin`, 10ⁿ için `EXP`, negatif için `(-)`. Açı modu: `MODE MODE 1` (Deg).
