import json

import pytest

from resumeai import samples
from resumeai.career import suggest_careers
from resumeai.errors import InvalidFileError
from resumeai.export.pdf_writer import unsupported_characters
from resumeai.export.report import report_pdf, report_text
from resumeai.optimize.rewriter import review_bullets
from resumeai.optimize.tailor import Edits
from resumeai.parsing.loader import build_resume, load_resume
from resumeai.pipeline import optimize, run_analysis, run_batch
from resumeai.security import csv_cell, safe_filename
from resumeai.workspace import Workspace, compare


def squash(text):
    return "".join(text.split()).lower()


def test_exports_round_trip_through_our_own_scanner(sample_resume, sample_analysis):
    edits = Edits({r.original: r.rewrite for r in review_bullets(sample_resume)})
    result = optimize(sample_resume, edits, sample_analysis.job)
    word, pdf = load_resume("o.docx", result.docx), load_resume("o.pdf", result.pdf)
    assert squash(word.text) == squash(pdf.text) == squash(result.document.to_text())
    for parsed in (word, pdf):
        assert parsed.contact == sample_resume.contact
        assert not parsed.layout.multi_column and not parsed.layout.tables
    assert compare(sample_analysis, result.analysis).ats_after > compare(sample_analysis, result.analysis).ats_before


def test_header_contact_details_are_recovered(tricky_docx):
    result = optimize(load_resume("lee.docx", tricky_docx), Edits())
    assert "lee.chen@example.com" in result.document.to_text()
    assert not result.analysis.resume.layout.header_footer_text


def test_accents_work_and_unsupported_scripts_fall_back_to_docx():
    accented = build_resume("x", samples.RESUME.replace("Jordan Rivera\n", "José Muñoz\n"))
    assert "José Muñoz" in load_resume("a.pdf", optimize(accented, Edits()).pdf).text
    chinese = build_resume("x", samples.RESUME.replace("Movie Recommender", "电影推荐"))
    result = optimize(chinese, Edits())
    assert result.pdf is None and "电影推荐" in load_resume("a.docx", result.docx).text
    assert not unsupported_characters("Zoë Łukasz • – ’")


def test_markup_in_text_is_not_interpreted():
    resume = build_resume("x", samples.RESUME.replace("Movie Recommender", "<b>Tom & Jerry</b> <font>"))
    assert "<b>Tom & Jerry</b>" in load_resume("a.pdf", optimize(resume, Edits()).pdf).text


def test_reports(sample_analysis):
    a = sample_analysis
    text = report_text(a.resume, a.ats, a.job, a.match, review_bullets(a.resume))
    assert f"JOB MATCH FOR JUNIOR MACHINE LEARNING ENGINEER: {a.match.score:.0f} / 100" in text
    assert "does not reproduce any vendor's system" in text
    assert report_pdf(a.resume, a.ats, a.job, a.match).startswith(b"%PDF")
    assert report_text(a.resume, a.ats)  # works without a job


def test_workspace_round_trip_recomputes_scores(sample_analysis):
    space = Workspace()
    space.add("first", sample_analysis, "sample")
    space.add("first", sample_analysis, "sample")  # identical content is not duplicated
    assert len(space.versions) == 1
    restored = Workspace()
    assert restored.import_json(space.export_json().encode()) == 1
    assert restored.versions[0].analysis.ats.score == pytest.approx(sample_analysis.ats.score)


@pytest.mark.parametrize(
    "data",
    [b"", b"not json", b"[]", b'{"format": "other"}', b"\xff\xfe", b"[" * 100_000,
     json.dumps({"format": "resumeai-workspace", "versions": [{"label": 1}]}).encode(),
     json.dumps({"format": "resumeai-workspace", "versions": 5}).encode()],
)  # fmt: skip
def test_bad_workspace_files(data):
    with pytest.raises(InvalidFileError):
        Workspace().import_json(data)


def test_batch_isolates_failures(two_column_pdf):
    rows = run_batch([("bad.pdf", b"%PDF-nope"), ("good.pdf", two_column_pdf)])
    assert [r.filename for r in rows] == ["good.pdf", "bad.pdf"]
    assert rows[1].error and rows[1].analysis is None


def test_careers_reflect_skills(sample_resume):
    roles = [c.role for c in suggest_careers(sample_resume)]
    assert roles[0] == "Data Analyst"
    assert "Healthcare Assistant" not in roles


def test_output_sanitising():
    assert csv_cell("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert safe_filename("../../etc/pass wd.pdf") == "etcpass_wd"
    assert safe_filename("???.pdf") == "resume"


def test_analysis_without_job(sample_resume):
    result = run_analysis(sample_resume)
    assert result.job is None and result.match is None


def test_diff_ignores_cosmetic_changes(sample_resume, sample_analysis):
    result = optimize(sample_resume, Edits(), sample_analysis.job)
    assert all(kind == " " for kind, _ in compare(sample_analysis, result.analysis).diff)
