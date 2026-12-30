"""Unicode normalization and OCR artifact cleanup for Devanagari text."""

from __future__ import annotations

import re
import unicodedata

# Devanagari Unicode block: U+0900..U+097F (+ Extended U+A8E0..U+A8FF)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F\uA8E0-\uA8FF]")
_DEVANAGARI_WORD_END_RE = re.compile(r"([\u0900-\u097F\uA8E0-\uA8FF])[ \t]*\|\|(?=\s|$)")
_DEVANAGARI_SINGLE_PIPE_RE = re.compile(r"([\u0900-\u097F\uA8E0-\uA8FF])[ \t]*\|(?=\s|$)")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_MULTI_BLANK_RE = re.compile(r"\n{3,}")
# Strip ASCII control chars except \n and \t.
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean_zero_width(text: str) -> str:
    """Keep ZWJ/ZWNJ only when flanked by Devanagari characters (valid conjunct hints)."""
    chars = list(text)
    out: list[str] = []
    n = len(chars)
    for idx, ch in enumerate(chars):
        if ch in ("\u200c", "\u200d"):
            prev_deva = idx > 0 and bool(_DEVANAGARI_RE.match(chars[idx - 1]))
            next_deva = idx + 1 < n and bool(_DEVANAGARI_RE.match(chars[idx + 1]))
            if prev_deva and next_deva:
                out.append(ch)
            continue
        out.append(ch)
    return "".join(out)


def normalize_devanagari(
    text: str,
    *,
    preserve_line_breaks: bool = True,
    fix_danda: bool = False,
) -> str:
    """Normalize OCR output text to clean NFC Unicode Devanagari.

    Args:
        text: Raw OCR text string.
        preserve_line_breaks: Keep individual line breaks (True for 'page' layout);
            if False, join soft-wrapped lines inside paragraphs (for 'flow' layout).
        fix_danda: Convert trailing ASCII '|' / '||' after Devanagari words into '।' / '॥'.
    """
    if not text:
        return ""

    # Normalize line endings and remove stray control characters.
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _CTRL_RE.sub("", normalized)

    # Compose canonical Unicode sequences (e.g., nukta consonants).
    normalized = unicodedata.normalize("NFC", normalized)
    normalized = _clean_zero_width(normalized)

    if fix_danda:
        normalized = _DEVANAGARI_WORD_END_RE.sub(r"\1 ॥", normalized)
        normalized = _DEVANAGARI_SINGLE_PIPE_RE.sub(r"\1 ।", normalized)

    # Normalize spaces line by line.
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in normalized.split("\n")]
    normalized = "\n".join(lines)
    normalized = _MULTI_BLANK_RE.sub("\n\n", normalized).strip()

    if not preserve_line_breaks and normalized:
        paragraphs: list[str] = []
        for para in normalized.split("\n\n"):
            joined = " ".join(line for line in para.split("\n") if line.strip())
            if joined:
                paragraphs.append(joined)
        normalized = "\n\n".join(paragraphs)

    return normalized
