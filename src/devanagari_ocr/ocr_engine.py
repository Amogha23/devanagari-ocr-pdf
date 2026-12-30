"""Tesseract 5 OCR engine wrapper with language validation and confidence reporting."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytesseract
from pytesseract import Output

from devanagari_ocr.resources import find_tessdata_dir, find_tesseract_cmd


@dataclass(frozen=True)
class OcrPageResult:
    """Extracted text and quality metrics for a single OCR'd page."""

    text: str
    word_count: int
    mean_confidence: float  # 0.0..100.0


def _build_tess_config(*, psm: int, oem: int, dpi: int, tessdata_dir: Path | None) -> str:
    parts = [f"--oem {oem}", f"--psm {psm}", f"--dpi {dpi}"]
    if tessdata_dir is not None:
        # pytesseract passes config through shlex.split; escape quotes/backslashes safely.
        escaped = str(tessdata_dir).replace("\\", "/")
        parts.append(f'--tessdata-dir "{escaped}"')
    return " ".join(parts)


def list_available_languages(
    tesseract_cmd: str | None = None,
    tessdata_dir: Path | None = None,
) -> set[str]:
    """Return the set of language codes reported by Tesseract."""
    cmd = tesseract_cmd or find_tesseract_cmd()
    args = [cmd, "--list-langs"]
    if tessdata_dir is not None:
        args.extend(["--tessdata-dir", str(tessdata_dir)])
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Tesseract OCR executable not found. Install Tesseract 5 "
            "(Ubuntu: `sudo apt-get install tesseract-ocr tesseract-ocr-hin`; "
            "Windows: install UB-Mannheim Tesseract-OCR or place it in `tesseract/` next to the exe)."
        ) from exc
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"Failed to query Tesseract languages: {stderr}") from exc

    # Output format: first line is header "List of available languages...", rest are codes.
    combined = f"{proc.stdout}\n{proc.stderr}"
    langs: set[str] = set()
    for line in combined.splitlines():
        item = line.strip()
        if not item or item.startswith("List of available") or item.startswith("Error"):
            continue
        langs.add(item)
    return langs


def check_tesseract_available(
    lang: str,
    *,
    tesseract_cmd: str | None = None,
    tessdata_dir: Path | None = None,
) -> tuple[str, Path | None]:
    """Validate that Tesseract and every requested language pack exist.

    Returns (resolved_tesseract_cmd, resolved_tessdata_dir).
    """
    resolved_cmd = tesseract_cmd or find_tesseract_cmd()
    resolved_tessdata = tessdata_dir if tessdata_dir is not None else find_tessdata_dir()

    available = list_available_languages(resolved_cmd, resolved_tessdata)
    requested = [part.strip() for part in lang.split("+") if part.strip()]
    if not requested:
        raise ValueError("Language specification cannot be empty (e.g. 'hin+eng').")

    missing: list[str] = []
    for code in requested:
        # Handle both 'Devanagari' and 'script/Devanagari' conventions across OSes.
        if code in available:
            continue
        if code == "script/Devanagari" and "Devanagari" in available:
            continue
        if code == "Devanagari" and "script/Devanagari" in available:
            continue
        missing.append(code)

    if missing:
        avail_sorted = ", ".join(sorted(available)) or "(none)"
        raise RuntimeError(
            f"Missing Tesseract language pack(s): {', '.join(missing)}. "
            f"Available packs: {avail_sorted}. "
            "Install them (e.g. `sudo apt-get install tesseract-ocr-hin tesseract-ocr-mar tesseract-ocr-san`) "
            "or run `python scripts/fetch_assets.py --with-tessdata`."
        )

    return resolved_cmd, resolved_tessdata


def _normalize_lang_code(lang: str, available: set[str] | None = None) -> str:
    """Map script/Devanagari <-> Devanagari based on what the installed Tesseract reports."""
    if not available:
        return lang
    mapped: list[str] = []
    for code in (part.strip() for part in lang.split("+") if part.strip()):
        if code == "script/Devanagari" and code not in available and "Devanagari" in available:
            mapped.append("Devanagari")
        elif code == "Devanagari" and code not in available and "script/Devanagari" in available:
            mapped.append("script/Devanagari")
        else:
            mapped.append(code)
    return "+".join(mapped)


def _reconstruct_text_from_data(data: dict) -> tuple[str, int, float]:
    """Group Tesseract TSV dict entries into lines and paragraphs with confidence stats."""
    n = len(data.get("text", []))
    paragraphs: dict[tuple[int, int], dict[int, list[str]]] = {}
    confidences: list[float] = []
    word_count = 0

    for i in range(n):
        raw_word = (data["text"][i] or "").strip()
        try:
            conf = float(data["conf"][i])
        except (ValueError, TypeError):
            conf = -1.0

        if not raw_word or conf < 0:
            continue

        block_num = int(data["block_num"][i])
        par_num = int(data["par_num"][i])
        line_num = int(data["line_num"][i])

        par_key = (block_num, par_num)
        paragraphs.setdefault(par_key, {}).setdefault(line_num, []).append(raw_word)
        confidences.append(conf)
        word_count += 1

    para_texts: list[str] = []
    for par_key in sorted(paragraphs.keys()):
        lines_dict = paragraphs[par_key]
        lines = [" ".join(lines_dict[ln]) for ln in sorted(lines_dict.keys())]
        para_texts.append("\n".join(lines))

    full_text = "\n\n".join(para_texts)
    mean_conf = sum(confidences) / len(confidences) if confidences else 0.0
    return full_text, word_count, mean_conf


def ocr_page(
    image: np.ndarray,
    *,
    lang: str = "hin+eng",
    psm: int = 3,
    oem: int = 1,
    dpi: int = 300,
    tesseract_cmd: str | None = None,
    tessdata_dir: Path | None = None,
    timeout: int = 120,
) -> OcrPageResult:
    """Run Tesseract 5 OCR on a single preprocessed page image."""
    resolved_cmd = tesseract_cmd or find_tesseract_cmd()
    pytesseract.pytesseract.tesseract_cmd = resolved_cmd
    resolved_tessdata = tessdata_dir if tessdata_dir is not None else find_tessdata_dir()

    # Ensure child Tesseract process sees bundled tessdata cleanly on Windows too.
    old_prefix = os.environ.get("TESSDATA_PREFIX")
    if resolved_tessdata is not None:
        os.environ["TESSDATA_PREFIX"] = str(resolved_tessdata)

    try:
        available = list_available_languages(resolved_cmd, resolved_tessdata)
        effective_lang = _normalize_lang_code(lang, available)
        config = _build_tess_config(psm=psm, oem=oem, dpi=dpi, tessdata_dir=resolved_tessdata)
        data = pytesseract.image_to_data(
            image,
            lang=effective_lang,
            config=config,
            output_type=Output.DICT,
            timeout=timeout,
        )
    finally:
        if resolved_tessdata is not None:
            if old_prefix is None:
                os.environ.pop("TESSDATA_PREFIX", None)
            else:
                os.environ["TESSDATA_PREFIX"] = old_prefix

    text, word_count, mean_conf = _reconstruct_text_from_data(data)
    return OcrPageResult(text=text, word_count=word_count, mean_confidence=mean_conf)
