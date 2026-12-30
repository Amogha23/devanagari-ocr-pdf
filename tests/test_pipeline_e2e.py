"""End-to-end tests for page-range parsing, OCR pipeline, and CLI invocation."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from devanagari_ocr.__main__ import main as cli_main
from devanagari_ocr.pdf_reader import parse_page_range
from devanagari_ocr.pipeline import ConversionOptions, convert_pdf


def test_parse_page_range_valid_cases() -> None:
    assert parse_page_range(None, 5) == [1, 2, 3, 4, 5]
    assert parse_page_range("1,3,5", 5) == [1, 3, 5]
    assert parse_page_range("2-4", 5) == [2, 3, 4]
    assert parse_page_range("4-", 6) == [4, 5, 6]
    assert parse_page_range("-2, 5", 5) == [1, 2, 5]


@pytest.mark.parametrize("bad", ["0", "6", "4-2", "-", "abc"])
def test_parse_page_range_invalid_cases(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_page_range(bad, 5)


def test_end_to_end_pipeline_image_pdf_to_text_pdf(sample_scan_pdf: Path, tmp_path: Path) -> None:
    # Sanity check: input scan really has NO embedded text layer.
    with pymupdf.open(str(sample_scan_pdf)) as src_doc:
        assert src_doc.page_count == 2
        assert src_doc[0].get_text("text").strip() == ""
        assert src_doc[1].get_text("text").strip() == ""

    out_pdf = tmp_path / "converted_text.pdf"
    progress_events: list[tuple[int, int, str]] = []

    result = convert_pdf(
        ConversionOptions(
            input_pdf=sample_scan_pdf,
            output_pdf=out_pdf,
            lang="hin+eng",
            dpi=300,
            layout="page",
            deskew=True,
            save_txt=True,
        ),
        progress_callback=lambda cur, tot, msg: progress_events.append((cur, tot, msg)),
    )

    assert result.pages_processed == 2
    assert result.total_words >= 20
    assert result.mean_confidence >= 70.0
    assert result.output_pdf.is_file()
    assert result.txt_output is not None and result.txt_output.is_file()
    assert len(progress_events) >= 2

    txt = result.txt_output.read_text(encoding="utf-8")
    print("\n--- OCR TXT Sidecar ---\n" + txt)
    for expected in ["भारत", "देश", "हिंदी", "मराठी", "संस्कृत", "देवनागरी", "शिक्षा", "विज्ञान"]:
        assert expected in txt, f"Expected OCR word '{expected}' missing in:\n{txt}"

    # Verify page 2's +2.5° skew was detected and corrected!
    page2_stats = result.per_page_stats[1]
    assert abs(page2_stats.skew_angle_deg + 2.5) <= 0.8

    # Verify output PDF has 2 real text pages (no background image).
    with pymupdf.open(str(out_pdf)) as out_doc:
        assert out_doc.page_count == 2
        assert len(out_doc[0].get_images()) == 0
        extracted = out_doc[0].get_text("text") + "\n" + out_doc[1].get_text("text")
        assert "भारत" in extracted


def test_cli_conversion_and_page_selection(sample_scan_pdf: Path, tmp_path: Path) -> None:
    out_pdf = tmp_path / "cli_page1.pdf"
    exit_code = cli_main([str(sample_scan_pdf), "-o", str(out_pdf), "--pages", "1", "--txt", "-q"])
    assert exit_code == 0
    assert out_pdf.is_file()
    assert out_pdf.with_suffix(".txt").is_file()
    with pymupdf.open(str(out_pdf)) as doc:
        assert doc.page_count == 1
