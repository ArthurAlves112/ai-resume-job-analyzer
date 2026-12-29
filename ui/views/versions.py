"""Saved versions: history, comparison, backup."""

import streamlit as st

from resumeai.workspace import compare
from ui import charts, state
from ui import components as c

c.page_header("Versions", "Track how your resume changes and compare any two versions side by side.")
space = state.workspace()
ORIGIN = {"upload": "Uploaded", "paste": "Pasted", "sample": "Sample", "optimized": "Optimized"}

if space.versions:
    if len(space.versions) > 1:
        with st.container(border=True, key="card_history"):
            st.subheader("Score history")
            charts.history(space.versions, "history")
            c.note("Pasted text skips the layout checks, so compare it with uploaded files using the comparison below.")
    st.dataframe(
        [{"Version": f"v{i}", "Name": v.label, "Source": ORIGIN.get(v.origin, v.origin), "Added (UTC)": v.created[:16].replace("T", " "),
          "ATS readiness": round(v.analysis.ats.score), "Job match": round(v.analysis.match.score) if v.analysis.match else None}
         for i, v in enumerate(space.versions, 1)],
        hide_index=True, width="stretch",
        column_config={k: st.column_config.ProgressColumn(k, min_value=0, max_value=100, format="%d") for k in ("ATS readiness", "Job match")},
    )  # fmt: skip

if len(space.versions) > 1:
    st.subheader("Compare two versions")
    ids = [v.id for v in space.versions]
    left, right = st.columns(2)
    old = left.selectbox("Before", ids, index=0, format_func=lambda i: space.get(i).label, key="cmp_old")
    new = right.selectbox("After", ids, index=len(ids) - 1, format_func=lambda i: space.get(i).label, key="cmp_new")
    if old == new:
        st.info("Choose two different versions.", icon=":material/info:")
    else:
        result = compare(space.get(old).analysis, space.get(new).analysis)
        a, b, d = st.columns(3)
        a.metric("ATS readiness (shared checks)", f"{result.ats_after:.0f}", f"{result.ats_after - result.ats_before:+.0f}", border=True)
        if result.match_delta is not None:
            b.metric("Job match", f"{space.get(new).analysis.match.score:.0f}", f"{result.match_delta:+.0f}", border=True)
        d.metric("Skills added / removed", f"{len(result.skills_added)} / {len(result.skills_removed)}", border=True)
        words = {"pass": "Pass", "warn": "Improve", "fail": "Fix"}
        rows = [(label, f"{words[x]} → {words[y]}") for label, x, y in result.checks]
        if result.skills_added:
            rows.append(("Skills added", ", ".join(result.skills_added)))
        if result.skills_removed:
            rows.append(("Skills no longer mentioned", ", ".join(result.skills_removed)))
        if rows:
            with st.container(border=True, key="card_changes"):
                st.subheader("What changed")
                c.facts(rows)
        st.subheader("Text changes")
        c.diff(result.diff)
elif space.versions:
    st.info("Upload another resume, or save an optimized version, to compare them here.", icon=":material/info:")

if space.versions:
    st.subheader("Remove a version")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        target = st.selectbox("Version to remove", [v.id for v in space.versions], format_func=lambda i: space.get(i).label, key="remove_pick")
        if st.button("Remove", key="remove_version"):
            space.remove(target)
            st.rerun()

st.subheader("Keep your work")
st.write("Nothing is stored after you leave. Save your workspace to a file, then load it next time.")
left, right = st.columns(2, gap="large")
with left:
    if space.versions:
        st.download_button("Save workspace file", space.export_json(), "resumeai_workspace.json", "application/json",
                           icon=":material/save:", on_click="ignore", key="save_workspace")  # fmt: skip
        c.note("This file contains your full resume text. Store it somewhere private.")
    else:
        st.write("Add a resume to save a workspace.")
with right:
    file = st.file_uploader("Load a workspace file", type=["json"], key=f"workspace_{st.session_state.input_round}")
    if file and st.session_state.get("seen_workspace") != file.file_id:
        st.session_state.seen_workspace = file.file_id
        with state.friendly_errors():
            count = space.import_json(file.getvalue())
            last = space.versions[-1] if space.versions else None
            if last and last.analysis.job:
                st.session_state.job_text = last.analysis.job.text
            st.toast(f"Loaded {count} version(s).", icon=":material/check:")
            st.rerun()
