"""Resume against job: score, skills, requirements and evidence."""

import streamlit as st

from resumeai.matching.engine import match_band
from ui import charts, state
from ui import components as c

version = state.require_resume()
analysis = version.analysis
c.page_header("Job match", "How well your resume supports what this posting asks for, with the evidence behind each result.")
if analysis.match is None:
    with st.container(border=True, key="card_nojob"):
        st.subheader("Add a job description")
        text = st.text_area("Job description", height=260, key="match_job", placeholder="Paste the whole posting.")
        if st.button("Compare", type="primary", key="match_compare"):
            with state.friendly_errors():
                state.set_job(text)
                st.rerun()
    st.stop()

job, match = analysis.job, analysis.match
left, right = st.columns([2, 3])
band, tone = match_band(match.score)
with left, st.container(border=True, key="card_score", height="stretch"):
    c.score_ring(match.score, job.title or "Job match", band, tone, "Overlap between two texts. Not a prediction of being hired.")
with right, st.container(border=True, key="card_components", height="stretch"):
    charts.component_bars(match.components, "match_components")
c.note("Percentages in brackets show each part's share of the score. Parts the posting does not mention are left out.")

with st.container(border=True, key="card_recommend"):
    st.subheader("How to improve this match")
    c.bullets(match.recommendations)

skills, requirements, evidence, posting = st.tabs(["Skills", "Requirements", "Strongest evidence", "About the job"])
with skills:
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader(f"Found ({len(match.matched_skills)})")
        if match.matched_skills:
            c.skill_tags(match.matched_skills)
        else:
            st.write("None of the skills we recognize in this posting appear in your resume.")
        st.subheader(f"Missing, required ({len(match.missing_required)})")
        if match.missing_required:
            c.tags(match.missing_required, "miss")
        else:
            st.write("None.")
        if match.missing_preferred:
            st.subheader(f"Missing, preferred ({len(match.missing_preferred)})")
            c.tags(match.missing_preferred, "miss")
        if job.keywords:
            st.subheader("Other recurring terms")
            c.facts([("In your resume", ", ".join(match.matched_keywords) or "None"),
                     ("Not in your resume", ", ".join(match.missing_keywords) or "None")])  # fmt: skip
    with right:
        st.subheader("Coverage by category")
        found = [s.skill for s in match.matched_skills]
        missing = [*match.missing_required, *match.missing_preferred]
        if found or missing:
            charts.skill_coverage(found, missing, "skill_coverage")
with requirements:
    if match.requirements:
        c.requirement_rows(match.requirements)
    else:
        st.write("No explicit requirements were recognized. Paste the full posting, including its requirements section.")
with evidence:
    st.write("Your statements that best support this job. Lead with these.")
    if match.top_evidence:
        c.html("".join(
            f'<div class="ra-row"><div>{c.chip(f"{score:.0%} similar", "neutral")}</div><div><b>{c.escape(bullet)}</b>'
            f"<p>Closest to: {c.escape(target)}</p></div><div></div></div>"
            for bullet, score, target in match.top_evidence
        ))  # fmt: skip
    else:
        st.write("No statement was close to this posting's requirements.")
with posting:
    c.facts([
        ("Title", job.title or "Not stated"),
        ("Experience asked", f"{job.min_years:g}+ years" if job.min_years else "Not stated"),
        ("Your dated experience", f"About {match.years_detected:g} years" if match.years_detected else "Not found"),
        ("Minimum degree", job.degree.capitalize() or "Not stated"),
        ("Certifications", ", ".join(job.certifications) or "None mentioned"),
        ("Requirements read", str(len(job.requirements))), ("Responsibilities read", str(len(job.responsibilities))),
        ("Comparison method", match.backend),
    ])  # fmt: skip
    with st.expander("Posting text"):
        c.raw_text(job.text)
