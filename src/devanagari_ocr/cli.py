"""Command-line interface for Devanagari image-PDF to text-PDF conversion."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from devanagari_ocr import __version__
from devanagari_ocr.pipeline import ConversionCancelled, ConversionOptions, convert_pdf


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devanagari-ocr-pdf",
        description=(
            "Convert scanned / image-only Devanagari PDFs (Hindi, Marathi, Sanskrit, Nepali) "
            "into clean, properly shaped Unicode Devanagari text PDFs."
        ),
    )
    parser.add_argument("input", nargs="?", type=Path, help="Input scanned Devanagari PDF file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output clean text PDF file (default: <input>_text.pdf)",
    )
    parser.add_argument(
        "-l",
        "--lang",
        default="hin+eng",
        help="Tesseract language code(s), e.g. hin+eng, hin, mar, san, nep, Devanagari (default: hin+eng)",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="Rasterization DPI for OCR (default: 300)",
    )
    parser.add_argument(
        "--psm",
        type=int,
        default=3,
        help="Tesseract page segmentation mode (default: 3 = auto; use 6 for uniform block of text)",
    )
    parser.add_argument(
        "--pages",
        default=None,
        help="1-indexed page selection, e.g. '1-5,8,10-' (default: all pages)",
    )
    parser.add_argument(
        "--layout",
        choices=("page", "flow"),
        default="page",
        help="Output PDF layout: 'page' keeps one page per scan, 'flow' reflows continuously (default: page)",
    )
    parser.add_argument(
        "--page-format",
        default="A4",
        help="Output PDF page format: A4, Letter, Legal (default: A4)",
    )
    parser.add_argument(
        "--match-page-size",
        action="store_true",
        help="In 'page' layout, match each output page size to its input PDF page",
    )
    parser.add_argument(
        "--font-size",
        type=float,
        default=11.0,
        help="Body font size in points (default: 11.0)",
    )
    parser.add_argument(
        "--no-footer",
        action="store_true",
        help="Omit page number footer in output PDF",
    )
    parser.add_argument(
        "--threshold",
        choices=("otsu", "adaptive", "none"),
        default="otsu",
        help="Image binarization mode (default: otsu)",
    )
    parser.add_argument("--no-deskew", action="store_true", help="Disable automatic deskewing")
    parser.add_argument("--no-denoise", action="store_true", help="Disable bilateral denoising")
    parser.add_argument(
        "--no-preprocess",
        action="store_true",
        help="Skip all image preprocessing (send raw rasterized page to Tesseract)",
    )
    parser.add_argument(
        "--fix-danda",
        action="store_true",
        help="Convert trailing ASCII '|' / '||' after Devanagari words into '।' / '॥'",
    )
    parser.add_argument(
        "--txt",
        action="store_true",
        help="Also save a UTF-8 .txt sidecar file alongside the output PDF",
    )
    parser.add_argument(
        "--txt-output",
        type=Path,
        default=None,
        help="Custom path for UTF-8 .txt sidecar output (implies --txt)",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Password for encrypted input PDFs",
    )
    parser.add_argument(
        "--tesseract-cmd",
        default=None,
        help="Explicit path to Tesseract executable",
    )
    parser.add_argument(
        "--tessdata-dir",
        type=Path,
        default=None,
        help="Explicit path to Tesseract tessdata directory",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Per-page Tesseract timeout in seconds (default: 120)",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch the desktop GUI window",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress per-page progress output",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _default_output_path(input_pdf: Path) -> Path:
    return input_pdf.with_name(f"{input_pdf.stem}_text.pdf")


def run_cli(args: argparse.Namespace) -> int:
    """Execute CLI conversion based on parsed arguments."""
    if args.input is None:
        build_parser().print_help(sys.stderr)
        return 2

    input_pdf: Path = args.input
    output_pdf: Path = args.output if args.output is not None else _default_output_path(input_pdf)

    options = ConversionOptions(
        input_pdf=input_pdf,
        output_pdf=output_pdf,
        lang=args.lang,
        dpi=args.dpi,
        psm=args.psm,
        pages=args.pages,
        layout=args.layout,
        page_format=args.page_format,
        match_page_size=args.match_page_size,
        font_size=args.font_size,
        show_footer=not args.no_footer,
        preprocess=not args.no_preprocess,
        deskew=not args.no_deskew,
        denoise=not args.no_denoise,
        threshold=args.threshold,
        fix_danda=args.fix_danda,
        save_txt=args.txt or args.txt_output is not None,
        txt_output=args.txt_output,
        password=args.password,
        tesseract_cmd=args.tesseract_cmd,
        tessdata_dir=args.tessdata_dir,
        timeout_per_page=args.timeout,
    )

    def on_progress(current: int, total: int, message: str) -> None:
        if not args.quiet:
            print(f"[{current}/{total}] {message}", flush=True)

    try:
        result = convert_pdf(options, progress_callback=on_progress)
    except ConversionCancelled:
        print("Conversion cancelled.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        print(
            f"\nDone! Wrote {result.output_pdf} "
            f"({result.pages_processed} page(s), {result.total_words} words, "
            f"avg confidence {result.mean_confidence:.1f}%, {result.elapsed_seconds:.2f}s)"
        )
        if result.txt_output is not None:
            print(f"Text sidecar: {result.txt_output}")
    return 0
