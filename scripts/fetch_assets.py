#!/usr/bin/env python3
"""Fetch or copy Noto Sans Devanagari fonts (and optional tessdata_best models) into assets/."""

from __future__ import annotations

import argparse
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = ROOT / "assets" / "fonts"
TESSDATA_DIR = ROOT / "assets" / "tessdata"

FONT_SPECS = {
    "NotoSansDevanagari-Regular.ttf": (
        [
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
            Path("/usr/share/fonts/noto/NotoSansDevanagari-Regular.ttf"),
        ],
        "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSansDevanagari/NotoSansDevanagari-Regular.ttf",
    ),
    "NotoSansDevanagari-Bold.ttf": (
        [
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
            Path("/usr/share/fonts/noto/NotoSansDevanagari-Bold.ttf"),
        ],
        "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSansDevanagari/NotoSansDevanagari-Bold.ttf",
    ),
    "NotoSans-Regular.ttf": (
        [
            Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
            Path("/usr/share/fonts/noto/NotoSans-Regular.ttf"),
        ],
        "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf",
    ),
}

TESSDATA_BEST_BASE = "https://github.com/tesseract-ocr/tessdata_best/raw/main"
DEFAULT_TESS_LANGS = ["hin", "mar", "san", "nep", "eng", "script/Devanagari"]


def _download(url: str, dest: Path) -> None:
    print(f"Downloading {url} -> {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "devanagari-ocr-pdf/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as out:
        shutil.copyfileobj(resp, out)


def fetch_fonts(force: bool = False) -> None:
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    for filename, (local_candidates, url) in FONT_SPECS.items():
        dest = FONTS_DIR / filename
        if dest.exists() and not force:
            print(f"[skip] {dest} already exists")
            continue
        copied = False
        for candidate in local_candidates:
            if candidate.is_file():
                shutil.copy2(candidate, dest)
                print(f"[copy] {candidate} -> {dest}")
                copied = True
                break
        if not copied:
            _download(url, dest)


def fetch_tessdata(langs: list[str], force: bool = False) -> None:
    TESSDATA_DIR.mkdir(parents=True, exist_ok=True)
    for lang in langs:
        rel = f"{lang}.traineddata"
        dest = TESSDATA_DIR / rel
        if dest.exists() and not force:
            print(f"[skip] {dest} already exists")
            continue
        url = f"{TESSDATA_BEST_BASE}/{rel}"
        _download(url, dest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--with-tessdata",
        action="store_true",
        help="Also download tessdata_best models into assets/tessdata/",
    )
    parser.add_argument(
        "--langs",
        default=",".join(DEFAULT_TESS_LANGS),
        help="Comma-separated tessdata_best language names (used with --with-tessdata)",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite existing assets")
    args = parser.parse_args(argv)

    fetch_fonts(force=args.force)
    if args.with_tessdata:
        langs = [item.strip() for item in args.langs.split(",") if item.strip()]
        fetch_tessdata(langs, force=args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
