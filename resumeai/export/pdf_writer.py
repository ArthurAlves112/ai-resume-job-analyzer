"""Write the resume as a text-based, single-column PDF."""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from resumeai.export.docx_writer import heading_lines
from resumeai.optimize.tailor import ResumeDocument
from resumeai.parsing.text import is_bullet, strip_bullet

_FONTS = Path(__file__).parent.parent / "assets" / "fonts"
INK, MUTED, RULE = HexColor("#1b2538"), HexColor("#56627a"), HexColor("#c9d1de")


@lru_cache(maxsize=1)
def register_fonts() -> tuple[str, str]:
    """Embed Source Sans 3 so accented and non-English names print correctly."""
    pdfmetrics.registerFont(TTFont("Body", str(_FONTS / "SourceSans3_400Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Body-Bold", str(_FONTS / "SourceSans3_700Bold.ttf")))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body", boldItalic="Body-Bold")
    return "Body", "Body-Bold"


def unsupported_characters(text: str) -> set[str]:
    """Characters the PDF font cannot draw (for example Chinese or Arabic)."""
    register_fonts()
    glyphs = pdfmetrics.getFont("Body").face.charToGlyph
    return {c for c in text if not c.isspace() and ord(c) not in glyphs}


def write_pdf(document: ResumeDocument) -> bytes:
    regular, bold = register_fonts()
    body = ParagraphStyle("body", fontName=regular, fontSize=10.5, leading=13.6, textColor=INK, spaceAfter=2)
    strong = ParagraphStyle("strong", parent=body, fontName=bold, spaceBefore=5, keepWithNext=1)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=13, bulletIndent=2, bulletFontName=regular)
    centered = ParagraphStyle("centered", parent=body, alignment=TA_CENTER, textColor=MUTED)
    name = ParagraphStyle("name", parent=body, fontName=bold, fontSize=19, leading=24, alignment=TA_CENTER)
    title = ParagraphStyle("title", parent=body, fontName=bold, fontSize=12, leading=15, spaceBefore=9, keepWithNext=1)

    story: list = []
    if document.name:
        story.append(Paragraph(escape(document.name), name))
    story += [Paragraph(escape(line), centered) for line in document.header]
    for section in document.sections:
        story.append(Paragraph(escape(section.title), title))
        story.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=1, spaceAfter=4))
        firsts = heading_lines(section)
        for line in section.lines:
            if is_bullet(line):
                story.append(Paragraph(escape(strip_bullet(line)), bullet, bulletText="•"))
            else:
                story.append(Paragraph(escape(line), strong if line in firsts else body))
    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=LETTER, leftMargin=0.8 * inch, rightMargin=0.8 * inch, topMargin=0.65 * inch,
        bottomMargin=0.65 * inch, title=f"{document.name} Resume".strip(), author=document.name,
    ).build(story or [Spacer(1, 1)])  # fmt: skip
    return buffer.getvalue()
