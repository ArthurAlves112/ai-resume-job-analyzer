"""Every check behind the ATS readiness score."""

import streamlit as st

from resumeai.ats.analyzer import headline
from ui import charts, state
from ui import components as c

version = state.require_resume()
report, resume = version.analysis.ats, version.analysis.resume

c.page_header("ATS scan", "Each point below comes from a specific, published check. Fix the largest losses first.")

left, right = st.columns([2, 3])
band, tone = headline(report.score)
with left, st.container(border=True, key="card_score", height="stretch"):
    c.score_ring(report.score, "ATS readiness", band, tone, f"{sum(x.earned for x in report.checks):.0f} of "
                 f"{sum(x.possible for x in report.checks):.0f} available points.")  # fmt: skip
with right, st.container(border=True, key="card_categories", height="stretch"):
    charts.percent_bars(
        [(name, 100 * e / p, f"{e:.1f} of {p:.0f} points") for name, (e, p) in report.categories().items()], "scan_categories"
    )
for message in report.skipped:
    st.info(message, icon=":material/info:")

shown = st.segmented_control("Show", ["Needs attention", "All checks"], default="Needs attention", key="ats_filter")
for category in report.categories():
    checks = [x for x in report.checks if x.category == category and (shown == "All checks" or x.status != "pass")]
    if checks:
        with st.container(border=True, key=f"card_{category.replace(' ', '_')}"):
            st.subheader(category)
            c.check_rows(checks)
if shown != "All checks" and not report.issues():
    st.success("Every check passed.", icon=":material/check:")

st.subheader("What a parser sees")
st.write("If text is missing or out of order here, an automated system may have the same problem.")
views = ["Detected sections", "Our reading order"]
raw = st.session_state.raw_views.get(version.id)
tabs = st.tabs([*views, "Basic extractor"] if raw else views)
with tabs[0]:
    for section in resume.sections:
        title = "Top of resume" if section.kind == "header" else c.md(section.title)
        with st.expander(f"{title} ({len(section.lines)} lines)"):
            c.raw_text(section.text or "(empty)")
with tabs[1]:
    c.raw_text(resume.text)
if raw:
    with tabs[2]:
        c.note("Output of a simple, layout-unaware PDF reader. Compare it with our reading order to spot mixed-up columns.")
        c.raw_text(raw)
c.note("This rubric reflects common guidance on machine-readable resumes. It does not reproduce any vendor's ATS or guarantee a result.")
