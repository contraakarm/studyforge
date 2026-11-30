#!/usr/bin/env bash
# StudyForge – tek adımda kurulum (macOS Apple Silicon / Linux)
#   ./setup.sh          -> sanal ortam + bağımlılıklar + testler
#   ./setup.sh --run    -> kurulumdan sonra uygulamayı açar
set -euo pipefail
cd "$(dirname "$0")"

say() { printf "\033[1;35m▶ %s\033[0m\n" "$*"; }

PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1; then
    if "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then PY="$c"; break; fi
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10+ bulunamadı. macOS'ta: brew install python@3.12  (Homebrew: https://brew.sh)"
  exit 1
fi
say "Python: $($PY --version) ($PY)"

if [ ! -d .venv ]; then
  say "Sanal ortam oluşturuluyor (.venv)"
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip wheel >/dev/null
say "Bağımlılıklar kuruluyor (ilk seferde birkaç dakika sürebilir)"
pip install -r requirements.txt

say "Örnek ders PDF'leri üretiliyor (sample_data/pdfs)"
python tools/make_sample_pdfs.py

say "Testler çalıştırılıyor"
python -m pytest -q tests

chmod +x run.sh build_mac_app.sh 2>/dev/null || true
say "Kurulum tamam. Başlatmak için:  ./run.sh   (tarayıcıda: ./run.sh --browser)"
say "Bağımsız .app için:            ./build_mac_app.sh"

if [ "${1:-}" = "--run" ]; then exec python app.py; fi
