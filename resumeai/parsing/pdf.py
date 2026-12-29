"""Layout-aware PDF extraction.

pdfplumber gives the position of every word. That lets us detect side-by-side
columns and rebuild the order a person would read them in, instead of the
left-to-right interleaving that simple extractors produce.
"""

from __future__ import annotations

import io
import logging
import re
from collections import Counter

import pdfplumber
from pypdf import PdfReader

from resumeai import config
from resumeai.errors import InvalidFileError, NoTextError
from resumeai.models import LayoutSignals
from resumeai.parsing.text import BULLET_CHARS, is_bullet

logging.getLogger("pdfminer").setLevel(logging.ERROR)
logging.getLogger("pypdf").setLevel(logging.ERROR)

_MIN_GUTTER = 12.0
_UNMAPPED = re.compile(r"^\s*(?:\(cid:\d+\)\s*)+")
_DATE_OR_PLACE = re.compile(r"\b(?:19|20)\d\d\b|\bpresent\b|, [A-Z]{2}$|\bremote\b", re.I)


def _group_lines(words: list[dict]) -> list[list[dict]]:
    lines: list[list[dict]] = []
    for word in sorted(words, key=lambda w: ((w["top"] + w["bottom"]) / 2, w["x0"])):
        middle = (word["top"] + word["bottom"]) / 2
        if lines and lines[-1][0]["top"] <= middle <= lines[-1][0]["bottom"]:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def find_gutter(lines: list[list[dict]], width: float) -> float | None:
    """Find the x position of a vertical gap separating two real text columns.

    Right-aligned dates also leave a gap. A real column differs in two ways: its
    lines share a left edge, and most of them are not dates or places.
    """
    total_words = sum(len(line) for line in lines)
    if len(lines) < 8 or total_words < 40:
        return None
    best: tuple[int, float] | None = None
    x = width * 0.22
    while x < width * 0.78:
        half = _MIN_GUTTER / 2
        both = crossing = left_words = right_words = right_lines = date_like = 0
        starts: Counter[int] = Counter()
        for line in lines:
            left = [w for w in line if w["x1"] <= x - half]
            right = [w for w in line if w["x0"] >= x + half]
            if len(left) + len(right) < len(line) or _flows_across(left, right):
                crossing += 1
                continue
            left_words += len(left)
            right_words += len(right)
            both += bool(left and right)
            if right:
                right_lines += 1
                starts[round(right[0]["x0"] / 4)] += 1
                date_like += bool(_DATE_OR_PLACE.search(" ".join(w["text"] for w in right)))
        smaller = min(left_words, right_words)
        if (
            both >= max(4, 0.25 * len(lines))
            and crossing <= 0.35 * len(lines)
            and smaller >= 0.12 * total_words
            and starts.most_common(1)[0][1] >= 0.4 * right_lines
            and date_like <= 0.5 * right_lines
            and (best is None or both - crossing > best[0])
        ):
            best = (both - crossing, x)
        x += 4
    return best[1] if best else None


def _flows_across(left: list[dict], right: list[dict]) -> bool:
    return bool(left and right) and right[0]["x0"] - left[-1]["x1"] < _MIN_GUTTER


def _ordered_lines(lines: list[list[dict]], gutter: float | None) -> list[list[dict]]:
    if gutter is None:
        return lines
    ordered: list[list[dict]] = []
    left_block: list[list[dict]] = []
    right_block: list[list[dict]] = []

    def flush() -> None:
        ordered.extend(left_block + right_block)
        left_block.clear()
        right_block.clear()

    for line in lines:
        left = [w for w in line if w["x1"] <= gutter]
        right = [w for w in line if w["x0"] >= gutter]
        if len(left) + len(right) < len(line) or _flows_across(left, right):
            flush()
            ordered.append(line)
            continue
        if left:
            left_block.append(left)
        if right:
            right_block.append(right)
    flush()
    return ordered


def _to_text(lines: list[list[dict]]) -> list[str]:
    """Convert positioned lines to text, re-joining bullets that wrapped."""
    out: list[str] = []
    bullet_x: float | None = None
    previous: list[dict] | None = None
    for line in lines:
        # "(cid:127)" is a glyph with no text mapping; opening a line, it is a bullet.
        text = _UNMAPPED.sub("• ", " ".join(w["text"] for w in line), count=1)
        text = re.sub(r"\(cid:\d+\)", "", text)
        x0 = line[0]["x0"]
        if is_bullet(text) or text.strip() in BULLET_CHARS:
            bullet_x = x0
            out.append(text)
        else:
            height = line[0]["bottom"] - line[0]["top"]
            close = previous is not None and 0 <= line[0]["top"] - previous[0]["bottom"] < height * 0.9
            if out and bullet_x is not None and close and x0 > bullet_x + 3:
                out[-1] += " " + text
            else:
                bullet_x = None
                gap = previous is not None and line[0]["top"] - previous[0]["bottom"] > height * 0.9
                if gap:
                    out.append("")
                out.append(text)
        previous = line
    return out


def parse_pdf(data: bytes) -> tuple[str, LayoutSignals]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise InvalidFileError(
                "This PDF is password-protected. Remove the password and try again."
            )
        page_count = len(reader.pages)
    except InvalidFileError:
        raise
    except Exception as error:  # pypdf raises many types on malformed files
        raise InvalidFileError(
            "This PDF could not be opened. It may be corrupt; try exporting it again."
        ) from error
    if page_count > config.MAX_PAGES:
        raise InvalidFileError(f"This PDF has {page_count} pages; the limit is {config.MAX_PAGES}.")

    signals = LayoutSignals(file_type="pdf", pages=page_count)
    text_lines: list[str] = []
    sizes: Counter[float] = Counter()
    fonts: set[str] = set()
    try:
        with pdfplumber.open(io.BytesIO(data)) as document:
            for page in document.pages:
                page = page.dedupe_chars()
                words = page.extract_words(
                    x_tolerance_ratio=0.18, extra_attrs=["fontname", "size"]
                )
                lines = _group_lines(words)
                gutter = find_gutter(lines, float(page.width))
                signals.multi_column |= gutter is not None
                signals.images += sum(
                    1 for i in page.images if i["width"] > 24 and i["height"] > 24
                )
                signals.tables += sum(
                    1
                    for t in page.find_tables()
                    if len(t.rows) >= 2 and max(len(r.cells) for r in t.rows) >= 2
                )
                for word in words:
                    sizes[round(word["size"] * 2) / 2] += len(word["text"])
                    fonts.add(word["fontname"].split("+")[-1].split("-")[0].split(",")[0])
                text_lines.extend(_to_text(_ordered_lines(lines, gutter)))
    except Exception as error:
        raise InvalidFileError(
            "This PDF opened but its contents could not be read. Try exporting it again."
        ) from error

    text = "\n".join(text_lines)
    if len(text.split()) < 10:
        raise NoTextError(
            "No selectable text was found. This looks like a scanned image, which many "
            "ATS parsers cannot read either. Export a text-based PDF, or upload a DOCX."
        )
    # Ignore sizes covering under 3% of the text, such as footnote markers.
    common = [size for size, n in sizes.items() if n >= 0.03 * sum(sizes.values())]
    signals.min_font_size = min(common) if common else None
    signals.font_families = len(fonts)
    return text, signals


def naive_text(data: bytes) -> str:
    """What a simple, layout-unaware extractor sees. Used for the preview only."""
    try:
        return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return ""
