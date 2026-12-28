"""A safety net: a rewrite may rephrase, but it may never add a fact.

Every automatic edit passes through ``violations`` and is discarded if it
introduces a number, a skill, a proper noun or any content word that is neither
in the original text nor on the short list of neutral words rewriting may use.
"""

from __future__ import annotations

import re

from resumeai.nlp.language import ACTION_NOUNS, STOPWORDS, past_tense
from resumeai.nlp.skills import extract_skills

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
# Deliberately modest verbs. "Led", "Built" or "Increased" would be claims.
NEUTRAL_WORDS = frozenset(
    "supported contributed daily weekly monthly use used using because many now".split()
)


def _stem(word: str) -> str:
    return re.sub(r"(?:ied|ies|ing|ed|es|s|e|y)$", "", word)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+(?:[-'][a-z]+)*", text.lower()) if w not in STOPWORDS}


def violations(original: str, rewrite: str) -> list[str]:
    """Reasons the rewrite is not a faithful rephrasing. Empty means it is safe."""
    problems = []
    new_numbers = set(_NUMBER.findall(rewrite)) - set(_NUMBER.findall(original))
    if new_numbers:
        problems.append(f"new number: {', '.join(sorted(new_numbers))}")
    new_skills = set(extract_skills(rewrite)) - set(extract_skills(original))
    if new_skills:
        problems.append(f"new skill: {', '.join(sorted(new_skills))}")
    source = _words(original)
    # Map each "-ing" word to its past tense so "building" licenses "built".
    allowed = {_stem(w) for w in source | {past_tense(w) or w for w in source}}
    allowed |= {_stem(verb) for noun, verb in ACTION_NOUNS.items() if noun in source}
    new_words = {
        w for w in _words(rewrite)
        if w not in NEUTRAL_WORDS and _stem(w) not in allowed and w not in source
    }  # fmt: skip
    if new_words:
        problems.append(f"new wording: {', '.join(sorted(new_words))}")
    lost = set(_NUMBER.findall(original)) - set(_NUMBER.findall(rewrite))
    if lost:
        problems.append(f"lost number: {', '.join(sorted(lost))}")
    return problems
