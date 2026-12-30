"""Resolve bundled assets, fonts, Tesseract executable, and tessdata directories."""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FontBundle:
    """Paths to Devanagari and fallback TrueType fonts."""

    regular: Path
    bold: Path | None = None
    fallback: Path | None = None


def _bundle_root() -> Path:
    """Return base directory containing assets (works for source tree and PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent.parent


def _executable_dir() -> Path:
    """Return directory containing the frozen executable (or project root in dev mode)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def get_asset_path(*parts: str) -> Path:
    """Resolve a path inside the project's assets/ directory."""
    return _bundle_root().joinpath("assets", *parts)


def _first_existing(candidates: list[Path]) -> Path | None:
    for path in candidates:
        if path.is_file():
            return path
    return None


def find_font_files() -> FontBundle:
    """Locate Devanagari Regular/Bold fonts and optional Latin fallback font."""
    exe_fonts = _executable_dir() / "assets" / "fonts"
    bundled_fonts = get_asset_path("fonts")

    regular_candidates = [
        bundled_fonts / "NotoSansDevanagari-Regular.ttf",
        exe_fonts / "NotoSansDevanagari-Regular.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/truetype/freefont/FreeSans.ttf"),
        Path("C:/Windows/Fonts/Nirmala.ttf"),
        Path("C:/Windows/Fonts/mangal.ttf"),
        Path("/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc"),
    ]
    bold_candidates = [
        bundled_fonts / "NotoSansDevanagari-Bold.ttf",
        exe_fonts / "NotoSansDevanagari-Bold.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
        Path("/usr/share/fonts/noto/NotoSansDevanagari-Bold.ttf"),
        Path("/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"),
        Path("C:/Windows/Fonts/NirmalaB.ttf"),
        Path("C:/Windows/Fonts/mangalb.ttf"),
    ]
    fallback_candidates = [
        bundled_fonts / "NotoSans-Regular.ttf",
        exe_fonts / "NotoSans-Regular.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
        Path("/usr/share/fonts/noto/NotoSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]

    regular = _first_existing(regular_candidates)
    if regular is None:
        raise FileNotFoundError(
            "Could not find a Devanagari TrueType font (NotoSansDevanagari-Regular.ttf). "
            "Run `python scripts/fetch_assets.py` or install `fonts-noto-core`."
        )

    return FontBundle(
        regular=regular,
        bold=_first_existing(bold_candidates),
        fallback=_first_existing(fallback_candidates),
    )


def find_tesseract_cmd() -> str:
    """Locate the Tesseract executable (bundled sibling, PATH, or standard Windows install)."""
    exe_dir = _executable_dir()
    bundled_root = _bundle_root()
    exe_name = "tesseract.exe" if os.name == "nt" else "tesseract"

    local_candidates = [
        exe_dir / "tesseract" / exe_name,
        exe_dir / exe_name,
        bundled_root / "tesseract" / exe_name,
    ]
    for candidate in local_candidates:
        if candidate.is_file():
            return str(candidate)

    from_path = shutil.which("tesseract")
    if from_path:
        return from_path

    if os.name == "nt":
        for win_candidate in [
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ]:
            if win_candidate.is_file():
                return str(win_candidate)

    return "tesseract"


def find_tessdata_dir() -> Path | None:
    """Locate a tessdata directory if bundled or configured via TESSDATA_PREFIX."""
    exe_dir = _executable_dir()
    candidates = [
        get_asset_path("tessdata"),
        exe_dir / "tessdata",
        exe_dir / "assets" / "tessdata",
        exe_dir / "tesseract" / "tessdata",
    ]
    env_prefix = os.environ.get("TESSDATA_PREFIX")
    if env_prefix:
        candidates.insert(0, Path(env_prefix))

    for candidate in candidates:
        if candidate.is_dir() and any(candidate.rglob("*.traineddata")):
            return candidate
    return None
