"""Plain data structures passed between the layers.

Nothing here imports Streamlit, so the whole engine can be tested, scripted or
put behind an API without the UI.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Status = Literal["pass", "warn", "fail"]


@dataclass
class LayoutSignals:
    """Formatting facts measured from the original file."""

    file_type: str = "text"  # pdf | docx | text
    pages: int | None = None
    multi_column: bool = False
    tables: int = 0
    images: int = 0
    text_boxes: int = 0
    header_footer_text: str = ""
    min_font_size: float | None = None
    font_families: int | None = None

    @property
    def measurable(self) -> bool:
        """Pasted text has no layout, so layout checks must be skipped, not passed."""
        return self.file_type in {"pdf", "docx"}


@dataclass
class Contact:
    name: str = ""
    email: str = ""
    phone: str = ""
    linkedin: str = ""
    github: str = ""
    website: str = ""
    location: str = ""


@dataclass
class Entry:
    """One job, project or degree: its heading lines and the points beneath it."""

    heading: list[str] = field(default_factory=list)
    bullets: list[str] = field(default_factory=list)


@dataclass
class Section:
    kind: str
    title: str
    lines: list[str] = field(default_factory=list)
    standard_heading: bool = True

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass
class ParsedResume:
    name: str
    text: str
    sections: list[Section]
    contact: Contact
    layout: LayoutSignals

    def section(self, kind: str) -> Section | None:
        return next((s for s in self.sections if s.kind == kind), None)

    def has(self, kind: str) -> bool:
        return any(s.kind == kind and s.text.strip() for s in self.sections)

    @property
    def word_count(self) -> int:
        return len(self.text.split())


@dataclass
class Check:
    """One line of the ATS rubric."""

    id: str
    label: str
    category: str
    status: Status
    earned: float
    possible: float
    detail: str
    fix: str = ""
    evidence: list[str] = field(default_factory=list)


@dataclass
class ATSReport:
    checks: list[Check]
    skipped: list[str]

    @property
    def score(self) -> float:
        possible = sum(c.possible for c in self.checks)
        return 100 * sum(c.earned for c in self.checks) / possible if possible else 0.0

    def categories(self) -> dict[str, tuple[float, float]]:
        out: dict[str, tuple[float, float]] = {}
        for c in self.checks:
            earned, possible = out.get(c.category, (0.0, 0.0))
            out[c.category] = (earned + c.earned, possible + c.possible)
        return out

    def issues(self) -> list[Check]:
        """Everything that lost points, largest loss first."""
        return sorted(
            (c for c in self.checks if c.status != "pass"),
            key=lambda c: c.earned - c.possible,
        )


@dataclass
class SkillEvidence:
    skill: str
    category: str
    demonstrated: bool = False  # appears in experience or projects
    listed: bool = False  # appears in a skills section
    inferred_from: str = ""  # e.g. SQL inferred from PostgreSQL


@dataclass
class Requirement:
    text: str
    priority: Literal["required", "preferred"]
    skills: list[str] = field(default_factory=list)
    any_of: bool = False  # "PyTorch or TensorFlow": one is enough


@dataclass
class JobProfile:
    title: str
    text: str
    requirements: list[Requirement]
    responsibilities: list[str]
    required_skills: list[str]
    preferred_skills: list[str]
    keywords: list[str]
    min_years: float | None = None
    degree: str = ""
    certifications: list[str] = field(default_factory=list)


@dataclass
class RequirementMatch:
    requirement: Requirement
    status: Literal["strong", "partial", "missing"]
    similarity: float
    evidence: str
    reason: str


@dataclass
class ScoreComponent:
    label: str
    score: float  # 0..1
    weight: float  # after redistribution; all components sum to 1
    explanation: str


@dataclass
class MatchReport:
    score: float
    components: list[ScoreComponent]
    matched_skills: list[SkillEvidence]
    missing_required: list[str]
    missing_preferred: list[str]
    matched_keywords: list[str]
    missing_keywords: list[str]
    requirements: list[RequirementMatch]
    top_evidence: list[tuple[str, float, str]]
    qualification_gaps: list[str]
    recommendations: list[str]
    years_detected: float | None
    backend: str


@dataclass
class BulletReview:
    original: str
    rewrite: str  # equals original when no safe rewrite exists
    section: str
    changes: list[str] = field(default_factory=list)
    prompts: list[str] = field(default_factory=list)  # questions only the user can answer
    verb_ideas: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return self.rewrite != self.original


def to_dict(obj: Any) -> dict[str, Any]:
    return asdict(obj)
