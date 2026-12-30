@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo ==> Fetching Devanagari font assets...
python scripts\fetch_assets.py
if errorlevel 1 exit /b 1

if /I "%~1"=="--with-tessdata" (
    echo ==> Downloading tessdata_best language models...
    python scripts\fetch_assets.py --with-tessdata
    if errorlevel 1 exit /b 1
)

echo ==> Installing dependencies...
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
if errorlevel 1 exit /b 1

echo ==> Running PyInstaller to build devanagari-ocr-pdf.exe...
pyinstaller --clean --noconfirm devanagari_ocr.spec
if errorlevel 1 exit /b 1

echo.
echo Build complete: dist\devanagari-ocr-pdf.exe
echo.
echo NOTE: Make sure Tesseract-OCR is either installed on the target PC
echo (https://github.com/UB-Mannheim/tesseract/wiki) OR placed inside a
echo "tesseract\" folder next to devanagari-ocr-pdf.exe with its tessdata files.
exit /b 0
