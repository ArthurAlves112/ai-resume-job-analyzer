"""Suggest roles whose typical skills overlap with the resume."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from resumeai.matching.engine import resume_skills
from resumeai.models import ParsedResume

_DATA = Path(__file__).parent / "data" / "careers.json"
_CORE, _EXTRA = 0.75, 0.25


@dataclass
class CareerMatch:
    role: str
    about: str
    overlap: float  # 0..100
    have: list[str]
    next_skills: list[str]


@lru_cache(maxsize=1)
def role_profiles() -> dict[str, dict]:
    return json.loads(_DATA.read_text(encoding="utf-8"))["roles"]


def suggest_careers(resume: ParsedResume, limit: int = 8) -> list[CareerMatch]:
    evidence = resume_skills(resume)

    def credit(skill: str) -> float:
        found = evidence.get(skill)
        return 0.0 if found is None else 0.7 if found.inferred_from else 1.0

    results = []
    for role, profile in role_profiles().items():
        core, extra = profile["core"], profile["extra"]
        # Three relevant extras are enough: nobody has every tool on the list.
        extra_share = min(1.0, sum(map(credit, extra)) / min(3, len(extra)))
        overlap = 100 * (_CORE * sum(map(credit, core)) / len(core) + _EXTRA * extra_share)
        results.append(
            CareerMatch(
                role, profile["about"], overlap,
                [s for s in [*core, *extra] if s in evidence],
                [s for s in core if s not in evidence][:4] or [s for s in extra if s not in evidence][:3],
            )
        )  # fmt: skip
    results.sort(key=lambda r: -r.overlap)
    return [r for r in results if r.overlap >= 15][:limit]
