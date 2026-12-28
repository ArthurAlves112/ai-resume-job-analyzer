"""Turn a job posting into structured requirements."""

from __future__ import annotations

import re
from collections import Counter

from resumeai import config
from resumeai.models import JobProfile, Requirement
from resumeai.nlp.language import STOPWORDS
from resumeai.nlp.skills import are_alternatives, extract_skills
from resumeai.parsing.text import is_bullet, normalize, strip_bullet
from resumeai.security import validate_text

_BLOCKS = {
    "preferred": r"preferred|nice[ -]to[ -]have|bonus|pluses|desired|good to have|ideally",
    "required": r"requirements?|required|qualifications?|must[ -]have|minimum|what you(?:'ll)? (?:need|bring)"
    r"|who you are|skills?|you have|about you|what we're looking for|basic",
    "responsibilities": r"responsibilit\w+|duties|what you(?:'ll| will) (?:do|be doing|work on)|the role|your role"
    r"|day[ -]to[ -]day|job description|key tasks|in this role|about the (?:role|job|position)",
    "ignore": r"benefits?|perks|what we offer|about (?:us|the company|our)|who we are|compensation|salary|pay range"
    r"|equal opportunity|how to apply|our (?:mission|values|culture)|why (?:join|work)|eeo|location",
}
_PREFERRED_CUE = re.compile(
    r"\b(?:preferred|nice to have|a plus|is a bonus|bonus|desirable|ideally|not required|advantage)\b", re.I
)
_LEGAL = re.compile(
    r"equal opportunity|without regard to|reasonable accommodation|race, colou?r|sexual orientation"
    r"|401\(?k|dental|paid time off|health insurance", re.I
)  # fmt: skip
_YEARS = re.compile(
    r"(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)\b(?!\s+old)", re.I
)
_DEGREES = (
    ("doctorate", r"\bph\.?\s?d\b|\bdoctorate\b|\bdoctoral\b"),
    ("master's", r"\bmaster'?s?\b(?! data)(?=.{0,30}(?:degree|in |of |or |,))|\bm\.?s\.?c?\b(?=\s+(?:in|degree))|\bmba\b"),
    ("bachelor's", r"\bbachelor'?s?\b|\bb\.?\s?s\.?c?\.?(?=\s+(?:in|degree))|\bb\.?a\.?(?=\s+(?:in|degree))"
     r"|\bundergraduate degree\b|\b(?:college|university|four-year|4-year) degree\b"),
    ("associate's", r"\bassociate'?s? degree\b|\bassociate of\b"),
    ("high school", r"\bhigh school\b|\bged\b"),
)  # fmt: skip
DEGREE_RANK = {"": 0, "high school": 1, "associate's": 2, "bachelor's": 3, "master's": 4, "doctorate": 5}
_CERTIFICATIONS = re.compile(
    r"\b(?:AWS Certified[\w ]{0,40}|CompTIA [A-Z][\w+]*|CISSP|CISM|CEH|CCNA|CCNP|PMP|CAPM|CSM|CPA|CFA|SHRM-CP"
    r"|Security\+|Network\+|A\+(?= cert)|CKA|CKAD|RN license|CDL|Six Sigma \w+ Belt)(?!\w)"
)
_GENERIC = frozenset(
    "ability able about across additional applicant applicants applications apply based benefits best business candidate "
    "candidates career company compensation competitive contribute create day deliver demonstrated department description "
    "develop developing duties employee employees employer employment ensure entry environment equal etc excellent experience "
    "experienced familiarity full-time good great group growth help hands-on hiring high highly ideal include including "
    "individual industry information internal job join key knowledge lead learn level looking love maintain manage "
    "member members minimum mission must need needs new office opportunities opportunity organization part people plus "
    "position preferred proficiency proficient program provide qualifications qualified related relevant required "
    "requirements responsibilities responsibility responsible role salary seeking senior similar skill skills solid solutions "
    "strong successful support systems team teams technical time title tools training understanding use various want "
    "ways work working world year years junior bachelor bachelor's master master's degree field equivalent we're "
    "you'll you're design build building write partner nice paced fast passionate motivated location remote hybrid "
    "using well also like make every one two three some other us usa inc llc per week hours pay range eeo ada pto ny ca tx uk hr "
    "required: preferred: solve improve drive define present own daily weekly closely ensure end".split()
)  # fmt: skip


def parse_degree(text: str) -> str:
    for name, pattern in _DEGREES:
        if re.search(pattern, text, re.I):
            return name
    return ""


def minimum_degree(text: str) -> str:
    """The lowest degree a posting accepts ("Bachelor's or Master's" -> bachelor's)."""
    found = [name for name, pattern in _DEGREES if re.search(pattern, text, re.I)]
    return min(found, key=DEGREE_RANK.__getitem__) if found else ""


def minimum_years(text: str) -> int | None:
    values = [int(m.group(1)) for m in _YEARS.finditer(text) if int(m.group(1)) <= 20]
    return max(values) if values else None


def _block_of(line: str) -> str | None:
    text = line.strip()
    if is_bullet(line) or len(text.split()) > 8 or (text.endswith(".") and len(text.split()) > 3):
        return None
    looks_like_heading = text.endswith((":", "?")) or text.isupper() or text.istitle() or len(text.split()) <= 5
    if not looks_like_heading:
        return None
    for name, pattern in _BLOCKS.items():
        if re.search(rf"\b(?:{pattern})\b", text, re.I) and not extract_skills(text):
            return name
    return None


def _split_sentences(line: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[a-z)\d][.;])\s+(?=[A-Z])", line) if s.strip()]


def _keywords(text: str, skills: list[str], limit: int = 14) -> list[str]:
    """Repeated phrases and acronyms the skills taxonomy does not cover."""
    known = " ".join(skills).lower()
    counts: Counter[str] = Counter()
    for chunk in re.split(r"[\n.,;:()!?/|•]+", text):
        run: list[str] = []
        for word in [*re.findall(r"[A-Za-z][A-Za-z'&+-]*", chunk), ""]:
            lower = word.lower()
            if word and lower not in STOPWORDS and lower not in _GENERIC and len(lower) > 2:
                run.append(lower)
                continue
            if run:
                for size in (1, 2, 3):
                    for i in range(len(run) - size + 1):
                        counts[" ".join(run[i : i + size])] += 1
            run = []
    acronyms = {a.lower() for a in re.findall(r"\b[A-Z]{3,6}\b", text) if a.lower() not in _GENERIC}
    if text.isupper() or len(acronyms) > 15:  # headings in capitals are not acronyms
        acronyms = set()
    picked: list[str] = []
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1] * len(kv[0].split()), kv[0]))
    for phrase, count in ranked:
        if count < 2 and phrase not in acronyms:
            continue
        if phrase in known or extract_skills(phrase):
            continue
        if any(phrase in p or p in phrase for p in picked):
            continue
        picked.append(phrase)
    return picked[:limit]


def parse_job(raw: str) -> JobProfile:
    text = validate_text(normalize(raw), minimum_words=config.MIN_JOB_WORDS, label="job description")
    lines = [line for line in text.split("\n") if line.strip()]

    title = ""
    for line in lines[:4]:
        match = re.match(r"\s*(?:job title|title|position|role)\s*:\s*(.+)", line, re.I)
        if match:
            title = match.group(1).strip()
            break
    first = lines[0].strip()
    if not title and len(first.split()) <= 9 and not first.endswith((".", ":")) and not _block_of(first):
        title = first
    if not title:
        match = re.search(
            r"(?:looking for|seeking|hiring)\s+(?:an?\s+)?((?:[\w/+-]+\s){0,4}?"
            r"(?:developer|engineer|analyst|scientist|manager|designer|specialist|assistant|coordinator"
            r"|associate|administrator|technician|consultant|nurse|accountant|intern|representative))\b",
            text, re.I,
        )  # fmt: skip
        title = match.group(1).strip() if match else ""

    block = "general"
    requirements: list[Requirement] = []
    responsibilities: list[str] = []
    scored_text: list[str] = []
    for line in lines:
        heading = _block_of(line)
        if heading:
            block = heading
            continue
        if block == "ignore" or _LEGAL.search(line) or line.strip() == title:
            continue
        content = strip_bullet(line) if is_bullet(line) else line.strip()
        inline = re.match(r"^([A-Za-z' -]{4,40}):\s+(\S.*)$", content)
        line_block = block
        if inline and (found := _block_of(inline.group(1) + ":")):
            line_block, content = found, inline.group(2)
            if found == "ignore":
                continue
        scored_text.append(content)
        for sentence in _split_sentences(content):
            preferred = line_block == "preferred" or bool(_PREFERRED_CUE.search(sentence))
            skills = extract_skills(sentence)
            is_ask = bool(
                skills or _YEARS.search(sentence) or parse_degree(sentence)
                or re.search(r"\b(?:experience|knowledge|ability|proficien\w+|familiar\w*|understanding|must|required)\b", sentence, re.I)
            )  # fmt: skip
            if line_block == "responsibilities":
                responsibilities.append(sentence)
            elif is_ask or (line_block in {"required", "preferred"} and len(sentence.split()) >= 2):
                priority = "preferred" if preferred else "required"
                requirements.append(Requirement(sentence, priority, skills, are_alternatives(sentence, skills)))

    body = "\n".join(scored_text) or text
    everything = extract_skills(f"{title}\n{body}")
    required = {s for r in requirements if r.priority == "required" for s in r.skills}
    preferred_only = {s for r in requirements if r.priority == "preferred" for s in r.skills} - required
    # Skills mentioned only in responsibilities still matter: you will use them on the job.
    required_skills = [s for s in everything if s not in preferred_only]
    required_text = "\n".join(r.text for r in requirements if r.priority == "required")
    return JobProfile(
        title=title[:90],
        text=text,
        requirements=requirements[:40],
        responsibilities=responsibilities[:25],
        required_skills=required_skills,
        preferred_skills=[s for s in everything if s in preferred_only],
        keywords=_keywords(body, everything),
        min_years=minimum_years(required_text),
        degree=minimum_degree(required_text),
        certifications=list(dict.fromkeys(m.strip() for m in _CERTIFICATIONS.findall(body))),
    )
