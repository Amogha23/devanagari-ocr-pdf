# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building devanagari-ocr-pdf standalone executable (Linux & Windows)."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH)
SRC = ROOT / "src"

datas = []
fonts_dir = ROOT / "assets" / "fonts"
if fonts_dir.is_dir():
    for font_file in fonts_dir.glob("*.ttf"):
        datas.append((str(font_file), "assets/fonts"))

tessdata_dir = ROOT / "assets" / "tessdata"
if tessdata_dir.is_dir():
    for model in tessdata_dir.rglob("*.traineddata"):
        rel_parent = model.parent.relative_to(ROOT).as_posix()
        datas.append((str(model), rel_parent))

binaries = []
binaries += collect_dynamic_libs("uharfbuzz")

hiddenimports = [
    "uharfbuzz",
    "fontTools",
    "fontTools.ttLib",
    "fpdf",
    "pymupdf",
    "pytesseract",
    "cv2",
    "PIL",
    "PIL.Image",
]
hiddenimports += collect_submodules("devanagari_ocr")

# Exclude heavy optional/unused modules (including pymupdf-layout's onnxruntime/networkx).
excludes = [
    "onnxruntime",
    "pymupdf4llm",
    "pymupdf_layout",
    "networkx",
    "matplotlib",
    "scipy",
    "pandas",
    "torch",
    "tensorflow",
    "sklearn",
    "pytest",
    "IPython",
    "jupyter",
]

a = Analysis(
    [str(SRC / "devanagari_ocr" / "__main__.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="devanagari-ocr-pdf",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
