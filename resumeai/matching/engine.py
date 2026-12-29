"""Explainable resume-to-job matching.

The score is a weighted average of up to five components. When a posting gives
no information for a component (no degree mentioned, say), that component is
dropped and its weight is shared among the rest, so nobody gains or loses points
for something the employer never asked about.
"""

from __future__ import annotations

import re
from datetime import date

from resumeai.matching.job_parser import DEGREE_RANK, minimum_degree, minimum_years, parse_degree
from resumeai.models import (
    JobProfile,
    MatchReport,
    ParsedResume,
    Requirement,
    RequirementMatch,
    ScoreComponent,
    SkillEvidence,
)  # fmt: skip
from resumeai.nlp.embeddings import get_embedder, similarity
from resumeai.nlp.skills import category_of, extract_skills, inferred_skills
from resumeai.parsing.sections import achievement_lines
from resumeai.parsing.text import is_bullet, strip_bullet, years_of_experience

WEIGHTS = {
    "Required skills": 0.45, "Requirement evidence": 0.25, "Preferred skills": 0.10,
    "Experience and education": 0.10, "Keywords": 0.10,
}  # fmt: skip
# Credit for a skill depends on how well the resume backs it up.
CREDIT_DEMONSTRATED, CREDIT_LISTED, CREDIT_INFERRED = 1.0, 0.85, 0.7
# Set from the development half of evaluation/pairs.json; see docs/EVALUATION.md.
STRONG_EVIDENCE, PARTIAL_EVIDENCE = 0.40, 0.30


def resume_skills(resume: ParsedResume) -> dict[str, SkillEvidence]:
    """Every skill the resume supports, with where it was found."""
    demonstrated = set(extract_skills("\n".join(b for _, b in achievement_lines(resume.sections))))
    for section in resume.sections:
        if section.kind in {"experience", "projects"}:
            demonstrated |= set(extract_skills(section.text))
    listed = {s for sec in resume.sections if sec.kind == "skills" for s in extract_skills(sec.text)}
    explicit = extract_skills(resume.text)
    out = {s: SkillEvidence(s, category_of(s), s in demonstrated, s in listed) for s in explicit}
    for skill, source in inferred_skills(explicit).items():
        out[skill] = SkillEvidence(skill, category_of(skill), inferred_from=source)
    return out


def _credit(evidence: SkillEvidence | None) -> float:
    if evidence is None:
        return 0.0
    if evidence.inferred_from:
        return CREDIT_INFERRED
    return CREDIT_DEMONSTRATED if evidence.demonstrated else CREDIT_LISTED


def _coverage(skills: list[str], have: dict[str, SkillEvidence]) -> float:
    return sum(_credit(have.get(s)) for s in skills) / len(skills)


def _resolve_alternatives(
    skills: list[str], job: JobProfile, have: dict[str, SkillEvidence]
) -> list[str]:
    """Collapse 'A or B' groups so holding one option is never penalised.

    Holding any option drops the others; holding none keeps only the first, so a
    single unmet choice counts once.
    """
    drop: set[str] = set()
    fixed = {s for r in job.requirements if not r.any_of for s in r.skills}
    for requirement in job.requirements:
        if not requirement.any_of:
            continue
        held = [s for s in requirement.skills if s in have]
        keep = set(held) or {requirement.skills[0]}
        drop |= {s for s in requirement.skills if s not in keep and s not in fixed}
    return [s for s in skills if s not in drop]


def evidence_lines(resume: ParsedResume) -> list[str]:
    """Lines that can serve as proof: achievements first, then everything else."""
    lines = [b for _, b in achievement_lines(resume.sections)]
    for section in resume.sections:
        if section.kind in {"header", "references", "interests"}:
            continue
        for line in section.lines:
            clean = strip_bullet(line) if is_bullet(line) else line
            if len(clean.split()) >= 3 or section.kind == "skills":
                lines.append(clean)
    return list(dict.fromkeys(lines))


def requirement_score(requirement: str, line: str, cosine: float) -> float:
    """Similarity in meaning, raised when the line names a requested skill.

    Overlap can only raise the score: a paraphrase that names no tool should not
    be marked down. (An earlier version averaged the two and lost recall.)
    """
    wanted = extract_skills(requirement)
    if not wanted:
        return cosine
    explicit = extract_skills(line)
    offered = set(explicit) | set(inferred_skills(explicit))
    overlap = sum(s in offered for s in wanted) / len(wanted)
    return max(cosine, 0.55 * cosine + 0.45 * overlap)


def _match_requirements(
    requirements: list[Requirement],
    resume: ParsedResume,
    have: dict[str, SkillEvidence],
    years: float | None,
) -> list[RequirementMatch]:
    lines = evidence_lines(resume)
    cosines = similarity([r.text for r in requirements], lines)
    skill_lines = {
        strip_bullet(line) if is_bullet(line) else line
        for s in resume.sections if s.kind == "skills" for line in s.lines
    }  # fmt: skip
    # A bare skills list is weaker proof than a line describing real work.
    weight = [0.85 if line in skill_lines else 1.0 for line in lines]
    degree_line = _degree_line(resume)
    results = []
    for row, req in enumerate(requirements):
        scores = [requirement_score(req.text, line, float(cosines[row, i])) * weight[i] for i, line in enumerate(lines)]
        best = max(range(len(lines)), key=scores.__getitem__) if lines else -1
        value = scores[best] if lines else 0.0
        found = [s for s in req.skills if s in have]
        lacking = [s for s in req.skills if s not in have]
        if req.skills:
            # Named skills are checkable facts, so they set the ceiling and the floor.
            coverage = (1.0 if found else 0.0) if req.any_of else len(found) / len(req.skills)
            if coverage == 0:
                status = "missing"
            elif coverage >= 0.75 and any(have[s].demonstrated for s in found):
                status = "strong"
            else:
                status = "partial"
            reason = " ".join(
                part for part in (
                    f"Found: {', '.join(found)}." if found else "",
                    "" if not lacking else f"Alternatives not needed: {', '.join(lacking)}." if req.any_of and found
                    else f"Not found: {', '.join(lacking)}.",
                    "Listed, but not shown in your work." if status == "partial" and not lacking else "",
                ) if part
            )  # fmt: skip
        else:
            status = "strong" if value >= STRONG_EVIDENCE else "partial" if value >= PARTIAL_EVIDENCE else "missing"
            reason = {
                "strong": "A line in your resume is close in meaning.",
                "partial": "The closest line is only loosely related.",
                "missing": "Nothing in your resume is close in meaning.",
            }[status]
        show = status != "missing" and best >= 0 and value >= 0.25
        evidence = lines[best] if show else ""

        # Degrees and years are facts we can check, so they override similarity.
        needed_degree, needed_years = minimum_degree(req.text), minimum_years(req.text)
        if needed_degree and not needed_years:
            met = DEGREE_RANK[parse_degree(degree_line)] >= DEGREE_RANK[needed_degree]
            status, evidence = ("strong", degree_line) if met else ("missing", "")
            reason = (
                "Degree level found. Check the field of study yourself." if met
                else "No matching degree level was recognized."
            )  # fmt: skip
        elif needed_years:
            enough = years is not None and years >= needed_years
            if (status == "strong" and not enough) or (status == "missing" and enough):
                status = "partial"
            evidence = ""
            total = "No dated work experience found" if years is None else f"Dated roles total about {years:g} years"
            reason = f"{total} (asked: {needed_years}+). {reason if req.skills else 'Check that the field matches.'}"
        results.append(
            RequirementMatch(req, status, round(value, 3), evidence, reason)  # type: ignore[arg-type]
        )
    return results


def _degree_line(resume: ParsedResume) -> str:
    """The education line naming the highest degree."""
    lines = [line for s in resume.sections if s.kind == "education" for line in s.lines]
    return max(lines, key=lambda line: DEGREE_RANK[parse_degree(line)], default="")


def _dated_years(resume: ParsedResume, today: date | None) -> float | None:
    text = "\n".join(s.text for s in resume.sections if s.kind == "experience")
    return years_of_experience(text, today) if text else None


def _keyword_split(keywords: list[str], text: str) -> tuple[list[str], list[str]]:
    lowered = text.lower()

    def present(keyword: str) -> bool:
        words = [re.escape(re.sub(r"(?:ies|es|s|ing|ed)$", "", w) or w) for w in keyword.split()]
        return re.search(r"\b" + r"\w*[\s-]+".join(words), lowered) is not None

    return [k for k in keywords if present(k)], [k for k in keywords if not present(k)]


def _qualifications(
    job: JobProfile, resume: ParsedResume, years: float | None
) -> tuple[float | None, list[str], str]:
    parts, gaps, notes = [], [], []
    if job.min_years:
        if years is None:
            parts.append(0.0)
            gaps.append(
                f"The posting asks for {job.min_years:g}+ years. No dated work experience was found "
                "in your resume, so this could not be confirmed."
            )
        else:
            parts.append(min(1.0, years / job.min_years))
            notes.append(f"about {years:g} of {job.min_years:g} years")
            if years < job.min_years:
                gaps.append(
                    f"The posting asks for {job.min_years:g}+ years; your dated roles add up to about {years:g}."
                )
    if job.degree:
        education = "\n".join(s.text for s in resume.sections if s.kind == "education")
        held = parse_degree(education)
        met = DEGREE_RANK[held] >= DEGREE_RANK[job.degree]
        in_progress = re.search(r"expected|in progress|candidate|present|anticipated", education, re.I)
        parts.append(1.0 if met else 0.0)
        article = "an" if job.degree[0] in "aeiou" else "a"
        name = "high school diploma" if job.degree == "high school" else f"{job.degree} degree"
        notes.append(f"{name} {'found' if met else 'not found'}")
        if not met:
            gaps.append(f"The posting asks for {article} {name}; none was recognized in your education section.")
        elif in_progress:
            gaps.append("Your degree looks to be in progress. Check that the posting accepts current students.")
    for certificate in job.certifications:
        if certificate.lower() not in resume.text.lower():
            gaps.append(f"Certification mentioned in the posting but not in your resume: {certificate}.")
    if not parts:
        return None, gaps, ""
    return sum(parts) / len(parts), gaps, "; ".join(notes) or "could not be confirmed"


def _recommend(
    job: JobProfile, have: dict[str, SkillEvidence], missing: list[str], preferred: list[str],
    keywords: list[str], requirements: list[RequirementMatch], gaps: list[str],
) -> list[str]:  # fmt: skip
    tips = []
    undemonstrated = [
        s for s in job.required_skills
        if s in have and not have[s].demonstrated and not have[s].inferred_from
        and have[s].category != "Professional skills"
    ]  # fmt: skip
    inferred = [s for s in job.required_skills if s in have and have[s].inferred_from]
    if undemonstrated:
        tips.append(
            f"Show {', '.join(undemonstrated[:4])} in action. You list "
            f"{'it' if len(undemonstrated) == 1 else 'them'}, but no role or project mentions using "
            f"{'it' if len(undemonstrated) == 1 else 'them'}."
        )
    for skill in inferred[:3]:
        tips.append(f"Name {skill} explicitly. It is only implied by {have[skill].inferred_from}, and keyword filters look for the exact term.")
    if missing:
        tips.append(
            f"Required skills not found: {', '.join(missing[:6])}. Add any you genuinely have, "
            "with a line showing how you used it. For the rest, a small project is honest evidence."
        )
    unproven = [r for r in requirements if r.status == "missing" and r.requirement.priority == "required" and not r.requirement.skills]
    for match in unproven[:2]:
        tips.append(f"Nothing in your resume speaks to: \"{match.requirement.text}\". If you have done this, add a bullet about it.")
    if preferred:
        tips.append(f"Preferred extras you could mention if true: {', '.join(preferred[:5])}.")
    if keywords:
        tips.append(f"The posting repeats these terms: {', '.join(keywords[:5])}. Use the same wording where it honestly fits.")
    tips.extend(gaps[:3])
    return tips or ["Your resume covers what this posting asks for. Tailor your summary to the role and apply."]


def match(resume: ParsedResume, job: JobProfile, today: date | None = None) -> MatchReport:
    have = resume_skills(resume)
    years = _dated_years(resume, today)
    requirements = _match_requirements(job.requirements, resume, have, years)
    matched_kw, missing_kw = _keyword_split(job.keywords, resume.text)
    qualification, gaps, qualification_note = _qualifications(job, resume, years)

    required = _resolve_alternatives(job.required_skills, job, have)
    preferred = _resolve_alternatives(job.preferred_skills, job, have)

    raw: list[tuple[str, float, str]] = []
    if required:
        n = sum(s in have for s in required)
        raw.append(("Required skills", _coverage(required, have),
                    f"{n} of {len(required)} found. Skills shown in your work earn full credit, "
                    "listed-only 85%, implied 70%."))  # fmt: skip
    if requirements:
        weights = {"required": 1.0, "preferred": 0.5}
        total = sum(weights[r.requirement.priority] for r in requirements)
        credit = {"strong": 1.0, "partial": 0.5, "missing": 0.0}
        value = sum(weights[r.requirement.priority] * credit[r.status] for r in requirements) / total
        raw.append(("Requirement evidence", value,
                    f"{sum(r.status == 'strong' for r in requirements)} strong and "
                    f"{sum(r.status == 'partial' for r in requirements)} partial of {len(requirements)} requirements."))  # fmt: skip
    if preferred:
        n = sum(s in have for s in preferred)
        raw.append(("Preferred skills", _coverage(preferred, have),
                    f"{n} of {len(preferred)} found."))  # fmt: skip
    if qualification is not None:
        raw.append(("Experience and education", qualification, qualification_note[:1].upper() + qualification_note[1:] + "."))
    if len(job.keywords) >= 3:  # one or two terms are too noisy to score
        raw.append(("Keywords", len(matched_kw) / len(job.keywords),
                    f"{len(matched_kw)} of {len(job.keywords)} recurring terms found."))  # fmt: skip

    total_weight = sum(WEIGHTS[name] for name, _, _ in raw) or 1.0
    components = [ScoreComponent(n, v, WEIGHTS[n] / total_weight, why) for n, v, why in raw]

    achievements = [b for _, b in achievement_lines(resume.sections)]
    targets = [r.text for r in job.requirements] + job.responsibilities
    top: list[tuple[str, float, str]] = []
    if achievements and targets:
        cosines = similarity(achievements, targets)
        for i, bullet in enumerate(achievements):
            scores = [requirement_score(t, bullet, float(cosines[i, j])) for j, t in enumerate(targets)]
            j = max(range(len(targets)), key=scores.__getitem__)
            top.append((bullet, round(scores[j], 3), targets[j]))
        top = sorted((t for t in top if t[1] >= 0.25), key=lambda t: -t[1])[:5]

    missing_required = [s for s in required if s not in have]
    missing_preferred = [s for s in preferred if s not in have]
    return MatchReport(
        score=100 * sum(c.score * c.weight for c in components),
        components=components,
        matched_skills=[have[s] for s in [*required, *preferred] if s in have],
        missing_required=missing_required,
        missing_preferred=missing_preferred,
        matched_keywords=matched_kw,
        missing_keywords=missing_kw,
        requirements=requirements,
        top_evidence=top,
        qualification_gaps=gaps,
        recommendations=_recommend(job, have, missing_required, missing_preferred, missing_kw, requirements, gaps),
        years_detected=years,
        backend=get_embedder().name,
    )


def match_band(score: float) -> tuple[str, str]:
    score = round(score)
    if score >= 75:
        return "Strong match", "good"
    if score >= 55:
        return "Promising match", "warning"
    if score >= 35:
        return "Partial match", "serious"
    return "Weak match", "critical"


