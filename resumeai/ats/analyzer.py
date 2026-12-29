"""The ATS-readiness rubric.

Every point comes from a check in this file. The rubric encodes widely published
advice about machine-readable resumes; it does NOT reproduce any vendor's ATS.
Checks that cannot be measured (layout of pasted text, for example) are skipped
and removed from the total rather than silently passed.
"""

from __future__ import annotations

from collections import Counter

from resumeai.models import ATSReport, Check, ParsedResume, Status
from resumeai.nlp.language import (
    BUZZWORDS,
    FIRST_PERSON,
    METRIC,
    VAGUE_TERMS,
    WEAK_PHRASES,
    contains_phrase,
    opening_verb,
    starts_strong,
)
from resumeai.parsing.sections import achievement_lines, has_dates
from resumeai.parsing.text import is_bullet

PARSING, STRUCTURE, CONTENT, READABILITY = (
    "File parsing", "Structure", "Content strength", "Readability",
)  # fmt: skip


def _check(
    check_id: str,
    label: str,
    category: str,
    possible: float,
    fraction: float,
    detail: str,
    fix: str = "",
    evidence: list[str] | None = None,
) -> Check:
    fraction = max(0.0, min(1.0, fraction))
    status: Status = "pass" if fraction >= 0.85 else "warn" if fraction >= 0.4 else "fail"
    earned = round(possible * (1.0 if status == "pass" else fraction), 2)
    return Check(
        check_id, label, category, status, earned, possible, detail,
        "" if status == "pass" else fix, (evidence or [])[:6],
    )  # fmt: skip


def _parsing_checks(r: ParsedResume) -> list[Check]:
    layout = r.layout
    if not layout.measurable:
        return []
    checks = [
        _check("columns", "Single-column layout", PARSING, 10, 0 if layout.multi_column else 1,
               "Text is arranged in side-by-side columns." if layout.multi_column
               else "Text flows in one column.",
               "Move sidebar content into the main flow. Simple parsers read straight across "
               "columns and mix unrelated text together."),
        _check("tables", "No layout tables", PARSING, 6,
               1 if not layout.tables else 0.5 if layout.tables == 1 else 0,
               f"{layout.tables} table(s) detected." if layout.tables else "No tables detected.",
               "Replace tables with plain lines or bullets; cell order is often lost."),
        _check("images", "No images or icons", PARSING, 4, 1 if not layout.images else 0.4,
               f"{layout.images} image(s) detected." if layout.images else "No images detected.",
               "Remove photos, logos and icon graphics. Any text inside them is invisible to a parser."),
    ]  # fmt: skip
    if layout.file_type == "docx":
        hidden = layout.header_footer_text
        contact_hidden = bool(hidden) and any(
            value and value in hidden for value in (r.contact.email, r.contact.phone)
        )
        checks += [
            _check("textboxes", "No text boxes", PARSING, 4, 0 if layout.text_boxes else 1,
                   f"{layout.text_boxes} text box(es) detected." if layout.text_boxes
                   else "No text boxes detected.",
                   "Move text-box content into normal paragraphs; many parsers skip text boxes."),
            _check("header", "Nothing vital in header or footer", PARSING, 4,
                   0 if contact_hidden else 0.7 if hidden else 1,
                   "Contact details sit in the page header or footer." if contact_hidden
                   else "The header or footer contains text." if hidden
                   else "The header and footer are empty.",
                   "Move this text into the body; some parsers ignore headers and footers."),
        ]  # fmt: skip
    if layout.min_font_size is not None:
        size = layout.min_font_size
        checks.append(
            _check("font_size", "Legible font size", PARSING, 3,
                   1 if size >= 9.5 else 0.5 if size >= 8.5 else 0,
                   f"Smallest commonly used size is {size:g} pt.",
                   "Use at least 10 pt for body text.")
        )  # fmt: skip
    return checks


def _structure_checks(r: ParsedResume) -> list[Check]:
    c = r.contact
    work = [s for s in r.sections if s.kind in {"experience", "projects", "volunteer"}]
    has_work = any(s.lines for s in work)
    core = [("Experience or projects", has_work), ("Education", r.has("education")),
            ("Skills", r.has("skills"))]  # fmt: skip
    absent = [name for name, present in core if not present]
    creative = [s.title for s in r.sections if s.kind != "header" and not s.standard_heading]
    links = [v for v in (c.linkedin, c.github, c.website) if v]
    dated = [s for s in work if has_dates(s)]

    checks = [
        _check("email", "Email address", STRUCTURE, 5, bool(c.email),
               "Email found." if c.email else "No email address found.",
               "Add a professional email address in plain text near the top."),
        _check("phone", "Phone number", STRUCTURE, 3, bool(c.phone),
               "Phone number found." if c.phone else "No phone number found near the top.",
               "Add a phone number, including the country code if you apply abroad."),
        _check("links", "Professional link", STRUCTURE, 2, bool(links),
               "Found: " + ", ".join(links) + "." if links else "No LinkedIn, GitHub or website found.",
               "Add a LinkedIn, GitHub or portfolio link."),
        _check("sections", "Core sections present", STRUCTURE, 12, 1 - len(absent) / 3,
               "Experience or projects, education and skills all have content." if not absent
               else "Missing or not recognized: " + ", ".join(absent) + ".",
               "Add the missing sections under conventional headings, each on its own line."),
        _check("headings", "Conventional headings", STRUCTURE, 3, 0.4 if creative else 1,
               "Unusual headings: " + ", ".join(creative) + "." if creative
               else "Section headings use conventional names." if len(r.sections) > 1
               else "No section headings were recognized.",
               "Rename to standard titles such as Experience, Education and Skills.")
        if len(r.sections) > 1 else
        _check("headings", "Conventional headings", STRUCTURE, 3, 0,
               "No section headings were recognized.",
               "Put standard headings such as Experience, Education and Skills on their own lines."),
        _check("summary", "Summary section", STRUCTURE, 3, r.has("summary"),
               "A summary section is present." if r.has("summary") else "No summary section found.",
               "Add two or three lines linking your background to the target role."),
    ]  # fmt: skip
    if has_work:
        checks.append(
            _check("dates", "Dates on experience", STRUCTURE, 4, 1 if dated else 0,
                   "Dates found alongside your experience or projects." if dated
                   else "No dates found in experience or projects.",
                   "Add dates such as 'Jun 2023 - Present' so your timeline can be read.")
        )  # fmt: skip
    return checks


def _content_checks(r: ParsedResume) -> list[Check]:
    bullets = [b for _, b in achievement_lines(r.sections)]
    if not bullets:
        return [
            _check("bullets", "Achievement statements", CONTENT, 38, 0,
                   "No achievement statements were found under experience or projects.",
                   "Describe what you did under each role or project, one bullet per result.")
        ]  # fmt: skip
    n = len(bullets)
    measured = [b for b in bullets if METRIC.search(b)]
    weak_start = [b for b in bullets if not starts_strong(b)]
    weak = [b for b in bullets if any(contains_phrase(b, p) for p in WEAK_PHRASES)]
    vague = [b for b in bullets if any(contains_phrase(b, t) for t in VAGUE_TERMS)]
    verbs = Counter(v for b in bullets if (v := opening_verb(b)))
    repeated = [f"{verb.title()} ({count} times)" for verb, count in verbs.items()
                if count >= 3 and count / n > 0.25]  # fmt: skip
    return [
        _check("metrics", "Measurable results", CONTENT, 12, len(measured) / n / 0.4,
               f"{len(measured)} of {n} statements include a number or measurable result.",
               "Aim for about 4 in 10. Add real figures only: volume, time saved, accuracy, team size.",
               [b for b in bullets if b not in measured]),
        _check("verbs", "Strong opening verbs", CONTENT, 10, (n - len(weak_start)) / n / 0.8,
               f"{n - len(weak_start)} of {n} statements open with a recognized action verb.",
               "Start each bullet with what you did: Built, Analyzed, Led, Reduced.", weak_start),
        _check("weak", "No weak phrasing", CONTENT, 8, 1 - 1.5 * len(weak) / n,
               f"{len(weak)} statement(s) use weak phrases such as 'responsible for'." if weak
               else "No weak phrases found.",
               "Replace duty language with the action you took. The Optimize page can do this.", weak),
        _check("vague", "Specific language", CONTENT, 4, 1 - 1.5 * len(vague) / n,
               f"{len(vague)} statement(s) contain vague words such as 'various' or 'etc'." if vague
               else "No vague filler words found.",
               "Name the actual tools, tasks or numbers.", vague),
        _check("variety", "Varied wording", CONTENT, 4, 0.5 if repeated else 1,
               "Repeated openings: " + ", ".join(repeated) + "." if repeated
               else "Opening verbs are varied.",
               "Vary your opening verbs so each statement reads as a distinct contribution."),
    ]  # fmt: skip


def _readability_checks(r: ParsedResume) -> list[Check]:
    words = r.word_count
    if 300 <= words <= 1000:
        length = 1.0
    elif words < 300:
        length = words / 300
    else:
        length = max(0.0, 1 - (words - 1000) / 1000)
    checks = [
        _check("length", "Overall length", READABILITY, 10, length,
               f"{words} words" + (f" on {r.layout.pages} page(s)." if r.layout.pages else "."),
               "Most resumes work best at 300 to 1,000 words (one to two pages). "
               + ("Add detail on your projects and results." if words < 300 else "Trim older or less relevant content."))
    ]  # fmt: skip

    statements = achievement_lines(r.sections)
    if statements:
        n = len(statements)
        long = [b for _, b in statements if len(b.split()) > 35]
        short = [b for _, b in statements if len(b.split()) < 5]
        work_lines = [line for s in r.sections if s.kind in {"experience", "projects", "volunteer"}
                      for line in s.lines]  # fmt: skip
        checks += [
            _check("bullet_length", "Scannable statements", READABILITY, 5,
                   1 - 1.5 * (len(long) + len(short)) / n,
                   f"{len(long)} statement(s) exceed 35 words and {len(short)} are under 5 words."
                   if long or short else "Statements are a comfortable length.",
                   "Aim for roughly 8 to 30 words per bullet.", long + short),
            _check("bullet_use", "Bullets instead of paragraphs", READABILITY, 4,
                   1 if any(is_bullet(line) for line in work_lines) else 0,
                   "Experience is broken into bullets." if any(is_bullet(line) for line in work_lines)
                   else "Experience is written as paragraphs.",
                   "Use simple round bullets, one accomplishment each."),
        ]  # fmt: skip
    pronouns = FIRST_PERSON.findall(r.text)
    buzz = [b for b in BUZZWORDS if contains_phrase(r.text, b)]
    odd = sorted({ch for ch in r.text if ord(ch) > 0x2190 and not ch.isalpha() and ch not in "•▪●◦‣■□◆➢➤✓✔∙"})
    checks += [
        _check("pronouns", "No first-person pronouns", READABILITY, 2,
               1 if not pronouns else 0.5 if len(pronouns) <= 2 else 0,
               f"{len(pronouns)} first-person pronoun(s) found." if pronouns
               else "No first-person pronouns.",
               "Drop 'I' and 'my'; start with the verb instead."),
        _check("buzzwords", "Few buzzwords", READABILITY, 2, 1 - 0.3 * len(buzz),
               "Found: " + ", ".join(buzz) + "." if buzz else "No empty buzzwords found.",
               "Swap claims such as 'motivated' for evidence that shows it."),
        _check("symbols", "Plain characters", READABILITY, 2, 1 if not odd else 0.4,
               "Unusual symbols: " + " ".join(odd[:8]) if odd else "No unusual symbols.",
               "Replace icons and emoji with words such as 'Phone' or 'Email'."),
    ]  # fmt: skip
    return checks


def analyze(resume: ParsedResume) -> ATSReport:
    checks = (
        _parsing_checks(resume)
        + _structure_checks(resume)
        + _content_checks(resume)
        + _readability_checks(resume)
    )
    skipped = []
    if not resume.layout.measurable:
        skipped.append(
            "File parsing: pasted or plain text has no layout to inspect. "
            "Upload the PDF or DOCX to include these checks."
        )
    return ATSReport(checks=checks, skipped=skipped)


def comparable_scores(before: ATSReport, after: ATSReport) -> tuple[float, float]:
    """Score two reports on the checks they share.

    Pasted text skips the layout checks while an exported file passes them, so
    comparing the raw scores would credit the edits with points they did not earn.
    """
    shared = {c.id for c in before.checks} & {c.id for c in after.checks}

    def on_shared(report: ATSReport) -> float:
        return ATSReport([c for c in report.checks if c.id in shared], []).score

    return on_shared(before), on_shared(after)


def headline(score: float) -> tuple[str, str]:
    """Plain-language band for a readiness score, plus the status colour to use."""
    score = round(score)  # so the band always agrees with the number on screen
    if score >= 85:
        return "Strong", "good"
    if score >= 70:
        return "Good, with fixes", "warning"
    if score >= 50:
        return "Needs work", "serious"
    return "Major issues", "critical"


def writing_feedback(resume: ParsedResume) -> list[str]:
    """Short, prioritized feedback in sentences (kept from the original app)."""
    report = analyze(resume)
    lines = [f"{c.label}: {c.fix}" for c in report.issues() if c.fix]
    return lines or [
        "Your resume passed every check in this rubric. Review it for accuracy before applying."
    ]


