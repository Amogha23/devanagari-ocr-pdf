"""End-to-end Devanagari image-PDF to clean Devanagari text-PDF pipeline."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from devanagari_ocr.ocr_engine import check_tesseract_available, ocr_page
from devanagari_ocr.pdf_reader import get_pdf_page_count, iter_pdf_pages, parse_page_range
from devanagari_ocr.pdf_writer import PageText, write_text_pdf, write_txt_sidecar
from devanagari_ocr.postprocess import normalize_devanagari
from devanagari_ocr.preprocess import preprocess_image
from devanagari_ocr.resources import find_font_files

ProgressCallback = Callable[[int, int, str], None]


@dataclass(frozen=True)
class ConversionOptions:
    """Configuration options for converting a scanned Devanagari PDF."""

    input_pdf: Path
    output_pdf: Path
    lang: str = "hin+eng"
    dpi: int = 300
    psm: int = 3
    oem: int = 1
    pages: str | None = None
    layout: str = "page"  # "page" | "flow"
    page_format: str = "A4"
    match_page_size: bool = False
    font_size: float = 11.0
    show_footer: bool = True
    preprocess: bool = True
    deskew: bool = True
    denoise: bool = True
    threshold: str = "otsu"  # "otsu" | "adaptive" | "none"
    fix_danda: bool = False
    save_txt: bool = False
    txt_output: Path | None = None
    password: str | None = None
    tesseract_cmd: str | None = None
    tessdata_dir: Path | None = None
    timeout_per_page: int = 120


@dataclass(frozen=True)
class PageStats:
    """Per-page conversion metrics."""

    page_number: int
    word_count: int
    mean_confidence: float
    skew_angle_deg: float


@dataclass(frozen=True)
class ConversionResult:
    """Summary of a completed PDF conversion."""

    output_pdf: Path
    txt_output: Path | None
    pages_processed: int
    total_words: int
    mean_confidence: float
    elapsed_seconds: float
    per_page_stats: list[PageStats] = field(default_factory=list)


class ConversionCancelled(Exception):
    """Raised when conversion is cancelled via cancel_event."""


def convert_pdf(
    options: ConversionOptions,
    *,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> ConversionResult:
    """Convert an image-based Devanagari PDF into a clean vector-text PDF."""
    start_time = time.monotonic()

    input_pdf = options.input_pdf.expanduser().resolve()
    output_pdf = options.output_pdf.expanduser().resolve()
    if input_pdf == output_pdf:
        raise ValueError("Output PDF path must differ from input PDF path.")

    # Fail fast before rendering pages if fonts or Tesseract language packs are missing.
    fonts = find_font_files()
    resolved_cmd, resolved_tessdata = check_tesseract_available(
        options.lang,
        tesseract_cmd=options.tesseract_cmd,
        tessdata_dir=options.tessdata_dir,
    )

    total_doc_pages = get_pdf_page_count(input_pdf, password=options.password)
    selected_pages = parse_page_range(options.pages, total_doc_pages)
    total_selected = len(selected_pages)

    extracted_pages: list[PageText] = []
    page_stats: list[PageStats] = []
    total_words = 0
    weighted_conf_sum = 0.0

    preserve_breaks = options.layout == "page"

    for idx, page_img in enumerate(
        iter_pdf_pages(
            input_pdf,
            dpi=options.dpi,
            pages=options.pages,
            password=options.password,
        ),
        start=1,
    ):
        if cancel_event is not None and cancel_event.is_set():
            raise ConversionCancelled("Conversion cancelled by user.")

        if progress_callback:
            progress_callback(
                idx - 1,
                total_selected,
                f"Processing page {page_img.page_number} ({idx}/{total_selected})...",
            )

        if options.preprocess:
            ocr_input, skew_deg = preprocess_image(
                page_img.image,
                deskew=options.deskew,
                denoise=options.denoise,
                threshold=options.threshold,
            )
        else:
            ocr_input, skew_deg = page_img.image, 0.0

        ocr_res = ocr_page(
            ocr_input,
            lang=options.lang,
            psm=options.psm,
            oem=options.oem,
            dpi=options.dpi,
            tesseract_cmd=resolved_cmd,
            tessdata_dir=resolved_tessdata,
            timeout=options.timeout_per_page,
        )

        cleaned_text = normalize_devanagari(
            ocr_res.text,
            preserve_line_breaks=preserve_breaks,
            fix_danda=options.fix_danda,
        )

        extracted_pages.append(
            PageText(
                page_number=page_img.page_number,
                text=cleaned_text,
                width_pt=page_img.width_pt,
                height_pt=page_img.height_pt,
            )
        )
        page_stats.append(
            PageStats(
                page_number=page_img.page_number,
                word_count=ocr_res.word_count,
                mean_confidence=ocr_res.mean_confidence,
                skew_angle_deg=skew_deg,
            )
        )
        total_words += ocr_res.word_count
        weighted_conf_sum += ocr_res.mean_confidence * ocr_res.word_count

        if progress_callback:
            skew_note = f", deskew {skew_deg:+.1f}°" if abs(skew_deg) >= 0.3 else ""
            progress_callback(
                idx,
                total_selected,
                f"Page {page_img.page_number}: {ocr_res.word_count} words, "
                f"{ocr_res.mean_confidence:.1f}% conf{skew_note}",
            )

    if cancel_event is not None and cancel_event.is_set():
        raise ConversionCancelled("Conversion cancelled by user.")

    write_text_pdf(
        extracted_pages,
        output_pdf,
        layout=options.layout,
        page_format=options.page_format,
        match_page_size=options.match_page_size,
        font_size=options.font_size,
        show_footer=options.show_footer,
        title=input_pdf.stem,
        fonts=fonts,
    )

    txt_path: Path | None = None
    if options.save_txt or options.txt_output is not None:
        txt_path = (
            options.txt_output.expanduser().resolve()
            if options.txt_output is not None
            else output_pdf.with_suffix(".txt")
        )
        write_txt_sidecar(extracted_pages, txt_path)

    mean_conf = (weighted_conf_sum / total_words) if total_words > 0 else 0.0
    elapsed = time.monotonic() - start_time

    return ConversionResult(
        output_pdf=output_pdf,
        txt_output=txt_path,
        pages_processed=len(extracted_pages),
        total_words=total_words,
        mean_confidence=mean_conf,
        elapsed_seconds=elapsed,
        per_page_stats=page_stats,
    )
