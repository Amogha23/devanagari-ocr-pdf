"""Shared pytest fixtures for synthetic Devanagari image-PDF generation."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pymupdf
import pytest

from devanagari_ocr.pdf_writer import PageText, write_text_pdf

SAMPLE_PAGE_1 = (
    "भारत एक विशाल देश है।\n"
    "यहाँ विभिन्न भाषाएँ और संस्कृतियाँ हैं।\n\n"
    "हिंदी, मराठी और संस्कृत देवनागरी लिपि में लिखी जाती हैं।\n"
    "प्रकृति, विश्वविद्यालय, क्षत्रिय, ज्ञानी और राष्ट्रीय विकास महत्वपूर्ण हैं।\n"
    "Mixed English line: OCR Test 2026 with Devanagari।"
)

SAMPLE_PAGE_2 = (
    "दूसरा पृष्ठ: शिक्षा और विज्ञान।\n"
    "विद्या ददाति विनयं, विनयाद् याति पात्रताम्।\n\n"
    "नियमित अभ्यास से किंतु सरलता आती है।\n"
    "सभी पृष्ठों का स्पष्ट पाठ रूपांतरण सफल होना चाहिए।"
)


def make_image_only_pdf(
    dest_pdf: Path,
    pages_text: list[str],
    *,
    dpi: int = 300,
    font_size: float = 16.0,
    rotate_page_indices: dict[int, float] | None = None,
    noise_sigma: float = 0.0,
) -> Path:
    """Create a realistic image-only PDF (zero embedded text layer) containing Devanagari."""
    rotate_page_indices = rotate_page_indices or {}
    temp_vec_pdf = dest_pdf.with_name(f"_{dest_pdf.stem}_vec.pdf")
    page_objs = [PageText(page_number=i + 1, text=t) for i, t in enumerate(pages_text)]
    write_text_pdf(
        page_objs,
        temp_vec_pdf,
        layout="page",
        font_size=font_size,
        show_footer=False,
    )

    out_doc = pymupdf.open()
    try:
        with pymupdf.open(str(temp_vec_pdf)) as vec_doc:
            for idx in range(vec_doc.page_count):
                page = vec_doc.load_page(idx)
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
                rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                    pix.height, pix.width, pix.n
                ).copy()

                if noise_sigma > 0:
                    rng = np.random.default_rng(42 + idx)
                    noise = rng.normal(0.0, noise_sigma, rgb.shape)
                    rgb = np.clip(rgb.astype(np.float32) + noise, 0, 255).astype(np.uint8)

                angle = rotate_page_indices.get(idx, 0.0)
                if abs(angle) > 0.01:
                    h, w = rgb.shape[:2]
                    mat = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, 1.0)
                    rgb = cv2.warpAffine(
                        rgb,
                        mat,
                        (w, h),
                        flags=cv2.INTER_CUBIC,
                        borderMode=cv2.BORDER_CONSTANT,
                        borderValue=(255, 255, 255),
                    )

                ok, png_buf = cv2.imencode(".png", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
                assert ok
                out_page = out_doc.new_page(width=page.rect.width, height=page.rect.height)
                out_page.insert_image(out_page.rect, stream=png_buf.tobytes())
        out_doc.save(str(dest_pdf))
    finally:
        out_doc.close()
        temp_vec_pdf.unlink(missing_ok=True)

    return dest_pdf


@pytest.fixture
def sample_scan_pdf(tmp_path: Path) -> Path:
    """Two-page synthetic scanned Devanagari PDF (page 2 slightly rotated + light grain)."""
    return make_image_only_pdf(
        tmp_path / "sample_scan.pdf",
        [SAMPLE_PAGE_1, SAMPLE_PAGE_2],
        dpi=300,
        font_size=15.0,
        rotate_page_indices={1: 2.5},
        noise_sigma=6.0,
    )
