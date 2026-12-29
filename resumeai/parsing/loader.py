"""Entry points: turn an upload or pasted text into a ParsedResume."""

from __future__ import annotations

from resumeai import config
from resumeai.errors import InvalidFileError
from resumeai.models import LayoutSignals, ParsedResume
from resumeai.parsing.docx import parse_docx
from resumeai.parsing.pdf import parse_pdf
from resumeai.parsing.sections import split_sections
from resumeai.parsing.text import extract_contact, join_wrapped_bullets, normalize
from resumeai.security import validate_text, validate_upload


def extract_text(filename: str, data: bytes) -> tuple[str, LayoutSignals]:
    """Validate and read any supported file (used for job descriptions too)."""
    kind = validate_upload(filename, data)
    if kind == "pdf":
        text, layout = parse_pdf(data)
    elif kind == "docx":
        text, layout = parse_docx(data)
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
        if text.count("\x00") > 2:
            raise InvalidFileError("This .txt file does not contain readable text.")
        layout = LayoutSignals()
    return normalize(text), layout


def build_resume(name: str, text: str, layout: LayoutSignals | None = None) -> ParsedResume:
    layout = layout or LayoutSignals()
    text = validate_text(
        normalize(text), minimum_words=config.MIN_RESUME_WORDS, label="resume"
    )
    lines = join_wrapped_bullets(text.split("\n"))
    text = "\n".join(line.strip() for line in lines)
    return ParsedResume(
        name=name,
        text=text,
        sections=split_sections(lines),
        contact=extract_contact(text, layout.header_footer_text),
        layout=layout,
    )


def load_resume(filename: str, data: bytes) -> ParsedResume:
    text, layout = extract_text(filename, data)
    return build_resume(filename, text, layout)
