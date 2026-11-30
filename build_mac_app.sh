#!/usr/bin/env bash
# StudyForge.app oluşturur (PyInstaller, Apple Silicon/arm64). Çıktı: dist/StudyForge.app
# Kullanım: ./build_mac_app.sh            -> dist/StudyForge.app
#           ./build_mac_app.sh --install  -> ayrıca /Applications içine kopyalar
set -euo pipefail
cd "$(dirname "$0")"

if [ "$(uname)" != "Darwin" ]; then
  echo "Bu betik macOS içindir (.app paketi). Linux'ta 'python app.py --browser' kullanın."; exit 1
fi
[ -d .venv ] || ./setup.sh
source .venv/bin/activate
pip install --quiet "pyinstaller>=6.6"

# Uygulama ikonu (iconutil ile .icns üretilir; başarısız olursa ikonsuz devam)
ICON_ARGS=()
if python tools/make_icon.py build/StudyForge.iconset >/dev/null 2>&1 && iconutil -c icns build/StudyForge.iconset -o build/StudyForge.icns 2>/dev/null; then
  ICON_ARGS=(--icon build/StudyForge.icns)
fi

rm -rf dist/StudyForge.app build/StudyForge
pyinstaller --noconfirm --clean --windowed \
  --name StudyForge \
  --osx-bundle-identifier com.studyforge.app \
  --target-architecture arm64 \
  "${ICON_ARGS[@]}" \
  --add-data "static:static" \
  --add-data "sample_data:sample_data" \
  --collect-submodules uvicorn \
  --collect-all markitdown \
  --collect-all magika \
  --collect-all pymupdf \
  --collect-submodules webview \
  --hidden-import backend.api --hidden-import parser.pdf_parser --hidden-import exporter.ipad_pdf \
  --hidden-import sample_data.content \
  app.py

echo "✅ Oluşturuldu: dist/StudyForge.app"
echo "   İlk açılışta Gatekeeper uyarırsa: sağ tık → Aç  (veya: xattr -dr com.apple.quarantine dist/StudyForge.app)"
echo "   Veriler: ~/Library/Application Support/StudyForge  ·  PDF'ler: ~/Documents/StudyForge/Exports"

if [ "${1:-}" = "--install" ]; then
  rm -rf /Applications/StudyForge.app
  cp -R dist/StudyForge.app /Applications/
  echo "📦 /Applications/StudyForge.app kuruldu"
fi
