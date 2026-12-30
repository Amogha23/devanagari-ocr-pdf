"""Unit tests for Unicode Devanagari normalization and OCR cleanup."""

from __future__ import annotations

import unicodedata

from devanagari_ocr.postprocess import normalize_devanagari


def test_nfc_normalization_and_control_chars() -> None:
    # Decomposed nukta sequence + stray form feed
    raw = "क़\x0c   दुनिया\x07\r\nदूसरी   लाइन"
    cleaned = normalize_devanagari(raw, preserve_line_breaks=True)
    assert "\x0c" not in cleaned
    assert "\x07" not in cleaned
    assert "\r" not in cleaned
    assert cleaned == unicodedata.normalize("NFC", "क़ दुनिया\nदूसरी लाइन")


def test_preserves_valid_devanagari_zwj_zwnj_only() -> None:
    # ZWJ between Devanagari chars is kept; stray ZWJ in ASCII/edges is stripped.
    raw = "\u200dक\u200dष English\u200cText"
    cleaned = normalize_devanagari(raw)
    assert "क\u200dष" in cleaned
    assert not cleaned.startswith("\u200d")
    assert "EnglishText" in cleaned


def test_flow_mode_joins_soft_wraps_and_keeps_paragraphs() -> None:
    raw = "यह पहली लाइन है\nयह दूसरी लाइन है।\n\n\n\nनया पैराग्राफ।"
    cleaned = normalize_devanagari(raw, preserve_line_breaks=False)
    assert cleaned == "यह पहली लाइन है यह दूसरी लाइन है।\n\nनया पैराग्राफ।"


def test_fix_danda_converts_pipes_after_devanagari_only() -> None:
    raw = "भारत महान है|\nश्लोक समाप्त||\nKeep ASCII pipe a | b"
    cleaned = normalize_devanagari(raw, fix_danda=True)
    assert "है ।\n" in cleaned
    assert "समाप्त ॥\n" in cleaned
    assert "a | b" in cleaned
