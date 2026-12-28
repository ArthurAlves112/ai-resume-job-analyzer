"""Resume versions, comparison and history.

Everything lives in the visitor's own session. To keep work between visits the
user downloads a JSON file and loads it again later; nothing is stored for them.
"""

from __future__ import annotations

import difflib
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

from resumeai import config
from resumeai.ats.analyzer import comparable_scores
from resumeai.errors import InvalidFileError, ResumeAIError
from resumeai.matching.engine import resume_skills
from resumeai.models import LayoutSignals
from resumeai.parsing.loader import build_resume
from resumeai.parsing.text import is_bullet, strip_bullet
from resumeai.pipeline import Analysis, run_analysis

_FORMAT = "resumeai-workspace"


@dataclass
class Version:
    label: str
    analysis: Analysis
    origin: str = "upload"  # upload | paste | sample | optimized
    created: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])


@dataclass
class Comparison:
    ats_before: float  # scored on the checks both versions share
    ats_after: float
    match_delta: float | None
    skills_added: list[str]
    skills_removed: list[str]
    checks: list[tuple[str, str, str]]  # label, status before, status after
    diff: list[tuple[str, str]]  # "+", "-" or " " and the line


class Workspace:
    def __init__(self) -> None:
        self.versions: list[Version] = []

    def add(self, label: str, analysis: Analysis, origin: str = "upload") -> Version:
        for existing in self.versions:
            same_job = (existing.analysis.job.text if existing.analysis.job else "") == (
                analysis.job.text if analysis.job else ""
            )
            if existing.analysis.resume.text == analysis.resume.text and same_job and existing.origin == origin:
                existing.analysis = analysis
                return existing
        taken = {v.label for v in self.versions}
        unique, n = label[:80], 2
        while unique in taken:
            unique, n = f"{label[:74]} ({n})", n + 1
        version = Version(unique, analysis, origin)
        self.versions = [*self.versions, version][-config.MAX_VERSIONS :]
        return version

    def remove(self, version_id: str) -> None:
        self.versions = [v for v in self.versions if v.id != version_id]

    def get(self, version_id: str) -> Version | None:
        return next((v for v in self.versions if v.id == version_id), None)

    def export_json(self) -> str:
        return json.dumps(
            {
                "format": _FORMAT, "schema": 1,
                "versions": [
                    {
                        "label": v.label, "origin": v.origin, "created": v.created,
                        "filename": v.analysis.resume.name, "text": v.analysis.resume.text,
                        "layout": asdict(v.analysis.resume.layout),
                        "job": v.analysis.job.text if v.analysis.job else "",
                    }
                    for v in self.versions
                ],
            },
            ensure_ascii=False, indent=1,
        )  # fmt: skip

    def import_json(self, data: bytes) -> int:
        """Load saved versions. Scores are recomputed, never trusted from the file."""
        if len(data) > config.MAX_WORKSPACE_BYTES:
            raise InvalidFileError("This workspace file is too large.")
        try:
            payload = json.loads(data.decode("utf-8"))
            if payload["format"] != _FORMAT:
                raise ValueError("wrong format")
            loaded = []
            for item in payload["versions"][: config.MAX_VERSIONS]:
                fields = LayoutSignals.__dataclass_fields__
                layout = LayoutSignals(**{k: v for k, v in item["layout"].items() if k in fields})
                resume = build_resume(str(item["filename"]), str(item["text"]), layout)
                analysis = run_analysis(resume, str(item["job"]) or None)
                created = datetime.fromisoformat(item["created"]).isoformat()
                loaded.append((str(item["label"]), analysis, str(item["origin"]), created))
        except ResumeAIError:
            raise
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError, RecursionError) as error:
            raise InvalidFileError("This is not a valid ResumeAI workspace file.") from error
        for label, analysis, origin, created in loaded:
            self.add(label, analysis, origin).created = created
        return len(loaded)


def _comparable_lines(analysis: Analysis) -> list[str]:
    """Lines without cosmetic differences such as bullet style or heading case."""
    lines = []
    for section in analysis.resume.sections:
        if section.title:
            lines.append(section.title.upper())
        lines += [f"• {strip_bullet(line)}" if is_bullet(line) else line for line in section.lines]
    return lines


def compare(before: Analysis, after: Analysis) -> Comparison:
    old_skills, new_skills = resume_skills(before.resume), resume_skills(after.resume)
    explicit_old = {s for s, e in old_skills.items() if not e.inferred_from}
    explicit_new = {s for s, e in new_skills.items() if not e.inferred_from}
    old_checks = {c.id: c for c in before.ats.checks}
    ats_before, ats_after = comparable_scores(before.ats, after.ats)
    same_job = before.job and after.job and before.job.text == after.job.text
    diff = [
        (line[0], line[2:])
        for line in difflib.ndiff(_comparable_lines(before), _comparable_lines(after))
        if line[0] in "+- " and line[2:].strip()
    ]
    return Comparison(
        ats_before=ats_before,
        ats_after=ats_after,
        match_delta=after.match.score - before.match.score if same_job and before.match and after.match else None,
        skills_added=sorted(explicit_new - explicit_old),
        skills_removed=sorted(explicit_old - explicit_new),
        checks=[
            (c.label, old_checks[c.id].status, c.status)
            for c in after.ats.checks if c.id in old_checks and old_checks[c.id].status != c.status
        ],
        diff=diff,
    )  # fmt: skip
