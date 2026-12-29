"""Split resume text into sections, and sections into entries and bullets."""

from __future__ import annotations

import re

from resumeai.models import Entry, Section
from resumeai.parsing.text import DATE_RANGE, SINGLE_DATE, is_bullet, strip_bullet

# The first few aliases of each kind are the conventional ones; headings listed in
# CREATIVE are understood here but flagged, because simpler parsers may miss them.
HEADINGS: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary", "professional summary", "profile", "objective", "career objective",
        "career summary", "executive summary", "professional profile", "about", "about me",
        "summary of qualifications", "personal statement", "career profile",
    ),
    "experience": (
        "experience", "work experience", "professional experience", "employment",
        "employment history", "work history", "relevant experience", "internships",
        "internship experience", "career history", "research experience",
        "teaching experience", "leadership experience", "experience and leadership",
        "where i've worked", "my journey", "career journey",
    ),
    "education": (
        "education", "academic background", "education and training", "academics",
        "educational background", "academic history", "relevant coursework", "coursework",
        "education and certifications", "what i've studied",
    ),
    "skills": (
        "skills", "technical skills", "core competencies", "key skills", "core skills",
        "skills and tools", "technologies", "technical proficiencies", "areas of expertise",
        "skills and interests", "skills and abilities", "tools and technologies",
        "professional skills", "competencies", "expertise", "skills summary",
        "additional skills", "my toolbox", "what i know", "superpowers",
    ),
    "projects": (
        "projects", "personal projects", "academic projects", "selected projects",
        "key projects", "portfolio", "technical projects", "project experience",
        "relevant projects", "things i've built",
    ),
    "certifications": (
        "certifications", "certificates", "licenses", "licenses and certifications",
        "certifications and licenses", "professional certifications", "training",
        "certifications and training", "professional development",
    ),
    "awards": ("awards", "honors", "honors and awards", "awards and honors", "achievements",
               "accomplishments", "key achievements"),
    "volunteer": ("volunteer", "volunteering", "volunteer experience", "community service",
                  "community involvement", "extracurricular activities", "activities",
                  "leadership", "leadership and activities"),
    "publications": ("publications", "research", "presentations",
                     "publications and presentations"),
    "languages": ("languages",),
    "interests": ("interests", "hobbies", "hobbies and interests"),
    "references": ("references",),
    "contact": ("contact", "contact information", "contact details", "contact info", "contact me"),
}  # fmt: skip
CREATIVE = {
    "where i've worked", "my journey", "career journey", "what i've studied", "my toolbox",
    "what i know", "superpowers", "things i've built",
}  # fmt: skip
_LOOKUP = {alias: kind for kind, aliases in HEADINGS.items() for alias in aliases}
_INLINE_KINDS = {"summary", "skills", "education", "experience", "projects", "certifications"}


def _heading_key(line: str) -> str:
    text = line.strip().strip("#*_=~|-–—•: ").lower().replace("&", "and").replace("/", " and ")
    if re.fullmatch(r"(?:\w ){3,}\w", text):  # letter-spaced: "S K I L L S"
        text = text.replace(" ", "")
    return re.sub(r"\s+", " ", text)


def heading_kind(line: str) -> tuple[str, bool] | None:
    """Return (kind, is_conventional) when the line is a section heading."""
    if len(line.split()) > 6 and not re.fullmatch(r"\s*(?:\w ){3,}\w\s*:?", line):
        return None
    key = _heading_key(line)
    if key in _LOOKUP:
        return _LOOKUP[key], key not in CREATIVE
    return None


def split_sections(lines: list[str]) -> list[Section]:
    sections = [Section(kind="header", title="")]
    for line in lines:
        if not line.strip():
            continue
        current = sections[-1]
        found = heading_kind(line)
        # "Languages: ..." or a bullet inside Skills is content rather than a heading.
        nested = current.kind == "skills" and (
            is_bullet(line) or (_heading_key(line) in {"languages", "technologies", "expertise"}
            and not line.strip().isupper())
        )
        if found and not nested:
            sections.append(Section(found[0], line.strip().strip("#*: "), [], found[1]))
            continue
        inline = re.match(r"^\s*([A-Za-z &]{4,30}):\s+(\S.*)$", line)
        if inline and current.kind != "skills":
            found = heading_kind(inline.group(1))
            if found and found[0] in _INLINE_KINDS and found[0] != current.kind:
                sections.append(Section(found[0], inline.group(1).strip(), [inline.group(2)], found[1]))
                continue
        current.lines.append(line.strip())
    return [s for s in sections if s.lines or s.title]


def split_entries(section: Section) -> list[Entry]:
    """Group a section into entries: heading lines followed by their bullets."""
    entries: list[Entry] = []
    for line in section.lines:
        if is_bullet(line):
            if not entries:
                entries.append(Entry())
            entries[-1].bullets.append(strip_bullet(line))
            continue
        is_prose = len(line.split()) > 14 and not DATE_RANGE.search(line)
        if is_prose:
            if not entries:
                entries.append(Entry())
            entries[-1].bullets.append(line)
        elif not entries or entries[-1].bullets:
            entries.append(Entry(heading=[line]))
        else:
            entries[-1].heading.append(line)
    return entries


def achievement_lines(sections: list[Section]) -> list[tuple[str, str]]:
    """Every (section kind, bullet) describing something the person did."""
    return [
        (s.kind, bullet)
        for s in sections
        if s.kind in {"experience", "projects", "volunteer"}
        for entry in split_entries(s)
        for bullet in entry.bullets
        if len(bullet.split()) >= 2
    ]


def has_dates(section: Section) -> bool:
    return bool(SINGLE_DATE.search(section.text))
