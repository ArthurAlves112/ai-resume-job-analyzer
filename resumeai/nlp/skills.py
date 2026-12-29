"""Skill extraction from a curated taxonomy, with context rules for ambiguous names."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_DATA = Path(__file__).parent.parent / "data" / "skills.json"
_LEFT = r"(?<![\w+#.@/-])"
_LEFT_SLASH_OK = r"(?<![\w+#.@-])"
_RIGHT = r"(?![\w+#]|\.\w|@)"
# Ambiguous one-word names must sit in a list, or follow a word such as "using".
_LIST_LEFT = r"(?:(?<=[,;|/(•:·])\s*|(?<=\b(?:in|or)\s)|(?<=\b(?:and)\s)|(?<=\b(?:with)\s)|(?<=\b(?:using)\s)|^\s*(?:[•*-]\s*)?)"
_LIST_RIGHT = r"(?=\s*(?:[,;|/)•·]|$|\.\s|\.$|\band\b|\bor\b|\bprogramming\b|\bdevelopers?\b))"


def _phrase(alias: str) -> str:
    """Escape an alias, letting spaces and hyphens match each other."""
    return r"[\s-]+".join(re.escape(part) for part in re.split(r"[\s-]+", alias) if part)


@lru_cache(maxsize=1)
def _taxonomy() -> tuple[dict[str, str], dict[str, tuple[re.Pattern[str], ...]], dict[str, list[str]]]:
    raw = json.loads(_DATA.read_text(encoding="utf-8"))
    categories: dict[str, str] = {}
    patterns: dict[str, tuple[re.Pattern[str], ...]] = {}
    for category, skills in raw["skills"].items():
        for skill, aliases in skills.items():
            categories[skill] = category
            names = aliases[1:] if aliases[:1] == ["!"] else [skill, *aliases]
            loose = [_phrase(n) for n in names if n[0] not in "=~"]
            exact = [_phrase(n[1:]) for n in names if n[0] == "="]
            listed = [re.escape(n[1:]) for n in names if n[0] == "~"]
            compiled = []
            if loose:
                left = _LEFT_SLASH_OK if not skill.startswith(".") else r"(?<!\w)"
                compiled.append(re.compile(f"{left}(?:{'|'.join(loose)}){_RIGHT}", re.I))
            if exact:
                compiled.append(re.compile(f"{_LEFT_SLASH_OK}(?:{'|'.join(exact)}){_RIGHT}"))
            if listed:
                compiled.append(
                    re.compile(f"{_LIST_LEFT}(?:{'|'.join(listed)}){_LIST_RIGHT}", re.M)
                )
            patterns[skill] = tuple(compiled)
    return categories, patterns, raw["implies"]


def all_skills() -> list[str]:
    return sorted(_taxonomy()[0])


def category_of(skill: str) -> str:
    return _taxonomy()[0].get(skill, "Other")


def extract_skills(text: str) -> list[str]:
    """Skills explicitly named in the text, in order of first appearance."""
    found = []
    for skill, patterns in _taxonomy()[1].items():
        starts = [m.start() for p in patterns if (m := p.search(text))]
        if starts:
            found.append((min(starts), skill))
    return [skill for _, skill in sorted(found)]


def inferred_skills(explicit: list[str]) -> dict[str, str]:
    """Skills reasonably implied by explicit ones: {'SQL': 'PostgreSQL'}."""
    implies = _taxonomy()[2]
    known = set(explicit)
    result: dict[str, str] = {}
    queue = [(skill, skill) for skill in explicit]
    while queue:
        skill, source = queue.pop(0)
        for implied in implies.get(skill, []):
            if implied not in known:
                known.add(implied)
                result[implied] = source
                queue.append((implied, source))
    return result


def are_alternatives(text: str, skills: list[str]) -> bool:
    """True when the text offers a choice, as in 'PyTorch, Keras or TensorFlow'."""
    spans = [m.span() for s in skills for p in _taxonomy()[1][s] if (m := p.search(text))]
    if len(spans) < 2:
        return False
    middle = text[min(end for _, end in spans) : max(start for start, _ in spans)]
    return re.search(r"\bor\b", middle) is not None and not re.search(r"\band\b", middle)
