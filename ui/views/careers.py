"""Roles whose typical skills overlap with the resume."""

import streamlit as st

from resumeai.career import role_profiles, suggest_careers
from resumeai.matching.engine import resume_skills
from ui import charts, state
from ui import components as c

version = state.require_resume()
c.page_header("Career paths", "Roles whose typical skills overlap with yours, and what to learn next.")
matches = suggest_careers(version.analysis.resume)
if not matches:
    st.info("Too few recognized skills to suggest roles. Add a skills section to your resume.", icon=":material/info:")
    st.stop()

with st.container(border=True, key="card_roles"):
    st.subheader("Skill overlap by role")
    charts.percent_bars([(m.role, m.overlap, f"{len(m.have)} typical skills found") for m in matches], "career_chart")
left, right = st.columns(2)
for i, m in enumerate(matches[:6]):
    with (left if i % 2 == 0 else right), st.container(border=True, key=f"card_role_{i}"):
        st.subheader(m.role)
        st.write(m.about)
        c.note("You have")
        c.tags(m.have, "have")
        if m.next_skills:
            c.note("Worth learning next")
            c.tags(m.next_skills, "miss")

st.subheader("Your skills by category")
groups: dict[str, list[str]] = {}
for skill in resume_skills(version.analysis.resume).values():
    if not skill.inferred_from:
        groups.setdefault(skill.category, []).append(skill.skill)
c.facts([(category, ", ".join(names)) for category, names in sorted(groups.items(), key=lambda g: -len(g[1]))])
c.note(f"Based on {len(role_profiles())} hand-written role profiles. This is a prompt for exploration, not career advice or labor-market data.")
