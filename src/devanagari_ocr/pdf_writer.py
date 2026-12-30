"""Clean Devanagari vector-text PDF writer powered by fpdf2 + uharfbuzz (HarfBuzz)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fpdf import FPDF

from devanagari_ocr.resources import FontBundle, find_font_files

_PT_TO_MM = 25.4 / 72.0


@dataclass(frozen=True)
class PageText:
    """Normalized text content for one page."""

    page_number: int
    text: str
    width_pt: float = 595.28  # A4 default
    height_pt: float = 841.89


class _DevanagariPDF(FPDF):
    def __init__(
        self,
        fonts: FontBundle,
        *,
        page_format: str = "A4",
        font_size: float = 11.0,
        line_height_factor: float = 1.65,
        margin_mm: float = 16.0,
        show_footer: bool = True,
        title: str = "",
    ) -> None:
        super().__init__(orientation="P", unit="mm", format=page_format)
        self._font_size = font_size
        self._line_height_mm = font_size * _PT_TO_MM * line_height_factor
        self._show_footer = show_footer

        self.set_margins(left=margin_mm, top=margin_mm, right=margin_mm)
        self.set_auto_page_break(auto=True, margin=margin_mm + (6.0 if show_footer else 0.0))

        # Register Devanagari font (Regular + optional Bold) and Latin fallback.
        self.add_font("NotoDeva", style="", fname=str(fonts.regular))
        if fonts.bold and fonts.bold.is_file():
            self.add_font("NotoDeva", style="B", fname=str(fonts.bold))
        if fonts.fallback and fonts.fallback.is_file():
            self.add_font("NotoFallback", style="", fname=str(fonts.fallback))
            self.set_fallback_fonts(["NotoFallback"])

        # Enable HarfBuzz OpenType shaping (essential for Devanagari conjuncts & matras).
        self.set_text_shaping(use_shaping_engine=True, direction="ltr")
        self.set_font("NotoDeva", size=font_size)

        self.set_creator("devanagari-ocr-pdf")
        if title:
            self.set_title(title)

    def footer(self) -> None:
        if not self._show_footer:
            return
        self.set_y(-12)
        self.set_font("NotoDeva", size=max(8.0, self._font_size - 2.5))
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, f"{self.page_no()}", align="C")
        self.set_text_color(0, 0, 0)
        self.set_font("NotoDeva", size=self._font_size)

    def write_text_block(self, text: str) -> None:
        """Render multi-paragraph text with safe Devanagari spacing and /ActualText spans.

        HarfBuzz splits pre-base vowel signs (like U+093F 'ि') into multiple visual
        glyphs; fpdf2 leaves secondary glyphs unmapped in ToUnicode. Wrapping each
        visual line in an ISO 32000-1 /Span <</ActualText ...>> preserves exact
        logical Unicode for copy-paste and search across compliant PDF viewers
        (Adobe Acrobat, Chrome, Firefox, Preview, Poppler pdftotext).
        """
        if not text:
            return
        self.set_font("NotoDeva", size=self._font_size)
        self.set_text_color(20, 20, 20)
        paragraphs = text.split("\n\n")
        for idx, para in enumerate(paragraphs):
            lines = para.split("\n")
            for raw_line in lines:
                stripped = raw_line.rstrip()
                if not stripped:
                    self.ln(self._line_height_mm * 0.5)
                    continue

                wrapped_lines = self.multi_cell(
                    w=self.epw,
                    h=self._line_height_mm,
                    text=stripped,
                    dry_run=True,
                    output="LINES",
                )
                for vis_line in wrapped_lines:
                    if not vis_line:
                        self.ln(self._line_height_mm * 0.5)
                        continue
                    # Trigger page break BEFORE opening BDC so spans never straddle pages.
                    if self.will_page_break(self._line_height_mm):
                        self.add_page()
                        self.set_font("NotoDeva", size=self._font_size)
                        self.set_text_color(20, 20, 20)
                    utf16_hex = "FEFF" + vis_line.encode("utf-16-be").hex().upper()
                    self._out(f"/Span << /ActualText <{utf16_hex}> >> BDC")
                    self.cell(
                        w=self.epw,
                        h=self._line_height_mm,
                        text=vis_line,
                        new_x="LMARGIN",
                        new_y="NEXT",
                        align="L",
                    )
                    self._out("EMC")
            if idx < len(paragraphs) - 1:
                self.ln(self._line_height_mm * 0.45)


def write_text_pdf(
    pages: list[PageText],
    output_pdf: Path,
    *,
    layout: str = "page",
    page_format: str = "A4",
    match_page_size: bool = False,
    font_size: float = 11.0,
    show_footer: bool = True,
    title: str = "",
    fonts: FontBundle | None = None,
) -> Path:
    """Write extracted Devanagari text pages into a clean vector-text PDF.

    Args:
        pages: Ordered list of PageText items.
        output_pdf: Destination PDF file path.
        layout: 'page' (one output page break per input page) or 'flow' (continuous).
        page_format: Standard page format ('A4', 'Letter', 'Legal', etc.).
        match_page_size: In 'page' mode, size each output page to match its source scan.
        font_size: Body text font size in points.
        show_footer: Render centered page numbers in the footer.
        title: PDF metadata title.
        fonts: Optional pre-resolved FontBundle.
    """
    if layout not in ("page", "flow"):
        raise ValueError(f"Invalid layout '{layout}'. Choose 'page' or 'flow'.")
    if font_size <= 4 or font_size > 72:
        raise ValueError(f"Font size must be between 4 and 72 pt (got {font_size}).")

    resolved_fonts = fonts or find_font_files()
    pdf = _DevanagariPDF(
        resolved_fonts,
        page_format=page_format,
        font_size=font_size,
        show_footer=show_footer,
        title=title,
    )

    if not pages:
        pdf.add_page()
    elif layout == "page":
        for page in pages:
            if match_page_size and page.width_pt > 50 and page.height_pt > 50:
                fmt = (page.width_pt * _PT_TO_MM, page.height_pt * _PT_TO_MM)
                pdf.add_page(format=fmt)
            else:
                pdf.add_page()
            pdf.write_text_block(page.text)
    else:
        pdf.add_page()
        combined = "\n\n".join(p.text for p in pages if p.text.strip())
        pdf.write_text_block(combined)

    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_pdf))
    return output_pdf


def write_txt_sidecar(pages: list[PageText], txt_path: Path) -> Path:
    """Write extracted Devanagari Unicode text to a UTF-8 .txt sidecar file."""
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    sections = [f"--- Page {page.page_number} ---\n{page.text}" for page in pages]
    txt_path.write_text("\n\n".join(sections).strip() + "\n", encoding="utf-8")
    return txt_path
