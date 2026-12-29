"""Home: add a resume and a job, then see where you stand."""

import streamlit as st

from resumeai.ats.analyzer import headline
from resumeai.config import MAX_UPLOAD_BYTES
from resumeai.export.report import report_pdf, report_text
from resumeai.matching.engine import match_band, resume_skills
from resumeai.optimize.rewriter import review_bullets
from resumeai.security import safe_filename
from ui import charts, state
from ui import components as c


def resume_input() -> None:
    round_number = st.session_state.input_round
    upload, paste = st.tabs(["Upload a file", "Paste text"])
    with upload:
        files = st.file_uploader(
            "Resume file", type=["pdf", "docx", "txt"], accept_multiple_files=True, key=f"resume_files_{round_number}",
            help=f"PDF, DOCX or TXT, up to {MAX_UPLOAD_BYTES // 1024 // 1024} MB each. Add several to compare versions.",
        )  # fmt: skip
        seen = st.session_state.setdefault("seen_uploads", set())
        for file in files or []:
            if file.file_id in seen:
                continue
            seen.add(file.file_id)
            with state.friendly_errors(), st.spinner(f"Reading {c.md(file.name)}"):
                state.add_upload(file.name, file.getvalue())
                st.toast(f"{c.md(file.name)} analyzed", icon=":material/check:")
    with paste:
        text = st.text_area("Resume text", height=190, key=f"resume_text_{round_number}",
                            placeholder="Paste your resume. Keep section headings on their own lines.")  # fmt: skip
        if st.button("Analyze pasted resume", key="analyze_paste"):
            with state.friendly_errors():
                state.add_pasted(text)


def job_input() -> None:
    round_number = st.session_state.input_round
    paste, upload = st.tabs(["Paste text", "Upload a file"])
    with upload:
        file = st.file_uploader("Job description file", type=["pdf", "docx", "txt"], key=f"job_file_{round_number}")
        if file and st.session_state.get("seen_job") != file.file_id:
            st.session_state.seen_job = file.file_id
            with state.friendly_errors():
                state.set_job(state.read_job_file(file.name, file.getvalue()))
                st.success("Job description loaded and compared.", icon=":material/check:")
    with paste:
        text = st.text_area("Job description", value=st.session_state.job_text, height=190,
                            key=f"job_text_{round_number}_{hash(st.session_state.job_text)}",
                            placeholder="Paste the whole posting, including requirements and nice-to-haves.")  # fmt: skip
        label = "Update match" if st.session_state.job_text else "Compare with this job"
        if st.button(label, key="compare_job"):
            with state.friendly_errors():
                state.set_job(text)
                st.rerun()


def progress(version) -> None:
    analysis = version.analysis if version else None
    downloaded = any(v.origin == "optimized" for v in state.workspace().versions)
    c.steps([
        ("1. Add your resume", "Parsed and scanned" if version else "PDF, DOCX, TXT or text", "done" if version else "now"),
        ("2. Add a job", "Compared" if analysis and analysis.match else "Paste or upload a posting",
         "done" if analysis and analysis.match else "now" if version else ""),
        ("3. Improve", "Optimized version saved" if downloaded else "Review suggested edits", "done" if downloaded else "now" if version else ""),
        ("4. Download", "Resume and report", "now" if downloaded else ""),
    ])  # fmt: skip


def overview(version) -> None:
    analysis = version.analysis
    ats, match = analysis.ats, analysis.match
    left, right = st.columns(2)
    with left, st.container(border=True, key="card_ats", height="stretch"):
        band, tone = headline(ats.score)
        issues = ats.issues()
        c.score_ring(ats.score, "ATS readiness", band, tone,
                     f"{len(ats.checks) - len(issues)} of {len(ats.checks)} checks passed. "
                     + ("Layout checks need a PDF or DOCX." if ats.skipped else "Layout checks included."))  # fmt: skip
        st.page_link("ui/views/ats_scan.py", label="See every check", icon=":material/arrow_forward:")
    with right, st.container(border=True, key="card_match", height="stretch"):
        if match:
            band, tone = match_band(match.score)
            title = f"Match: {analysis.job.title}" if analysis.job.title else "Job match"
            c.score_ring(match.score, title, band, tone,
                         f"{len(match.matched_skills)} job skills found, {len(match.missing_required)} required skills missing.")  # fmt: skip
            st.page_link("ui/views/job_match.py", label="See the evidence", icon=":material/arrow_forward:")
        else:
            st.subheader("No job added yet")
            st.write("Add a job description above to see your match score, missing skills and tailored suggestions.")

    left, right = st.columns([3, 2])
    with left, st.container(border=True, key="card_next", height="stretch"):
        st.subheader("Fix these first")
        issues = ats.issues()[:3]
        if issues:
            c.check_rows(issues, examples_each=1)
        else:
            st.write("Every check in the rubric passed. Focus on tailoring your resume to the job.")
        st.page_link("ui/views/optimize.py", label="Open the optimizer", icon=":material/edit_note:")
    with right, st.container(border=True, key="card_breakdown", height="stretch"):
        st.subheader("Score breakdown")
        charts.percent_bars(
            [(name, 100 * e / p, f"{e:.1f} of {p:.0f} points") for name, (e, p) in ats.categories().items()], "ats_categories"
        )
        st.subheader("What we read")
        resume = analysis.resume
        skills = [s for s in resume_skills(resume).values() if not s.inferred_from]
        c.facts([
            ("Name", resume.contact.name or "Not found"), ("Email", resume.contact.email or "Not found"),
            ("Sections", str(len([s for s in resume.sections if s.kind != "header"]))),
            ("Words", f"{resume.word_count:,}"), ("Skills recognized", str(len(skills))),
        ])  # fmt: skip

    with st.container(border=True, key="card_report"):
        st.subheader("Download the full report")
        st.write("Scores, every check, requirement evidence and suggested rewrites in one file.")
        reviews = review_bullets(analysis.resume)
        args = (analysis.resume, ats, analysis.job, match, reviews)
        name = safe_filename(version.label)
        with st.container(horizontal=True):
            st.download_button("PDF report", report_pdf(*args), f"{name}_report.pdf", "application/pdf",
                               icon=":material/download:", on_click="ignore", key="report_pdf")  # fmt: skip
            st.download_button("Text report", report_text(*args), f"{name}_report.txt", "text/plain",
                               icon=":material/download:", on_click="ignore", key="report_txt")  # fmt: skip


c.page_header(
    "See how your resume reads, and how to improve it",
    "Get an explained ATS readiness score, compare your resume with a job, and export a stronger version.",
)
steps_slot = st.container()

expanded = state.active() is None or not st.session_state.job_text
with st.expander("Resume and job description", expanded=expanded, icon=":material/upload_file:"):
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Your resume")
        resume_input()
    with right:
        st.subheader("Job description")
        job_input()

current = state.active()
with steps_slot:
    progress(current)
if current:
    st.html(f'<div class="ra-note">Showing: <b>{c.escape(current.label)}</b></div>')
    overview(current)
else:
    with st.container(border=True, key="card_sample"):
        st.subheader("No resume handy? Try the sample")
        st.write("Loads a fictional data analyst and a machine learning job, then runs the full analysis.")
        st.button("Load sample resume and job", type="primary", on_click=state.load_sample, key="load_sample")
