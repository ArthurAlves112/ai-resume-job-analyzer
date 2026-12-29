"""Vocabulary used to judge and improve resume writing."""

from __future__ import annotations

import re

STRONG_VERBS: dict[str, tuple[str, ...]] = {
    "Built": ("Built", "Developed", "Created", "Engineered", "Designed", "Implemented", "Launched", "Programmed", "Constructed", "Prototyped", "Deployed", "Shipped", "Wrote", "Produced"),
    "Analyzed": ("Analyzed", "Evaluated", "Investigated", "Measured", "Researched", "Modeled", "Forecasted", "Assessed", "Tested", "Validated", "Identified", "Examined", "Audited", "Mapped", "Tracked"),
    "Improved": ("Improved", "Optimized", "Reduced", "Increased", "Accelerated", "Streamlined", "Automated", "Refactored", "Strengthened", "Simplified", "Expanded", "Resolved", "Cut", "Boosted", "Saved", "Migrated", "Upgraded", "Modernized", "Redesigned", "Transformed"),
    "Led": ("Led", "Managed", "Directed", "Coordinated", "Supervised", "Mentored", "Trained", "Organized", "Oversaw", "Guided", "Coached", "Hired", "Spearheaded", "Founded", "Established", "Initiated", "Planned", "Facilitated"),
    "Communicated": ("Presented", "Communicated", "Negotiated", "Documented", "Taught", "Advised", "Collaborated", "Partnered", "Authored", "Published", "Translated", "Explained", "Persuaded", "Consulted"),
    "Supported": ("Supported", "Maintained", "Operated", "Delivered", "Processed", "Prepared", "Served", "Administered", "Scheduled", "Contributed", "Monitored", "Cleaned", "Collected", "Compiled", "Configured", "Integrated", "Installed", "Handled", "Reviewed", "Updated", "Completed", "Conducted", "Performed", "Provided", "Sold", "Earned", "Won", "Achieved", "Generated", "Secured", "Raised", "Assembled", "Repaired", "Diagnosed", "Treated", "Curated", "Edited", "Drafted", "Visualized", "Queried", "Scraped", "Labeled", "Annotated"),
}  # fmt: skip
ALL_STRONG = {v.lower() for verbs in STRONG_VERBS.values() for v in verbs}

WEAK_PHRASES: dict[str, str] = {
    "responsible for": "describes a duty, not what you did",
    "helped with": "hides your own contribution",
    "helped": "hides your own contribution",
    "worked on": "does not say what you did",
    "assisted with": "hides your own contribution",
    "assisted in": "hides your own contribution",
    "duties included": "reads like a job description",
    "tasked with": "describes an assignment, not an action",
    "in charge of": "describes a duty, not what you did",
    "participated in": "does not say what you contributed",
    "involved in": "does not say what you contributed",
    "did tasks": "says nothing specific",
    "handled": "is vague about what you did",
}
VAGUE_TERMS = (
    "various", "several", "many", "stuff", "things", "etc", "a lot of", "numerous",
    "different tasks", "multiple tasks", "and more", "some",
)  # fmt: skip
BUZZWORDS = (
    "hard-working", "hardworking", "hard worker", "go-getter", "results-driven", "results-oriented",
    "self-starter", "team player", "think outside the box", "synergy", "dynamic", "passionate",
    "motivated", "highly motivated", "detail-oriented", "guru", "ninja", "rockstar",
    "best of breed", "go-to person", "proven track record", "seasoned", "fast learner", "quick learner",
)  # fmt: skip
WORDY = {
    "in order to": "to", "due to the fact that": "because", "utilized": "used",
    "utilizing": "using", "utilize": "use", "utilization of": "use of", "with the use of": "with", "on a daily basis": "daily",
    "on a weekly basis": "weekly", "on a monthly basis": "monthly", "for the purpose of": "for",
    "a large number of": "many", "in the process of": "", "successfully": "", "very": "", "basically": "",
    "was able to": "", "as well as": "and", "at this point in time": "now",
}  # fmt: skip
FIRST_PERSON = re.compile(r"\b(?:I|I'm|I've|me|my|mine|myself)\b")
METRIC = re.compile(
    r"\d+(?:[.,]\d+)*\s*(?:%|\+|x\b|k\b|m\b|percent|million|billion|thousand)|[$€£]\s?\d"
    r"|(?<![\w/.-])(?!(?:19|20)\d\d\b)\d+(?:[.,]\d+)*(?![\w/])",
    re.I,
)
STOPWORDS = frozenset(
    "a an and are as at be been but by can could did do does for from had has have he her his how i if in into is it "
    "its may me might more most must my no nor not of on or our out over own per she should so some such than that the "
    "their them then there these they this those through to too under up us use used using very was we were what when "
    "where which while who whom why will with within without would you your".split()
)

_IRREGULAR = {
    "building": "built", "leading": "led", "writing": "wrote", "teaching": "taught", "making": "made", "running": "ran",
    "overseeing": "oversaw", "keeping": "kept", "giving": "gave", "taking": "took", "selling": "sold", "bringing": "brought",
    "finding": "found", "getting": "got", "setting": "set", "driving": "drove", "holding": "held", "doing": "did",
    "drawing": "drew", "cutting": "cut", "putting": "put", "sending": "sent", "speaking": "spoke", "meeting": "met", "buying": "bought",
    "growing": "grew", "choosing": "chose", "dealing": "dealt", "shipping": "shipped", "planning": "planned", "mapping": "mapped", "programming": "programmed",
    "debugging": "debugged", "submitting": "submitted", "controlling": "controlled", "stopping": "stopped", "tagging": "tagged", "logging": "logged", "transferring": "transferred",
    "seeing": "saw", "feeding": "fed", "winning": "won", "spending": "spent", "breaking": "broke", "reading": "read", "proofreading": "proofread",
    "rewriting": "rewrote", "underwriting": "underwrote", "rebuilding": "rebuilt", "standing": "stood", "throwing": "threw", "shooting": "shot",
    "leaving": "left", "losing": "lost", "paying": "paid", "understanding": "understood", "undertaking": "undertook", "overcoming": "overcame", "sewing": "sewed",
}  # fmt: skip
# Gerunds that are regular and need their final "e" back ("managing" -> "managed").
_REGULAR_GERUND = re.compile(r"^[a-z]{2,}ing$")
_NOT_GERUNDS = {
    "marketing", "accounting", "engineering", "networking", "pricing", "training", "testing", "everything",
    "something", "nothing", "anything", "morning", "evening", "string", "during", "spring", "ceiling", "banking",
    "nursing", "housing", "clothing", "branding", "bookkeeping", "advertising", "incoming", "outgoing", "ongoing", "existing",
    "being", "having", "going", "king", "ring", "thing", "wing", "swing", "bring", "sing",
}  # fmt: skip


def past_tense(gerund: str) -> str | None:
    """'managing' -> 'managed'. Returns None when the word is not a clear verb form."""
    word = gerund.lower()
    if word in _IRREGULAR:
        return _IRREGULAR[word]
    if word in _NOT_GERUNDS or not _REGULAR_GERUND.match(word):
        return None
    stem = word[:-3]
    if stem.endswith("y") and stem[-2:-1] not in "aeiou":
        return stem[:-1] + "ied"
    return stem + "ed"


# Nouns that name an action, so "inventory management" can become "managed inventory".
ACTION_NOUNS = {
    "analysis": "analyzed", "management": "managed", "development": "developed", "maintenance": "maintained",
    "preparation": "prepared", "coordination": "coordinated", "administration": "administered", "planning": "planned",
    "testing": "tested", "installation": "installed", "documentation": "documented", "design": "designed",
}  # fmt: skip


def contains_phrase(text: str, phrase: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.I) is not None


def opening_verb(bullet: str) -> str:
    match = re.match(r"\W*([A-Za-z-]+)", bullet)
    return match.group(1).lower() if match else ""


def starts_strong(bullet: str) -> bool:
    words = [w.lower() for w in re.findall(r"[A-Za-z-]+", bullet)[:2]]
    if not words:
        return False
    if words[0].endswith("ly") and len(words) > 1:  # "Independently built ..."
        words = words[1:]
    if words[0] in ALL_STRONG:
        return True
    # Present-tense forms for a current role: "Build", "Analyze", "Manages".
    base = words[0]
    return any(form in ALL_STRONG for form in (base + "d", base + "ed", base.rstrip("s") + "ed", base.rstrip("s") + "d")) or base in {
        "build", "lead", "write", "run", "ran", "teach", "cut", "drive", "drove", "grew", "grow", "oversee", "plan", "ship", "win",
    }  # fmt: skip
