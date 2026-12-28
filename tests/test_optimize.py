import pytest

from resumeai import samples
from resumeai.optimize.fact_guard import violations
from resumeai.optimize.rewriter import draft_summary, review_bullets, rewrite_bullet, skills_to_highlight
from resumeai.optimize.tailor import Edits, build_document
from resumeai.parsing.loader import build_resume


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Responsible for managing and training a team of 5", "Managed and trained a team of 5"),
        ("Responsible for hiring, onboarding and training staff", "Hired, onboarded and trained staff"),
        ("Responsible for inventory management across 3 stores", "Managed inventory across 3 stores"),
        ("Was tasked with preparing reports in order to support finance", "Prepared reports to support finance"),
        ("Helped build a mobile app", "Contributed to building a mobile app"),  # never "Built"
        ("Assisted with event setup", "Supported event setup"),
        ("Responsible for the design of posters", "Designed posters"),
        # No clean conversion exists, so the text is left alone.
        ("Responsible for marketing campaigns", "Responsible for marketing campaigns"),
        ("Responsible for running reports, filing and scheduling", "Responsible for running reports, filing and scheduling"),
        ("Built a churn model with 92% recall", "Built a churn model with 92% recall"),
    ],
)  # fmt: skip
def test_rewrites(before, after):
    assert rewrite_bullet(before).rewrite == after


@pytest.mark.parametrize(
    ("original", "rewrite"),
    [
        ("Cleaned data", "Cleaned data for 10,000 users"),
        ("Cleaned data", "Cleaned data with Python"),
        ("Helped the sales team", "Led the sales team"),
        ("Cut costs by 12%", "Cut costs"),
        ("Worked on a website", "Increased website revenue"),
    ],
)
def test_fact_guard_blocks_invented_claims(original, rewrite):
    assert violations(original, rewrite)


def test_every_automatic_rewrite_passes_the_guard(sample_resume):
    reviews = review_bullets(sample_resume)
    assert any(r.changed for r in reviews)
    assert all(not violations(r.original, r.rewrite) for r in reviews)


def test_summary_uses_only_resume_facts(sample_resume, sample_analysis):
    import re

    summary = draft_summary(sample_resume, sample_analysis.job, 6.5)
    numbers = set(re.findall(r"\d+(?:\.\d+)?", summary)) - {"6.5"}
    assert all(n in sample_resume.text for n in numbers)
    assert "PyTorch" not in summary and "Docker" not in summary  # wanted by the job, absent from resume


def test_missing_skills_need_confirmation(sample_resume, sample_analysis):
    groups = skills_to_highlight(sample_resume, sample_analysis.job)
    assert "Docker" in groups["confirm"]
    assert "Docker" not in groups["add_to_skills"]


def test_nothing_changes_without_approval(sample_resume):
    text = build_document(sample_resume).to_text()
    assert "Responsible for building weekly sales reports" in text
    assert "Motivated data analyst" in text


def test_edits_and_tailoring(sample_resume, sample_analysis):
    edits = Edits(
        bullets={"Assisted with inventory tracking across 3 warehouses": "Supported inventory tracking across 3 warehouses"},
        summary="New summary.", add_skills=["Forecasting", "Python"], prioritize_skills=True, reorder_bullets=True,
    )  # fmt: skip
    document = build_document(sample_resume, edits, sample_analysis.job)
    text = document.to_text()
    assert "Supported inventory tracking" in text and "Assisted with" not in text
    skills = next(s for s in document.sections if s.kind == "skills").lines[0]
    assert skills.index("Python") < skills.index("Excel")  # wanted by the job
    assert skills.count("Python") == 1 and skills.endswith("Forecasting")
    # Reordering never loses or moves a bullet between jobs.
    experience = next(s for s in document.sections if s.kind == "experience")
    assert sorted(line for line in experience.lines if "Trained 6" in line)
    second_job = experience.lines.index("Operations Assistant, Contoso Logistics")
    assert next(i for i, line in enumerate(experience.lines) if "Trained 6" in line) > second_job
    assert experience.lines[2].startswith("• Developed a demand forecast")


def test_grouped_skills_with_parentheses_are_left_alone(sample_analysis):
    text = samples.RESUME.replace("Excel, Tableau, Python, SQL", "Cloud: AWS (S3, EC2), Python, SQL")
    document = build_document(build_resume("x", text), Edits(prioritize_skills=True), sample_analysis.job)
    assert "AWS (S3, EC2)" in document.to_text()
