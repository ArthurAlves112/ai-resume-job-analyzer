"""Rewrite weak statements without changing what they claim.

Rules are transparent on purpose. "Helped build X" becomes "Contributed to
building X", never "Built X", because the second would overstate the person's
role. Stronger verbs are offered as ideas the user must choose themselves.
"""

from __future__ import annotations

import re
from collections import Counter

from resumeai.models import BulletReview, JobProfile, ParsedResume
from resumeai.nlp.language import (
    ACTION_NOUNS,
    METRIC,
    STRONG_VERBS,
    VAGUE_TERMS,
    WEAK_PHRASES,
    WORDY,
    contains_phrase,
    opening_verb,
    past_tense,
    starts_strong,
)  # fmt: skip
from resumeai.nlp.skills import extract_skills
from resumeai.optimize.fact_guard import violations
from resumeai.parsing.sections import achievement_lines

_ADVERB = r"(?:(?:directly|solely|jointly|mainly|primarily|also)\s+)?"
_DUTY = re.compile(
    rf"^(?:i\s+)?(?:was\s+|were\s+|am\s+|been\s+)?{_ADVERB}"
    r"(?:responsible for|in charge of|tasked with|charged with|accountable for|(?:my\s+)?(?:duties|responsibilities|tasks) (?:included|include|were|involved))\s+",
    re.I,
)
_HELP_VERB = re.compile(r"^(?:i\s+)?(?:helped|assisted)\s+(?:to\s+)?(?!with\b|in\b|the\b|a\b|an\b|by\b)([a-z]+)\s+", re.I)
_SHARED = re.compile(
    r"^(?:i\s+)?(?:was\s+)?(helped with|helped in|helped out with|assisted with|assisted in|worked on|worked with"
    r"|participated in|took part in|involved in|was involved in)\s+",
    re.I,
)
_IDEAS = (
    (r"\b(?:sql|data|analy\w+|report\w*|metric\w*|forecast\w*|survey\w*|research)\b", "Analyzed"),
    (r"\b(?:app|application|website|software|model\w*|system|tool|api|dashboard\w*|pipeline\w*|code|feature\w*|project\w*|assignment\w*)\b", "Built"),
    (r"\b(?:team|staff|hires?|interns?|event\w*|schedul\w+|volunteer\w*)\b", "Led"),
    (r"\b(?:process\w*|workflow\w*|efficien\w+|cost\w*|performance|migrat\w+)\b", "Improved"),
    (r"\b(?:client\w*|customer\w*|present\w*|present|document\w*|stakeholder\w*)\b", "Communicated"),
)  # fmt: skip
_METRIC_PROMPTS = (
    (r"\b(?:model\w*|classif\w+|predict\w*|algorithm\w*)\b", "How large was the dataset, and what measured result did you get?"),
    (r"\b(?:report\w*|dashboard\w*|analy\w+)\b", "How often was it produced, and how many people used it?"),
    (r"\b(?:data|clean\w*|record\w*|entry)\b", "How many rows, files or sources were involved?"),
    (r"\b(?:customer\w*|client\w*|patient\w*|guest\w*)\b", "How many people did you serve per day or week?"),
    (r"\b(?:team|train\w*|mentor\w*|staff|supervis\w*)\b", "How many people were involved?"),
    (r"\b(?:app|website|software|tool|system|api|project\w*)\b", "Who uses it, and what did it save or make possible?"),
    (r"\b(?:inventory|warehouse\w*|order\w*|stock)\b", "How many items, orders or locations were involved?"),
)  # fmt: skip


def _capitalize(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


_CHAIN = re.compile(r"^[a-z]+ing(?:(?:,\s+and\s+|,\s+|\s+and\s+)[a-z]+ing)*(?=\s|$)", re.I)
_LATER_GERUND = re.compile(r"(?:,|\band\b)\s+(?:and\s+)?[a-z]+ing\b", re.I)
_NOMINAL = re.compile(
    rf"^(?:the\s+)?((?:(?!the\b)[a-z-]+\s+){{1,2}})({'|'.join(ACTION_NOUNS)})(?=$|[.;]|\s+(?:for|of|in|at|across|using|with|to|on)\b)(.*)$",
    re.I,
)


def _duty_to_action(rest: str) -> str:
    """'managing and training staff' -> 'managed and trained staff', or '' if unsure."""
    if chain := _CHAIN.match(rest):
        tail = rest[chain.end() :]
        if _LATER_GERUND.search(tail):  # "running reports, filing": the list is ambiguous
            return ""
        words = re.findall(r"[a-z]+ing", chain.group(), re.I)
        converted = chain.group()
        for index, word in enumerate(words):
            # "training" alone is probably a noun; after another verb it is a verb.
            verb = past_tense(word) or (word[:-3].lower() + "ed" if index else None)
            if verb is None:
                return ""
            converted = re.sub(rf"\b{word}\b", verb, converted, count=1)
        return converted + tail if tail.strip(" .") else ""
    if nominal := _NOMINAL.match(rest):
        subject, noun, tail = nominal.groups()
        return f"{ACTION_NOUNS[noun.lower()]} {subject.strip()}{tail}"
    if inverted := re.match(rf"^(?:the\s+)?({'|'.join(ACTION_NOUNS)})\s+of\s+(.+)$", rest, re.I):
        return f"{ACTION_NOUNS[inverted.group(1).lower()]} {inverted.group(2)}"
    return ""


def _apply_opening(text: str) -> tuple[str, str]:
    """Rewrite a weak opening. Returns (new text, description of the change)."""
    if match := _DUTY.match(text):
        rest = text[match.end() :]
        rewritten = _duty_to_action(rest)
        # No clean conversion: leave it alone and let the user pick a verb.
        return (rewritten, "Turned a duty into the action you took") if rewritten else (text, "")
    if match := _HELP_VERB.match(text):
        verb = match.group(1).lower()
        gerund = _gerund(verb)
        if gerund:
            return (
                f"contributed to {gerund} {text[match.end():]}",
                "Named your contribution without overstating your role",
            )
    if match := _SHARED.match(text):
        phrase = match.group(1).lower()
        lead = "supported " if phrase.startswith(("helped", "assisted")) else "contributed to "
        if phrase == "worked with":
            return text, ""
        return lead + text[match.end() :], "Replaced a weak opening with a neutral, accurate verb"
    return text, ""


_BASE_VERBS = frozenset(
    "build develop create design implement write test run lead manage plan organize prepare maintain launch migrate "
    "improve analyze collect clean train teach coordinate deliver update process set make track review support "
    "install configure deploy research draft edit produce resolve reduce increase automate document monitor".split()
)


def _gerund(verb: str) -> str:
    if verb not in _BASE_VERBS:
        return ""
    if verb in {"run", "set", "plan"}:
        return verb + verb[-1] + "ing"
    return (verb[:-1] if verb.endswith("e") else verb) + "ing"


def _tidy(text: str) -> tuple[str, list[str]]:
    changes = []
    for phrase, replacement in WORDY.items():
        pattern = rf"(?<!\w){re.escape(phrase)}(?!\w)\s*"
        if phrase == "was able to" or not re.search(pattern, text, re.I):
            continue
        text = re.sub(pattern, f"{replacement} " if replacement else "", text, flags=re.I)
        changes.append(f'Tightened "{phrase}"' + (f' to "{replacement}"' if replacement else ""))
    trimmed = re.sub(r",?\s*(?:etc\.?|and more|and so on)\s*$", "", text, flags=re.I)
    if trimmed != text:
        text, _ = trimmed, changes.append("Removed a vague ending")
    trimmed = re.sub(r"\b(?:various|numerous)\s+(?=\w)", "", text, flags=re.I)
    if trimmed != text:
        text, _ = trimmed, changes.append("Removed vague filler")
    if re.match(r"I\s+(?!am\b|was\b|have\b|had\b)\w+", text):
        text = text[2:]
        changes.append('Dropped "I"')
    text = re.sub(r"\s{2,}", " ", text).strip()
    return re.sub(r"\s+([,.;])", r"\1", text), changes


def verb_ideas(text: str, used: Counter[str] | None = None, limit: int = 4) -> list[str]:
    used = used or Counter()
    groups = [g for pattern, g in _IDEAS if re.search(pattern, text, re.I)] or ["Supported"]
    per_group = max(1, limit // len(groups))
    ideas = [v for g in groups for v in [v for v in STRONG_VERBS[g] if used[v.lower()] < 2][:per_group]]
    return ideas[:limit]


def rewrite_bullet(bullet: str, section: str = "experience", used: Counter[str] | None = None) -> BulletReview:
    original = bullet.strip()
    text, opening_change = _apply_opening(original)
    text, changes = _tidy(text)
    if opening_change:
        changes.insert(0, opening_change)
    text = _capitalize(text)
    if text != original and not changes:
        changes.append("Capitalized the first word")
    if violations(original, text):  # never show an unfaithful rewrite
        text, changes = original, []

    prompts = []
    if not METRIC.search(original):
        prompts.append(next((q for pattern, q in _METRIC_PROMPTS if re.search(pattern, original, re.I)),
                            "What changed because of this work? Add a real number if you have one."))  # fmt: skip
    if any(contains_phrase(original, t) for t in VAGUE_TERMS):
        prompts.append("Which tools, tasks or subjects exactly? Name one or two.")
    if len(original.split()) > 35:
        prompts.append("This runs past 35 words. Could it be two bullets?")
    if len(original.split()) < 6:
        prompts.append("What was it for, and how did you do it?")

    weak = any(contains_phrase(original, p) for p in WEAK_PHRASES)
    # Once the rewrite opens with a real action verb there is nothing left to suggest.
    settled = starts_strong(text) and not text.startswith(("Supported", "Contributed"))
    ideas = [] if settled or not (weak or not starts_strong(original)) else verb_ideas(original, used)
    return BulletReview(original, text, section, changes, prompts, ideas)


def review_bullets(resume: ParsedResume) -> list[BulletReview]:
    """Review every statement; those needing the most help come first."""
    pairs = achievement_lines(resume.sections)
    used = Counter(opening_verb(b) for _, b in pairs)
    reviews = [rewrite_bullet(bullet, kind, used) for kind, bullet in pairs]
    return sorted(reviews, key=lambda r: -(2 * r.changed + len(r.prompts) * 0.5 + bool(r.verb_ideas)))


def repeated_verbs(resume: ParsedResume) -> dict[str, tuple[int, list[str]]]:
    """Opening verbs used three or more times, with alternatives of similar meaning."""
    counts = Counter(opening_verb(b) for _, b in achievement_lines(resume.sections))
    out = {}
    for verb, count in counts.items():
        if count >= 3 and verb:
            group = next((vs for vs in STRONG_VERBS.values() if verb.title() in vs), ())
            out[verb] = (count, [v for v in group if v.lower() not in counts][:5])
    return out


def draft_summary(resume: ParsedResume, job: JobProfile | None = None, years: float | None = None) -> str:
    """Compose a summary only from facts already present in the resume."""
    from resumeai.matching.engine import resume_skills

    evidence = resume_skills(resume)
    wanted = [*job.required_skills, *job.preferred_skills] if job else []
    proven = [s for s, e in evidence.items() if e.demonstrated and e.category != "Professional skills"]
    listed = [s for s, e in evidence.items() if e.listed and not e.demonstrated and e.category != "Professional skills"]
    # Skills the job asks for come first; order is otherwise as written.
    proven.sort(key=lambda s: s not in wanted)
    listed.sort(key=lambda s: s not in wanted)

    sentences = []
    has_work = resume.has("experience")
    if proven:
        kind = "work and project" if has_work and resume.has("projects") else "work" if has_work else "project"
        span = f"about {years:g} years of dated work history and " if years and years >= 1 else ""
        sentences.append(f"Candidate with {span}hands-on {kind} experience in {_series(proven[:4])}.")
    best = next(
        (b for _, b in achievement_lines(resume.sections)
         if METRIC.search(b) and starts_strong(b) and len(b.split()) <= 26), "",
    )  # fmt: skip
    if best:
        sentences.append(best.rstrip(".") + ".")
    if listed:
        sentences.append(f"Also familiar with {_series(listed[:3])}.")
    return " ".join(sentences)


def _series(items: list[str]) -> str:
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def skills_to_highlight(resume: ParsedResume, job: JobProfile) -> dict[str, list[str]]:
    """Where each job skill stands, grouped by what the user can do about it."""
    from resumeai.matching.engine import resume_skills

    have = resume_skills(resume)
    listed = {s for sec in resume.sections if sec.kind == "skills" for s in extract_skills(sec.text)}
    wanted = [*job.required_skills, *job.preferred_skills]
    return {
        "add_to_skills": [s for s in wanted if s in have and not have[s].inferred_from and s not in listed],
        "name_explicitly": [s for s in wanted if s in have and have[s].inferred_from],
        "confirm": [s for s in wanted if s not in have],
    }
