"""Word document extraction, including the parts many parsers skip."""

from __future__ import annotations

import io
from collections.abc import Iterator

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from resumeai.errors import InvalidFileError, NoTextError
from resumeai.models import LayoutSignals

_TEXT_BOX = qn("w:txbxContent")
_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


def _is_list_item(paragraph: Paragraph) -> bool:
    if paragraph._p.pPr is not None and paragraph._p.pPr.numPr is not None:
        return True
    style = paragraph.style
    return bool(style is not None and (style.name or "").startswith("List"))


def _paragraph_text(paragraph: Paragraph) -> str:
    text = paragraph.text.strip()
    return f"• {text}" if text and _is_list_item(paragraph) else text


def _blocks(document) -> Iterator[Paragraph | Table]:
    yield from document.iter_inner_content()


def _table_lines(table: Table) -> list[str]:
    lines: list[str] = []
    seen: set[int] = set()
    for row in table.rows:
        for cell in row.cells:
            if id(cell._tc) in seen:  # merged cells repeat
                continue
            seen.add(id(cell._tc))
            for block in cell.iter_inner_content():
                if isinstance(block, Table):
                    lines.extend(_table_lines(block))
                else:
                    lines.append(_paragraph_text(block))
    return lines


def parse_docx(data: bytes) -> tuple[str, LayoutSignals]:
    try:
        document = Document(io.BytesIO(data))
        signals = LayoutSignals(file_type="docx")
        lines: list[str] = []
        for block in _blocks(document):
            if isinstance(block, Table):
                signals.tables += 1
                lines.extend(_table_lines(block))
            else:
                lines.append(_paragraph_text(block))

        body = document.element.body
        # Word stores each text box twice (modern + legacy copy); count it once.
        for box in body.iter(_TEXT_BOX):
            if any(a.tag == _FALLBACK for a in box.iterancestors()):
                continue
            signals.text_boxes += 1
            for p in box.iter(qn("w:p")):
                lines.append("".join(t.text or "" for t in p.iter(qn("w:t"))))
        signals.images = sum(1 for _ in body.iter(qn("a:blip")))
        signals.multi_column = any(
            int(cols.get(qn("w:num"), "1") or 1) > 1 for cols in body.iter(qn("w:cols"))
        )

        edges: list[str] = []
        for section in document.sections:
            for part in (section.header, section.footer):
                if not part.is_linked_to_previous:
                    edges.extend(p.text.strip() for p in part.paragraphs if p.text.strip())
        signals.header_footer_text = "\n".join(dict.fromkeys(edges))

        sizes, fonts = [], set()
        for paragraph in document.paragraphs:
            for run in paragraph.runs:
                if run.text.strip():
                    if run.font.size:
                        sizes.append(run.font.size.pt)
                    if run.font.name:
                        fonts.add(run.font.name)
        signals.min_font_size = min(sizes) if sizes else None
        signals.font_families = len(fonts) or None
    except Exception as error:  # python-docx/lxml raise many types on malformed files
        raise InvalidFileError(
            "This Word document could not be read. Try re-saving it as .docx."
        ) from error

    text = "\n".join(lines)
    if len(text.split()) < 10:
        raise NoTextError("This Word document contains almost no readable text.")
    return text, signals
