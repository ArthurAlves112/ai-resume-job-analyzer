from datetime import date

import pytest

from evaluation.evaluate_matching import evaluate
from resumeai import samples
from resumeai.errors import InvalidInputError
from resumeai.matching.engine import WEIGHTS, match
from resumeai.matching.job_parser import parse_job
from resumeai.parsing.loader import build_resume


def test_job_is_parsed_into_structure():
    job = parse_job(samples.JOB)
    assert job.title == "Junior Machine Learning Engineer"
    assert job.min_years == 2
    assert job.degree == "bachelor's"
    assert {"Python", "SQL", "Git"} <= set(job.required_skills)
    assert {"Docker", "AWS", "Airflow"} <= set(job.preferred_skills)
    assert not any("insurance" in r.text.lower() for r in job.requirements)


@pytest.mark.parametrize(
    ("text", "years", "degree"),
    [
        ("Must have 3-5 years of experience with SQL and a Master's degree in statistics for this data role today", 3, "master's"),
        ("Requires 5+ yrs experience. Bachelor's or Master's degree in engineering is required for this position.", 5, "bachelor's"),
        ("We are a 20 person team that needs help with SQL reporting, spreadsheets and customer calls each day.", None, ""),
    ],
)  # fmt: skip
def test_years_and_degree(text, years, degree):
    job = parse_job(text)
    assert (job.min_years, job.degree) == (years, degree)


def test_components_are_transparent(sample_analysis):
    report = sample_analysis.match
    assert sum(c.weight for c in report.components) == pytest.approx(1)
    assert report.score == pytest.approx(100 * sum(c.score * c.weight for c in report.components))
    assert sum(WEIGHTS.values()) == pytest.approx(1)


def test_devops_resume_matches_devops_job():
    """The original app scored this pair 0%."""
    resume = build_resume("x", """Ana Silva
ana@example.com
EXPERIENCE
DevOps Engineer, Contoso
Jan 2019 - Present
- Deployed 40 services to Kubernetes on AWS with Terraform and Docker
- Reduced build time by 35% by redesigning CI/CD pipelines in Jenkins
- Automated server patching across 120 Linux hosts with Ansible
EDUCATION
BS Computer Science, 2018
SKILLS
Kubernetes, Docker, AWS, Terraform, Linux, Python""")  # fmt: skip
    devops = parse_job("DevOps Engineer\nRequirements:\n- Kubernetes and Docker in production\n- AWS and Terraform\n- 3+ years of experience with Linux")
    nurse = parse_job("Registered Nurse\nRequirements:\n- Direct patient care on a surgical ward\n- CPR certification\n- Experience with electronic health records")
    today = date(2026, 1, 1)
    assert match(resume, devops, today).score > 85
    assert match(resume, nurse, today).score < 20


def test_one_alternative_is_enough(sample_resume):
    report = match(sample_resume, parse_job(samples.JOB))
    assert "PyTorch" not in report.missing_required  # "scikit-learn or PyTorch"
    line = next(r for r in report.requirements if "PyTorch" in r.requirement.text)
    assert line.status == "strong"


def test_listed_only_skill_is_partial(sample_resume):
    report = match(sample_resume, parse_job(samples.JOB))
    git = next(r for r in report.requirements if "Git" in r.requirement.skills)
    assert git.status == "partial"
    assert "not shown" in git.reason


def test_missing_degree_and_years_are_gaps(sample_resume):
    job = parse_job("Research Scientist\nRequirements:\n- PhD in statistics required\n- 15+ years of experience with Python modelling work")
    report = match(sample_resume, job, date(2026, 1, 1))
    assert len(report.qualification_gaps) == 2
    assert all(r.status != "strong" for r in report.requirements)


def test_job_without_known_skills_still_scores_on_meaning(sample_resume):
    job = parse_job("Requirements:\n- Ability to juggle flaming torches on a unicycle every evening\n- Must own a circus tent and travel with it")
    report = match(sample_resume, job)
    assert report.score < 40


def test_short_job_is_rejected():
    with pytest.raises(InvalidInputError):
        parse_job("Need Python")


def test_neural_matching_beats_word_overlap():
    """Guards the documented claim. Exact figures are in docs/EVALUATION.md."""
    lexical, hybrid = evaluate("lexical"), evaluate("hybrid")
    assert hybrid["auc"] > 0.75
    assert hybrid["auc"] > lexical["auc"] + 0.2
