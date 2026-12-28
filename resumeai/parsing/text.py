"""Text clean-up and small pattern matchers shared by the parsers."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from resumeai.models import Contact

BULLET_CHARS = "•▪●◦‣■□◆➢➤✓✔·∙\uf0b7\uf0a7"
_BULLET = re.compile(rf"^\s*(?:[{BULLET_CHARS}]\s*|[-–—*]\s+|o\s+(?=[A-Z]))")
_REPLACEMENTS = str.maketrans(
    {
        "\u00a0": " ", "\u200b": "", "\ufeff": "", "\u00ad": "", "\u2011": "-",
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff", "\ufb03": "ffi", "\ufb04": "ffl",
    }
)  # fmt: skip

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_POINT = rf"(?:{_MONTH},?\s+(?:19|20)\d\d|(?:0?[1-9]|1[0-2])/(?:19|20)\d\d|(?:19|20)\d\d)"
DATE_RANGE = re.compile(
    rf"\b({_POINT})\s*(?:-|–|—|to|until)\s*({_POINT}|present|current|now|today)\b",
    re.IGNORECASE,
)
SINGLE_DATE = re.compile(rf"\b{_POINT}\b", re.IGNORECASE)

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w/(])\+?(?:\(\d{1,4}\)[ .-]?|\d[ .-]{0,2}){6,15}\d(?!\w)")
LINKEDIN = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[\w%-]+/?", re.I)
GITHUB = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+/?", re.I)
WEBSITE = re.compile(r"(?:https?://|www\.)[^\s|,;)]+", re.I)
LOCATION = re.compile(
    r"\b([A-Z][a-zA-Z.'-]+(?: [A-Z][a-zA-Z.'-]+){0,2}, (?:[A-Z]{2}\b|[A-Z][a-z]+(?: [A-Z][a-z]+)?))"
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_REPLACEMENTS)
    text = re.sub(r"[\t\f\v]+", " ", text.replace("\r\n", "\n").replace("\r", "\n"))
    # Keep leading spaces: they reveal wrapped bullets in pasted text.
    lines = [re.sub(r"(?<=\S) {2,}", " ", line.rstrip()) for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")


def is_bullet(line: str) -> bool:
    return bool(_BULLET.match(line))


def strip_bullet(line: str) -> str:
    return _BULLET.sub("", line, count=1).strip()


def join_wrapped_bullets(lines: list[str]) -> list[str]:
    """Merge continuation lines into the bullet above them."""
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        previous = out[-1] if out else ""
        continues = (
            bool(stripped)
            and is_bullet(previous)
            and not is_bullet(line)
            and (line.startswith("  ") or stripped[0].islower())
        )
        if continues:
            out[-1] = f"{previous.rstrip()} {stripped}"
        else:
            out.append(line)
    return out


def _parse_point(value: str, today: date) -> int:
    """Convert a date such as 'Mar 2021' to a month index (year * 12 + month)."""
    value = value.lower().strip()
    if value in {"present", "current", "now", "today"}:
        return today.year * 12 + today.month
    year = int(re.search(r"(?:19|20)\d\d", value).group())  # type: ignore[union-attr]
    month = 1
    if value[:3] in _MONTHS:
        month = _MONTHS.index(value[:3]) + 1
    elif match := re.match(r"(\d{1,2})/", value):
        month = int(match.group(1))
    return year * 12 + month


def years_of_experience(text: str, today: date | None = None) -> float | None:
    """Total time covered by date ranges, counting overlapping jobs only once."""
    today = today or date.today()
    spans = []
    for match in DATE_RANGE.finditer(text):
        start, end = (_parse_point(g, today) for g in match.groups())
        # Year-only ranges ("2019 - 2021") are treated as start-to-start: 2 years.
        if start <= end:
            spans.append((start, max(end, start + 1)))
    if not spans:
        return None
    months, reach = 0, 0
    for start, end in sorted(spans):
        months += max(0, end - max(start, reach))
        reach = max(reach, end)
    return round(months / 12, 1)


def extract_contact(text: str, extra: str = "") -> Contact:
    """Read contact details from the top of the resume (plus header/footer text)."""
    top = "\n".join(text.split("\n")[:12])
    pool = f"{extra}\n{text}"

    def first(pattern: re.Pattern[str], source: str) -> str:
        match = pattern.search(source)
        return match.group().strip().rstrip("/.,") if match else ""

    name = ""
    for line in f"{extra}\n{top}".split("\n")[:8]:
        candidate = re.split(r"[|•,]|\s{3,}", line.strip())[0].strip()
        words = candidate.split()
        if (
            2 <= len(words) <= 5
            and not re.search(r"[\d@:/]", candidate)
            and all(w[0].isupper() or w.lower() in {"de", "da", "van", "von", "bin", "al"} for w in words)
            and not re.search(r"\b(resume|curriculum|summary|profile|objective)\b", candidate, re.I)
        ):
            name = candidate.title() if candidate.isupper() else candidate
            break

    phone = ""
    # Sidebar layouts can push contact details further down, so fall back to the full text.
    for match in [*PHONE.finditer(f"{extra}\n{top}"), *PHONE.finditer(text)]:
        digits = len(re.sub(r"\D", "", match.group()))
        if 9 <= digits <= 15 and not DATE_RANGE.search(match.group()):
            phone = match.group().strip()
            break

    websites = [
        w.rstrip("/.")
        for w in WEBSITE.findall(f"{extra}\n{top}")
        if "linkedin.com" not in w.lower() and "github.com" not in w.lower()
    ]
    location = LOCATION.search("\n".join(top.split("\n")[1:6]))
    return Contact(
        name=name,
        email=first(EMAIL, pool),
        phone=phone,
        linkedin=first(LINKEDIN, pool),
        github=first(GITHUB, pool),
        website=websites[0] if websites else "",
        location=location.group(1) if location else "",
    )
