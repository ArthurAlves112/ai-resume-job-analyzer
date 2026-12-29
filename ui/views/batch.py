"""Compare several versions of your own resume at once."""

import csv
import io

import streamlit as st

from resumeai.config import MAX_BATCH_FILES
from resumeai.matching.job_parser import parse_job
from resumeai.pipeline import run_batch
from resumeai.security import csv_cell
from ui import components as c
from ui import state

c.page_header("Batch analysis", "Upload several versions of your resume to see which suits a job best.")
files = st.file_uploader(f"Up to {MAX_BATCH_FILES} resumes", type=["pdf", "docx", "txt"], accept_multiple_files=True,
                         key=f"batch_{st.session_state.input_round}")  # fmt: skip
job_text = st.text_area("Job description (optional)", value=st.session_state.job_text, height=150, key="batch_job")
if st.button("Analyze all", type="primary", disabled=not files, key="run_batch"):
    if len(files) > MAX_BATCH_FILES:
        st.error(f"Choose at most {MAX_BATCH_FILES} files.", icon=":material/error:")
    else:
        with state.friendly_errors(), st.spinner(f"Analyzing {len(files)} file(s)"):
            job = parse_job(job_text) if job_text.strip() else None
            st.session_state.batch_rows = run_batch([(f.name, f.getvalue()) for f in files], job)

rows = st.session_state.get("batch_rows")
if rows:
    table = []
    for row in rows:
        a = row.analysis
        table.append({
            "File": row.filename, "ATS readiness": round(a.ats.score) if a else None,
            "Job match": round(a.match.score) if a and a.match else None,
            "Missing required skills": ", ".join(a.match.missing_required[:6]) if a and a.match else "",
            "Top fix": (a.ats.issues()[0].label if a.ats.issues() else "None") if a else row.error,
        })  # fmt: skip
    st.subheader("Results")
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        k: st.column_config.ProgressColumn(k, min_value=0, max_value=100, format="%d") for k in ("ATS readiness", "Job match")
    })  # fmt: skip
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(table[0])
    writer.writerows([csv_cell(str("" if v is None else v)) for v in r.values()] for r in table)
    with st.container(horizontal=True):
        st.download_button("Download CSV", buffer.getvalue(), "batch_results.csv", "text/csv", icon=":material/download:",
                           on_click="ignore", key="batch_csv")  # fmt: skip
        if st.button("Add these to my versions", key="batch_save"):
            for row in reversed(rows):
                if row.analysis:
                    state.workspace().add(row.filename, row.analysis, "upload")
            if any(r.analysis and r.analysis.job for r in rows):
                state.set_job(next(r.analysis.job.text for r in rows if r.analysis and r.analysis.job))
            st.toast("Added to Versions.", icon=":material/check:")
st.info(
    "Made for comparing your own resumes. Do not use these scores to screen or reject other people: "
    "the method has not been validated or audited for bias in hiring.", icon=":material/info:",
)  # fmt: skip
