"""Apply approved edits and assemble the improved resume."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from resumeai.models import JobProfile, ParsedResume, Section
from resumeai.nlp.embeddings import similarity
from resumeai.nlp.skills import extract_skills
from resumeai.parsing.text import is_bullet, strip_bullet

STANDARD_TITLES = {
    "summary": "Professional Summary", "experience": "Experience", "education": "Education", "skills": "Skills",
    "projects": "Projects", "certifications": "Certifications", "awards": "Awards", "volunteer": "Volunteer Experience",
    "publications": "Publications", "languages": "Languages", "interests": "Interests", "references": "References",
    "contact": "Contact",
}  # fmt: skip


@dataclass
class Edits:
    """Only what the user approved. Nothing is applied by default."""

    bullets: dict[str, str] = field(default_factory=dict)  # original text -> approved text
    summary: str | None = None
    add_skills: list[str] = field(default_factory=list)
    prioritize_skills: bool = False
    reorder_bullets: bool = False


@dataclass
class ResumeDocument:
    """A clean, single-column resume ready to be exported."""

    name: str
    header: list[str]
    sections: list[Section]

    def to_text(self) -> str:
        blocks = ["\n".join([self.name, *self.header]).strip()]
        for s in self.sections:
            blocks.append("\n".join([s.title.upper(), *s.lines]))
        return "\n\n".join(b for b in blocks if b)


def _header(resume: ParsedResume) -> tuple[str, list[str]]:
    contact = resume.contact
    source = next((s for s in resume.sections if s.kind == "header"), Section("header", ""))
    lines = [line for line in source.lines if line.strip().lower() != contact.name.lower()]
    # Bring details that were hidden in a Word header/footer into the body.
    in_body = "\n".join([*lines, *(s.text for s in resume.sections if s.kind == "contact")])
    recovered = [v for v in (contact.phone, contact.email, contact.linkedin, contact.github) if v and v not in in_body]
    if recovered:
        lines.insert(0, " | ".join(recovered))
    return contact.name, lines


def _reorder_skill_line(line: str, wanted: list[str]) -> str:
    prefix = "• " if is_bullet(line) else ""
    body = strip_bullet(line) if prefix else line
    label, sep, items_text = body.partition(":") if re.match(r"^[^,;|]{2,40}:", body) else ("", "", body)
    delimiter = next((d for d in (",", "|", ";", "•", "·") if d in items_text), None)
    if delimiter is None or "(" in items_text:  # "AWS (S3, EC2)" cannot be split safely
        return line
    items = [i.strip() for i in items_text.split(delimiter) if i.strip()]
    items.sort(key=lambda item: not set(extract_skills(item)) & set(wanted))
    joiner = ", " if delimiter == "," else f" {delimiter} "
    return f"{prefix}{label}{sep}{' ' if sep else ''}{joiner.join(items)}"


def _reorder_bullets(lines: list[str], targets: list[str]) -> list[str]:
    """Within each role, move the bullets most relevant to the job to the top."""
    out: list[str] = []
    run: list[str] = []

    def flush() -> None:
        if len(run) > 1 and targets:
            scores = similarity([strip_bullet(b) for b in run], targets).max(axis=1)
            run[:] = [b for _, b in sorted(zip(scores, run, strict=True), key=lambda pair: -pair[0])]
        out.extend(run)
        run.clear()

    for line in lines:
        if is_bullet(line):
            run.append(line)
        else:
            flush()
            out.append(line)
    flush()
    return out


def build_document(resume: ParsedResume, edits: Edits | None = None, job: JobProfile | None = None) -> ResumeDocument:
    edits = edits or Edits()
    wanted = [*job.required_skills, *job.preferred_skills] if job else []
    targets = [*(r.text for r in job.requirements), *job.responsibilities] if job else []
    name, header = _header(resume)

    sections: list[Section] = []
    for source in resume.sections:
        if source.kind == "header" or not source.lines:
            continue
        lines = []
        for line in source.lines:
            if is_bullet(line):
                text = strip_bullet(line)
                lines.append(f"• {edits.bullets.get(text, text)}")
            else:
                lines.append(edits.bullets.get(line, line))
        lines = [line for line in lines if line.strip(" •")]
        if source.kind == "summary" and edits.summary is not None:
            lines = [edits.summary] if edits.summary.strip() else []
        if source.kind == "skills" and edits.prioritize_skills:
            lines = [_reorder_skill_line(line, wanted) for line in lines]
        if source.kind in {"experience", "projects"} and edits.reorder_bullets:
            lines = _reorder_bullets(lines, targets)
        title = source.title.title() if source.standard_heading else STANDARD_TITLES[source.kind]
        if lines:
            sections.append(Section(source.kind, title.replace(" And ", " and "), lines))

    if edits.summary and not any(s.kind == "summary" for s in sections):
        sections.insert(0, Section("summary", STANDARD_TITLES["summary"], [edits.summary]))

    if edits.add_skills:
        skills = next((s for s in sections if s.kind == "skills"), None)
        already = set(extract_skills(skills.text)) if skills else set()
        new = [s for s in dict.fromkeys(edits.add_skills) if s not in already]
        if new and skills is None:
            sections.append(Section("skills", "Skills", [", ".join(new)]))
        elif new and skills:
            plain = len(skills.lines) == 1 and "," in skills.lines[0] and ":" not in skills.lines[0]
            if plain:
                skills.lines[0] = f"{skills.lines[0].rstrip(' .,')}, {', '.join(new)}"
            else:
                bullet = "• " if is_bullet(skills.lines[-1]) else ""
                skills.lines.append(f"{bullet}Additional: {', '.join(new)}")
    return ResumeDocument(name, header, sections)
