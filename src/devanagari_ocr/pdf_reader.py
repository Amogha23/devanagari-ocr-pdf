"""PDF rasterization using PyMuPDF (no external Poppler runtime dependency)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pymupdf


@dataclass(frozen=True)
class PageImage:
    """Rasterized representation of a single PDF page."""

    page_number: int  # 1-indexed page number in source PDF
    width_pt: float
    height_pt: float
    image: np.ndarray  # RGB uint8 array of shape (H, W, 3)
    dpi: int


def parse_page_range(spec: str | None, total_pages: int) -> list[int]:
    """Parse a 1-indexed page range expression like '1-3,5,8-' into sorted unique page indices.

    Returns 1-indexed page numbers.
    """
    if total_pages <= 0:
        raise ValueError("PDF contains no pages.")
    if not spec or not spec.strip():
        return list(range(1, total_pages + 1))

    selected: set[int] = set()
    for raw_part in spec.split(","):
        part = raw_part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start_s, end_s = start_s.strip(), end_s.strip()
            if not start_s and not end_s:
                raise ValueError(f"Invalid page range segment: '{part}'")
            start = int(start_s) if start_s else 1
            end = int(end_s) if end_s else total_pages
            if start < 1 or end < 1 or start > end:
                raise ValueError(f"Invalid page range bounds: '{part}'")
            if start > total_pages:
                raise ValueError(
                    f"Page range '{part}' exceeds document length ({total_pages} pages)."
                )
            end = min(end, total_pages)
            selected.update(range(start, end + 1))
        else:
            page_num = int(part)
            if page_num < 1 or page_num > total_pages:
                raise ValueError(
                    f"Page {page_num} is out of range (1..{total_pages})."
                )
            selected.add(page_num)

    if not selected:
        raise ValueError(f"No valid pages found in range specification: '{spec}'")
    return sorted(selected)


def get_pdf_page_count(pdf_path: Path, password: str | None = None) -> int:
    """Return total number of pages in a PDF, verifying it can be opened."""
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Input PDF not found: {pdf_path}")

    with pymupdf.open(str(pdf_path)) as doc:
        if doc.needs_pass:
            if not password or not doc.authenticate(password):
                raise PermissionError(
                    f"PDF '{pdf_path.name}' is encrypted. Provide the password with --password."
                )
        return doc.page_count


def iter_pdf_pages(
    pdf_path: Path,
    *,
    dpi: int = 300,
    pages: str | None = None,
    password: str | None = None,
) -> Iterator[PageImage]:
    """Yield rasterized RGB NumPy arrays for selected pages of a PDF."""
    if dpi < 72 or dpi > 1200:
        raise ValueError(f"DPI must be between 72 and 1200 (got {dpi}).")
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Input PDF not found: {pdf_path}")

    with pymupdf.open(str(pdf_path)) as doc:
        if doc.needs_pass:
            if not password or not doc.authenticate(password):
                raise PermissionError(
                    f"PDF '{pdf_path.name}' is encrypted. Provide the password with --password."
                )
        selected = parse_page_range(pages, doc.page_count)
        for page_num in selected:
            page = doc.load_page(page_num - 1)
            pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
            rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                pix.height, pix.width, pix.n
            ).copy()
            rect = page.rect
            yield PageImage(
                page_number=page_num,
                width_pt=float(rect.width),
                height_pt=float(rect.height),
                image=rgb,
                dpi=dpi,
            )
