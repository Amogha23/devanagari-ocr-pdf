#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [[ -x ".venv/bin/python" ]]; then
  PYTHON=".venv/bin/python"
  PYINSTALLER=".venv/bin/pyinstaller"
else
  PYTHON="python3"
  PYINSTALLER="pyinstaller"
fi

echo "==> Ensuring Devanagari font assets are present..."
"$PYTHON" scripts/fetch_assets.py

echo "==> Building standalone Linux executable..."
"$PYINSTALLER" --clean --noconfirm devanagari_ocr.spec

echo "==> Smoke checking binary..."
./dist/devanagari-ocr-pdf --version
./dist/devanagari-ocr-pdf --help | head -n 12
ls -lh dist/devanagari-ocr-pdf
