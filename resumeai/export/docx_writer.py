"""Write an ATS-friendly Word resume: one column, real headings, real bullets."""

from __future__ import annotations

import io
from datetime import datetime

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from resumeai.models import Section
from resumeai.optimize.tailor import ResumeDocument
from resumeai.parsing.sections import split_entries
from resumeai.parsing.text import is_bullet, strip_bullet

_INK = RGBColor(0x1B, 0x25, 0x38)


def _xml_safe(text: str) -> str:
    return "".join(c for c in text if c in "\t\n" or ord(c) >= 32)


def heading_lines(section: Section) -> set[str]:
    """First heading line of each entry, which is shown in bold."""
    if section.kind not in {"experience", "projects", "education", "volunteer"}:
        return set()
    return {e.heading[0] for e in split_entries(section) if e.heading}


def write_docx(document: ResumeDocument) -> bytes:
    doc = Document()
    page = doc.sections[0]
    page.left_margin = page.right_margin = Inches(0.8)
    page.top_margin = page.bottom_margin = Inches(0.7)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(10.5)
    normal.paragraph_format.space_after = Pt(2)

    heading = doc.styles["Heading 1"]
    heading.font.name, heading.font.size, heading.font.color.rgb = "Calibri", Pt(12), _INK
    fonts = heading.element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{attribute}"), None)
    heading.paragraph_format.space_before, heading.paragraph_format.space_after = Pt(11), Pt(3)
    border = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for key, value in (("val", "single"), ("sz", "4"), ("space", "1"), ("color", "9AA5B8")):
        bottom.set(qn(f"w:{key}"), value)
    border.append(bottom)
    heading.element.get_or_add_pPr().append(border)

    if document.name:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(_xml_safe(document.name))
        run.bold, run.font.size, run.font.color.rgb = True, Pt(18), _INK
    for line in document.header:
        doc.add_paragraph(_xml_safe(line)).alignment = WD_ALIGN_PARAGRAPH.CENTER

    for section in document.sections:
        doc.add_heading(_xml_safe(section.title), level=1)
        bold = heading_lines(section)
        for line in section.lines:
            if is_bullet(line):
                p = doc.add_paragraph(_xml_safe(strip_bullet(line)), style="List Bullet")
                p.paragraph_format.space_after = Pt(1)
            else:
                p = doc.add_paragraph()
                p.add_run(_xml_safe(line)).bold = line in bold
                if line in bold:
                    p.paragraph_format.space_before = Pt(5)
                    p.paragraph_format.keep_with_next = True

    properties = doc.core_properties  # the template names python-docx as the author
    properties.author = properties.last_modified_by = _xml_safe(document.name)
    properties.title = _xml_safe(f"{document.name} Resume".strip())
    properties.comments = ""
    properties.created = properties.modified = datetime.now()
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
