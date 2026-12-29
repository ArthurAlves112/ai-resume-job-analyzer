"""The downloadable analysis report, as PDF and plain text."""

from __future__ import annotations

import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from resumeai.ats.analyzer import comparable_scores, headline
from resumeai.export.pdf_writer import INK, MUTED, register_fonts
from resumeai.matching.engine import match_band
from resumeai.models import ATSReport, BulletReview, JobProfile, MatchReport, ParsedResume

DISCLAIMER = (
    "The ATS readiness score follows this project's published rubric. It does not reproduce any vendor's system, "
    "guarantee that a resume will pass, or predict hiring decisions. The match score measures overlap between two texts."
)
_LABEL = {"pass": "PASS", "warn": "IMPROVE", "fail": "FIX"}


class _Bar(Flowable):
    def __init__(self, fraction: float, width: float = 470) -> None:
        super().__init__()
        self.fraction, self.width, self.height = max(0.0, min(1.0, fraction)), width, 7

    def draw(self) -> None:
        self.canv.setFillColor(HexColor("#e3e8f0"))
        self.canv.roundRect(0, 0, self.width, self.height, 3, stroke=0, fill=1)
        if self.fraction > 0.01:
            self.canv.setFillColor(HexColor("#2370cd"))
            self.canv.roundRect(0, 0, self.width * self.fraction, self.height, 3, stroke=0, fill=1)


def _blocks(
    resume: ParsedResume, ats: ATSReport, job: JobProfile | None, match: MatchReport | None,
    bullets: list[BulletReview], after: ATSReport | None,
) -> list[tuple[str, str, float | None]]:  # fmt: skip
    """Report content as (style, text, bar fraction), shared by every format."""
    out: list[tuple[str, str, float | None]] = [
        ("title", "Resume analysis report", None),
        ("muted", f"{resume.name}  |  {date.today():%B %d, %Y}", None),
        ("h1", f"ATS readiness: {ats.score:.0f} / 100 ({headline(ats.score)[0]})", ats.score / 100),
    ]
    for name, (earned, possible) in ats.categories().items():
        out.append(("li", f"{name}: {earned:.0f} of {possible:.0f} points", None))
    out += [("muted", s, None) for s in ats.skipped]
    if after:
        baseline, improved = comparable_scores(ats, after)
        out.append(("h1", f"After optimization: {improved:.0f} / 100", improved / 100))
        out.append(("muted", f"Measured by re-scanning the exported file. Like for like: {baseline:.0f} before, "
                    f"{improved:.0f} after, using only checks that apply to both files.", None))
    if job and match:
        name = f" for {job.title}" if job.title else ""
        out.append(("h1", f"Job match{name}: {match.score:.0f} / 100 ({match_band(match.score)[0]})", match.score / 100))
        for c in match.components:
            out.append(("li", f"{c.label} ({c.weight:.0%} of score): {c.score:.0%}. {c.explanation}", None))
        out.append(("h2", "Matching skills", None))
        out.append(("p", ", ".join(s.skill for s in match.matched_skills) or "None found.", None))
        out.append(("h2", "Missing required skills", None))
        out.append(("p", ", ".join(match.missing_required) or "None.", None))
        if match.missing_preferred:
            out += [("h2", "Missing preferred skills", None), ("p", ", ".join(match.missing_preferred), None)]
        if match.missing_keywords:
            out += [("h2", "Missing recurring terms", None), ("p", ", ".join(match.missing_keywords), None)]
        out.append(("h2", "Requirements and evidence", None))
        for r in match.requirements:
            proof = f' Evidence: "{r.evidence}"' if r.evidence else ""
            out.append(("li", f"[{r.status.upper()}] {r.requirement.text}. {r.reason}{proof}".replace("..", "."), None))
        out.append(("h2", "Recommendations", None))
        out += [("li", t, None) for t in match.recommendations]
    out.append(("h1", "ATS checks", None))
    for c in ats.checks:
        out.append(("li", f"[{_LABEL[c.status]}] {c.label} ({c.earned:.1f}/{c.possible:.0f}): {c.detail} {c.fix}".strip(), None))
    changed = [b for b in bullets if b.changed]
    if changed:
        out.append(("h1", "Suggested rewrites", None))
        for b in changed:
            out.append(("p", f"Before: {b.original}", None))
            out.append(("p", f"After: {b.rewrite}", None))
    questions = [(b.original, q) for b in bullets for q in b.prompts[:1]]
    if questions:
        out.append(("h1", "Questions only you can answer", None))
        out += [("li", f'"{original}" {question}', None) for original, question in questions[:10]]
    out += [("h2", "About these scores", None), ("muted", DISCLAIMER, None)]
    return out


def report_text(
    resume: ParsedResume, ats: ATSReport, job: JobProfile | None = None, match: MatchReport | None = None,
    bullets: list[BulletReview] | None = None, after: ATSReport | None = None,
) -> str:  # fmt: skip
    lines = []
    for style, text, _ in _blocks(resume, ats, job, match, bullets or [], after):
        if style in {"title", "h1"}:
            lines += ["", text.upper(), "=" * min(len(text), 72)]
        elif style == "h2":
            lines += ["", text]
        else:
            lines.append(f"- {text}" if style == "li" else text)
    return "\n".join(lines).strip() + "\n"


def report_pdf(
    resume: ParsedResume, ats: ATSReport, job: JobProfile | None = None, match: MatchReport | None = None,
    bullets: list[BulletReview] | None = None, after: ATSReport | None = None,
) -> bytes:  # fmt: skip
    regular, bold = register_fonts()
    base = ParagraphStyle("p", fontName=regular, fontSize=10, leading=13.5, textColor=INK, spaceAfter=3)
    styles = {
        "p": base,
        "muted": ParagraphStyle("muted", parent=base, textColor=MUTED, fontSize=9, leading=12),
        "li": ParagraphStyle("li", parent=base, leftIndent=11, bulletIndent=1, bulletFontName=regular),
        "title": ParagraphStyle("title", parent=base, fontName=bold, fontSize=21, leading=27),
        "h1": ParagraphStyle("h1", parent=base, fontName=bold, fontSize=13, leading=17, spaceBefore=13, spaceAfter=5, keepWithNext=1),
        "h2": ParagraphStyle("h2", parent=base, fontName=bold, fontSize=10.5, leading=14, spaceBefore=7, keepWithNext=1),
    }  # fmt: skip
    story: list = []
    for style, text, bar in _blocks(resume, ats, job, match, bullets or [], after):
        paragraph = Paragraph(escape(text), styles[style], bulletText="•" if style == "li" else None)
        if bar is None:
            story.append(paragraph)
        else:
            story += [KeepTogether([paragraph, _Bar(bar)]), Spacer(1, 6)]

    def footer(canvas, doc) -> None:
        canvas.setFont(regular, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(0.9 * inch, 0.45 * inch, "Generated by ResumeAI")
        canvas.drawRightString(LETTER[0] - 0.9 * inch, 0.45 * inch, f"Page {doc.page}")

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=LETTER, leftMargin=0.9 * inch, rightMargin=0.9 * inch, topMargin=0.8 * inch,
        bottomMargin=0.8 * inch, title="Resume analysis report", author="ResumeAI",
    ).build(story, onFirstPage=footer, onLaterPages=footer)  # fmt: skip
    return buffer.getvalue()
