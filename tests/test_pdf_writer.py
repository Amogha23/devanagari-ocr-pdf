"""Tests for shaped Devanagari PDF output and Unicode round-trip extraction."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pymupdf

from devanagari_ocr.pdf_writer import PageText, write_text_pdf, write_txt_sidecar

CONJUNCT_WORDS = [
    "प्रकृति",
    "विश्वविद्यालय",
    "क्षत्रिय",
    "ज्ञानी",
    "किंतु",
    "राष्ट्रीय",
    "शृंखला",
]


def test_write_text_pdf_shaping_and_extraction_round_trip(tmp_path: Path) -> None:
    out_pdf = tmp_path / "shaped_deva.pdf"
    p1 = (
        "देवनागरी परीक्षण पृष्ठ 1\n\n"
        + " ".join(CONJUNCT_WORDS)
        + "\n"
        + "संस्कृतम्: ॐ नमो भगवते वासुदेवाय।\n"
        + "Mixed English words: PyMuPDF + HarfBuzz 2026."
    )
    p2 = "दूसरा पृष्ठ: मराठी चाचणी — महाराष्ट्र राज्य शिक्षण मंडळ।"

    write_text_pdf(
        [PageText(1, p1), PageText(2, p2)],
        out_pdf,
        layout="page",
        font_size=12.0,
        title="Devanagari Shaping Test",
    )

    assert out_pdf.is_file()
    assert out_pdf.stat().st_size > 1000

    with pymupdf.open(str(out_pdf)) as doc:
        assert doc.page_count == 2
        extracted = doc[0].get_text("text") + "\n" + doc[1].get_text("text")

    print("\n--- PyMuPDF extracted text ---\n" + extracted)
    # Check English and core Devanagari words survive in PyMuPDF.
    # Note: MuPDF itself has a known quirk that can duplicate fragments inside
    # /ActualText spans containing reordered Indic glyphs; Poppler pdftotext
    # implements ISO 32000-1 /ActualText cleanly (checked strictly below).
    assert "PyMuPDF" in extracted
    assert "HarfBuzz" in extracted
    assert "2026" in extracted
    for word in ["देवनागरी", "परीक्षण", "प्रकृति", "क्षत्रिय", "किंतु", "मराठी"]:
        assert word in extracted, f"Missing '{word}' in PyMuPDF extracted text: {extracted!r}"

    if shutil.which("pdftotext"):
        proc = subprocess.run(
            ["pdftotext", str(out_pdf), "-"],
            capture_output=True,
            text=True,
            check=True,
        )
        print("\n--- pdftotext extracted text ---\n" + proc.stdout)
        for word in [*CONJUNCT_WORDS, "देवनागरी", "परीक्षण", "संस्कृतम्", "वासुदेवाय", "मराठी", "महाराष्ट्र", "शिक्षण", "मंडळ", "PyMuPDF", "HarfBuzz", "2026"]:
            assert word in proc.stdout, f"Missing '{word}' in pdftotext output: {proc.stdout!r}"
        # Ensure no stray control bytes leak from unmapped HarfBuzz glyph CIDs.
        for bad_ch in ["\x12", "\x14", "\x1a", "\x1d", "शि6क्षण"]:
            assert bad_ch not in proc.stdout


def test_flow_layout_and_txt_sidecar(tmp_path: Path) -> None:
    out_pdf = tmp_path / "flow.pdf"
    txt_path = tmp_path / "flow.txt"
    pages = [PageText(1, "पहला भाग।"), PageText(2, "दूसरा भाग।")]

    write_text_pdf(pages, out_pdf, layout="flow", show_footer=False)
    write_txt_sidecar(pages, txt_path)

    with pymupdf.open(str(out_pdf)) as doc:
        assert doc.page_count == 1
        text = doc[0].get_text("text")
        assert "पहला" in text and "दूसरा" in text

    txt_content = txt_path.read_text(encoding="utf-8")
    assert "--- Page 1 ---" in txt_content
    assert "--- Page 2 ---" in txt_content
    assert "पहला भाग।" in txt_content
