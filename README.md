# devanagari-ocr-pdf

Offline utility to convert scanned / image-only **Devanagari PDFs** (Hindi, Marathi, Sanskrit, Nepali, and mixed Devanagari + English) into **clean, properly shaped Unicode Devanagari text PDFs**.

## How It Works

1. **PDF Rasterization** — `PyMuPDF` renders input pages at configurable DPI (no Poppler needed at runtime).
2. **Devanagari-Tuned Preprocessing** — `OpenCV` applies gentle bilateral denoising, shirorekha-aware projection-variance deskewing, binarization (`otsu`, `adaptive`, or `none`), and white margin padding.
3. **Offline OCR** — `Tesseract 5` (`--oem 1` LSTM) extracts Unicode text and confidence metrics across `hin`, `mar`, `san`, `nep`, `eng`, and `Devanagari`.
4. **Unicode Post-Processing** — NFC normalization, control-character cleanup, valid `ZWJ`/`ZWNJ` preservation, and optional `|` → `।` danda repair.
5. **Shaped Vector Text PDF Output** — `fpdf2` + `uharfbuzz` (HarfBuzz OpenType shaping) with embedded **Noto Sans Devanagari** fonts, Latin fallback, and ISO 32000-1 `/ActualText` spans per line so Devanagari conjuncts and pre-base `ि` matras copy-paste and search accurately in Acrobat, Chrome, Firefox, Preview, and `pdftotext`.

> **Tip:** For pure Hindi/Marathi/Sanskrit scans with no English words, pass `--lang hin`, `--lang mar`, or `--lang san` instead of `hin+eng` to avoid occasional English dictionary false positives on rare Devanagari words.

## Quick Start (Source)

### System Prerequisites
- **Ubuntu/Debian:**
  ```bash
  sudo apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin \
       tesseract-ocr-mar tesseract-ocr-san tesseract-ocr-script-deva \
       fonts-noto-core python3-tk
  ```
- **Windows:** Install Tesseract-OCR (e.g., UB-Mannheim installer) and include Hindi/Marathi/Sanskrit language data, or run `python scripts\fetch_assets.py --with-tessdata` to download `tessdata_best` models into `assets\tessdata\`.

### Install & Run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python scripts/fetch_assets.py

# Convert a scanned Hindi+English PDF to a clean Devanagari text PDF
devanagari-ocr-pdf scan.pdf -o clean_text.pdf

# Sanskrit scan at 400 DPI with UTF-8 .txt sidecar
devanagari-ocr-pdf grantha.pdf -o grantha_text.pdf --lang san --dpi 400 --txt

# Marathi pages 1-5 in continuous reflow layout
devanagari-ocr-pdf doc.pdf -o doc_text.pdf --lang mar+eng --pages 1-5 --layout flow

# Launch the desktop GUI
devanagari-ocr-pdf --gui
```

## Building Standalone Executables

### Linux
```bash
chmod +x build_linux.sh
./build_linux.sh
./dist/devanagari-ocr-pdf --help
```

### Windows (`.exe`)
Run `build_windows.bat` on a Windows PC (or pass `--with-tessdata` to download `tessdata_best` models):
```bat
build_windows.bat --with-tessdata
```
Alternatively, push this repository to GitHub and run the **Build Windows EXE** workflow (`.github/workflows/build-windows-exe.yml`) to produce `devanagari-ocr-pdf-windows.zip`.

## CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `input` | — | Input scanned Devanagari PDF |
| `-o, --output` | `<input>_text.pdf` | Output clean text PDF path |
| `-l, --lang` | `hin+eng` | Tesseract language code(s) (`hin`, `mar`, `san`, `nep`, `eng`, `Devanagari`) |
| `--dpi` | `300` | Rasterization DPI |
| `--psm` | `3` | Tesseract page segmentation mode (`6` for single uniform block) |
| `--pages` | all | Page selection expression (e.g. `1-3,5,8-`) |
| `--layout` | `page` | `page` (one page per scan) or `flow` (continuous reflow) |
| `--page-format` | `A4` | `A4`, `Letter`, `Legal`, etc. |
| `--match-page-size` | off | Match each output page size to its source scan (`page` mode) |
| `--font-size` | `11.0` | Body text font size in points |
| `--threshold` | `otsu` | `otsu`, `adaptive`, or `none` |
| `--no-deskew` | off | Disable automatic skew correction |
| `--no-denoise` | off | Disable gentle bilateral denoising |
| `--no-preprocess` | off | Skip all image preprocessing |
| `--fix-danda` | off | Convert trailing ASCII `|` / `||` after Devanagari words to `।` / `॥` |
| `--txt` | off | Also save a UTF-8 `.txt` sidecar file |
| `--gui` | off | Open the Tkinter desktop GUI |
