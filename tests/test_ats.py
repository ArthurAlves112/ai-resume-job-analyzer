import pytest

from resumeai import samples
from resumeai.ats.analyzer import analyze, comparable_scores
from resumeai.models import LayoutSignals
from resumeai.parsing.loader import build_resume, load_resume


def status(report, check_id):
    return next(c.status for c in report.checks if c.id == check_id)


def test_score_is_exactly_the_sum_of_its_checks(sample_resume):
    report = analyze(sample_resume)
    earned, possible = sum(c.earned for c in report.checks), sum(c.possible for c in report.checks)
    assert report.score == pytest.approx(100 * earned / possible)
    assert all(0 <= c.earned <= c.possible for c in report.checks)
    assert all(c.fix for c in report.checks if c.status != "pass")


def test_keyword_stuffing_no_longer_scores_well():
    """The original app scored this text 100%."""
    report = analyze(build_resume("x", "email summary education experience skills " * 10))
    assert report.score < 35


def test_layout_checks_are_skipped_for_pasted_text(sample_resume):
    report = analyze(sample_resume)
    assert "File parsing" not in report.categories()
    assert report.skipped


def test_layout_problems_are_reported(tricky_docx, two_column_pdf):
    word = analyze(load_resume("lee.docx", tricky_docx))
    assert [status(word, i) for i in ("columns", "tables", "textboxes", "header")] == ["fail", "warn", "fail", "fail"]
    assert status(analyze(load_resume("m.pdf", two_column_pdf)), "columns") == "fail"


def test_substrings_are_not_verbs():
    """The original app accepted 'misled' as the strong verb 'led'."""
    text = samples.RESUME.replace("- Created a Streamlit", "- Misled a Streamlit")
    before, after = analyze(build_resume("a", samples.RESUME)), analyze(build_resume("b", text))
    verbs = [next(c for c in r.checks if c.id == "verbs") for r in (before, after)]
    assert verbs[1].earned < verbs[0].earned


def test_before_after_uses_shared_checks_only(sample_resume):
    pasted = analyze(sample_resume)
    filed = analyze(build_resume("x", samples.RESUME, LayoutSignals(file_type="docx", min_font_size=11)))
    assert filed.score > pasted.score  # the layout points alone raise it
    before, after = comparable_scores(pasted, filed)
    assert before == pytest.approx(after)
