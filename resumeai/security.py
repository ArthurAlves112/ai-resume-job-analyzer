"""Everything that treats user input as untrusted."""

from __future__ import annotations

import io
import re
import zipfile

from resumeai import config
from resumeai.errors import InvalidFileError, InvalidInputError

ALLOWED_EXTENSIONS = ("pdf", "docx", "txt")


def validate_upload(filename: str, data: bytes) -> str:
    """Return the file kind after checking size, extension and actual content."""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        hint = " Save it as .docx first." if extension == "doc" else ""
        raise InvalidFileError(f"Only PDF, DOCX and TXT files are supported.{hint}")
    if not data:
        raise InvalidFileError("This file is empty.")
    if len(data) > config.MAX_UPLOAD_BYTES:
        limit = config.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise InvalidFileError(f"This file is larger than the {limit} MB limit.")

    if extension == "pdf" and b"%PDF-" not in data[:1024]:
        raise InvalidFileError("This file is named .pdf but is not a PDF document.")
    if extension == "docx":
        _validate_docx_archive(data)
    return extension


def _validate_docx_archive(data: bytes) -> None:
    """A .docx is a zip file, so guard against fakes and decompression bombs."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if "word/document.xml" not in {m.filename for m in members}:
                raise InvalidFileError("This file is named .docx but is not a Word document.")
            if sum(m.file_size for m in members) > config.MAX_DOCX_UNCOMPRESSED_BYTES:
                raise InvalidFileError("This Word document is too large once unpacked.")
    except zipfile.BadZipFile as error:
        raise InvalidFileError(
            "This Word document is corrupt or password-protected."
        ) from error


def validate_text(text: str, *, minimum_words: int, label: str) -> str:
    cleaned = text.replace("\x00", "").strip()
    words = len(cleaned.split())
    if not words:
        raise InvalidInputError(f"The {label} is empty.")
    if words < minimum_words:
        raise InvalidInputError(
            f"The {label} has only {words} words. Add at least {minimum_words} "
            "so the analysis has something to work with."
        )
    if len(cleaned) > config.MAX_TEXT_CHARS:
        raise InvalidInputError(
            f"The {label} is longer than {config.MAX_TEXT_CHARS:,} characters."
        )
    return cleaned


def safe_filename(name: str, fallback: str = "resume") -> str:
    """Reduce a user-supplied name to something safe to offer as a download."""
    stem = re.sub(r"[^\w\- ]+", "", name.rsplit(".", 1)[0]).strip()
    return re.sub(r"\s+", "_", stem)[:60] or fallback


def csv_cell(value: str) -> str:
    """Stop spreadsheet apps from executing text that looks like a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
