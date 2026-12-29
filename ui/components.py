"""Reusable display pieces. All user text is escaped here, in one place."""

from __future__ import annotations

from html import escape as escape

import streamlit as st

from resumeai.models import Check, RequirementMatch, SkillEvidence
from resumeai.optimize.tailor import ResumeDocument
from resumeai.parsing.text import is_bullet, strip_bullet
from ui.theme import BLUE, TRACK

_ICON = {"good": "✓", "warning": "!", "serious": "!", "critical": "✕", "neutral": "·"}
_CHECK = {"pass": ("good", "Pass"), "warn": ("warning", "Improve"), "fail": ("critical", "Fix")}
_MATCH = {"strong": ("good", "Strong"), "partial": ("warning", "Partial"), "missing": ("critical", "Not found")}


def html(content: str) -> None:
    st.html(f'<div class="ra">{content}</div>')


def md(text: str) -> str:
    """Escape user text for use inside Streamlit Markdown labels."""
    return "".join(f"\\{c}" if c in r"\`*_{}[]()#+-.!|$~<>:" else c for c in text)


def page_header(title: str, subtitle: str) -> None:
    html(f'<div class="ra-head"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>')


def chip(label: str, tone: str) -> str:
    return f'<span class="ra-chip {tone}"><span aria-hidden="true">{_ICON[tone]}</span>{escape(label)}</span>'


def steps(states: list[tuple[str, str, str]]) -> None:
    """states: (title, detail, 'done' | 'now' | '')."""
    items = "".join(f'<div role="listitem" class="{s}"><b>{escape(t)}</b>{escape(d)}</div>' for t, d, s in states)
    html(f'<div class="ra-steps" role="list">{items}</div>')


def score_ring(value: float, title: str, band: str, tone: str, detail: str) -> None:
    # Drawn with CSS because st.html removes inline SVG.
    degrees = 3.6 * max(0.0, min(100.0, value))
    html(
        f'<div class="ra-score"><div class="ra-ring" role="img" aria-label="{escape(title)}: {value:.0f} out of 100" '
        f'style="background:conic-gradient({BLUE} {degrees:.1f}deg, {TRACK} 0)"><span>{value:.0f}</span></div>'
        f'<div><div class="t">{escape(title)}</div><div class="b">{chip(band, tone)}</div>'
        f'<div class="d">{escape(detail)}</div></div></div>'
    )


def check_rows(checks: list[Check], examples_each: int = 2) -> None:
    rows = []
    for c in checks:
        tone, label = _CHECK[c.status]
        fix = f'<p class="fix">{escape(c.fix)}</p>' if c.fix else ""
        examples = "".join(f'<div class="ra-quote">{escape(e)}</div>' for e in c.evidence[:examples_each]) if c.status != "pass" else ""
        rows.append(
            f'<div class="ra-row"><div>{chip(label, tone)}</div><div><b>{escape(c.label)}</b>'
            f"<p>{escape(c.detail)}</p>{fix}{examples}</div>"
            f'<div class="pts">{c.earned:.1f} / {c.possible:.0f}</div></div>'
        )
    html("".join(rows))


def requirement_rows(matches: list[RequirementMatch]) -> None:
    rows = []
    for m in matches:
        tone, label = _MATCH[m.status]
        proof = f'<div class="ra-quote">Your resume: {escape(m.evidence)}</div>' if m.evidence else ""
        kind = "Required" if m.requirement.priority == "required" else "Preferred"
        rows.append(
            f'<div class="ra-row"><div>{chip(label, tone)}</div><div><b>{escape(m.requirement.text)}</b>'
            f'<p>{escape(m.reason)}</p>{proof}</div><div class="pts">{kind}</div></div>'
        )
    html("".join(rows))


def tags(items: list[str], style: str = "") -> None:
    html('<div class="ra-tags">' + "".join(f'<span class="ra-tag {style}">{escape(i)}</span>' for i in items) + "</div>")


def skill_tags(skills: list[SkillEvidence]) -> None:
    parts = []
    for s in skills:
        note = f"via {s.inferred_from}" if s.inferred_from else "shown in work" if s.demonstrated else "listed"
        parts.append(f'<span class="ra-tag have">{escape(s.skill)}<small>{escape(note)}</small></span>')
    html(f'<div class="ra-tags">{"".join(parts)}</div>')


def facts(rows: list[tuple[str, str]]) -> None:
    html("".join(f'<div class="ra-fact"><span>{escape(k)}</span><b>{escape(v)}</b></div>' for k, v in rows))


def bullets(items: list[str]) -> None:
    html('<ul class="ra-list">' + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>")


def note(text: str) -> None:
    html(f'<div class="ra-note">{escape(text)}</div>')


def before_after(before: str, after: str) -> None:
    html(
        f'<div class="ra-ba"><div class="a"><small>Current</small>{escape(before)}</div>'
        f'<div class="z"><small>Suggested</small>{escape(after)}</div></div>'
    )


def document_preview(document: ResumeDocument) -> None:
    from resumeai.export.docx_writer import heading_lines

    parts = [f"<h2>{escape(document.name)}</h2>"] if document.name else []
    parts += [f'<div class="c">{escape(line)}</div>' for line in document.header]
    for section in document.sections:
        parts.append(f"<h3>{escape(section.title)}</h3>")
        firsts = heading_lines(section)
        for line in section.lines:
            if is_bullet(line):
                parts.append(f'<p class="li">• {escape(strip_bullet(line))}</p>')
            else:
                parts.append(f'<p class="{"h" if line in firsts else ""}">{escape(line)}</p>')
    html(f'<div class="ra-doc" tabindex="0" aria-label="Resume preview">{"".join(parts)}</div>')


def diff(lines: list[tuple[str, str]]) -> None:
    style = {"+": "p", "-": "m", " ": "s"}
    sign = {"+": "+", "-": "−", " ": "\u2007"}
    html(
        '<div class="ra-diff" tabindex="0">'
        + "".join(f'<div class="{style[k]}">{sign[k]} {escape(t)}</div>' for k, t in lines)
        + "</div>"
    )


def raw_text(text: str) -> None:
    html(f'<div class="ra-raw" tabindex="0">{escape(text)}</div>')
