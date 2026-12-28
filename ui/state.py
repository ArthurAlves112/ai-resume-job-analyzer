"""Session state. Resume data lives here only: never on disk, never in a shared cache."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import streamlit as st

from resumeai import samples
from resumeai.errors import ResumeAIError
from resumeai.matching.job_parser import parse_job
from resumeai.models import ParsedResume
from resumeai.optimize.tailor import Edits
from resumeai.parsing.loader import build_resume, extract_text, load_resume
from resumeai.pipeline import Analysis, OptimizedResume, optimize, run_analysis
from resumeai.workspace import Version, Workspace

log = logging.getLogger("resumeai.ui")
_DEFAULTS = {"active_id": None, "job_text": "", "input_round": 0, "drafts": {}, "raw_views": {}, "optimized": None}


def init() -> None:
    if "workspace" not in st.session_state:
        st.session_state.workspace = Workspace()
    for key, value in _DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value.copy() if isinstance(value, dict) else value


def workspace() -> Workspace:
    return st.session_state.workspace


def active() -> Version | None:
    versions = workspace().versions
    return workspace().get(st.session_state.active_id) or (versions[-1] if versions else None)


def set_active(version: Version) -> None:
    st.session_state.active_id = version.id


@contextmanager
def friendly_errors() -> Iterator[None]:
    """Show known problems plainly; hide details of unexpected ones."""
    try:
        yield
    except ResumeAIError as error:
        st.error(str(error), icon=":material/error:")
    except Exception as error:
        # Log the type only. Messages can contain resume text.
        log.error("Unexpected %s", type(error).__name__)
        st.error(
            "Something went wrong while processing this. Try another file format, or paste the text instead.",
            icon=":material/error:",
        )


def add_resume(resume: ParsedResume, origin: str, label: str | None = None) -> Version:
    job = parse_job(st.session_state.job_text) if st.session_state.job_text.strip() else None
    version = workspace().add(label or resume.name, run_analysis(resume, job), origin)
    set_active(version)
    return version


def add_upload(filename: str, data: bytes) -> Version:
    version = add_resume(load_resume(filename, data), "upload")
    if filename.lower().endswith(".pdf"):
        from resumeai.parsing.pdf import naive_text

        st.session_state.raw_views[version.id] = naive_text(data)[:20_000]
    return version


def add_pasted(text: str) -> Version:
    return add_resume(build_resume("Pasted resume", text), "paste")


def set_job(text: str) -> None:
    """Validate the posting, then re-score every version so they stay comparable."""
    job = parse_job(text) if text.strip() else None
    st.session_state.job_text = text
    for version in workspace().versions:
        version.analysis = run_analysis(version.analysis.resume, job)


def read_job_file(filename: str, data: bytes) -> str:
    return extract_text(filename, data)[0]


def load_sample() -> None:
    st.session_state.job_text = samples.JOB
    add_resume(build_resume("Sample resume", samples.RESUME), "sample")


def clear_all() -> None:
    round_number = st.session_state.input_round + 1
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    init()
    st.session_state.input_round = round_number  # gives upload widgets fresh keys


def draft(version: Version) -> dict:
    """The user's in-progress edits for one version, kept while they change pages."""
    return st.session_state.drafts.setdefault(
        version.id, {"bullets": {}, "accept": {}, "use_summary": False, "summary": None, "skills": [],
                     "prioritize": True, "reorder": False},
    )  # fmt: skip


def optimized(analysis: Analysis, edits: Edits) -> OptimizedResume:
    """Rebuild the exported files only when an edit or the job changes."""
    signature = (analysis.resume.text, analysis.job.text if analysis.job else "", repr(edits))
    cached = st.session_state.optimized
    if cached and cached[0] == signature:
        return cached[1]
    result = optimize(analysis.resume, edits, analysis.job)
    st.session_state.optimized = (signature, result)
    return result


def require_resume() -> Version:
    """Return the active version, or show a way forward and stop the page."""
    version = active()
    if version is None:
        with st.container(border=True, key="card_empty"):
            st.subheader("Add a resume first")
            st.write("This page fills in as soon as you upload a resume, paste one, or load the sample.")
            with st.container(horizontal=True):
                st.page_link("ui/views/dashboard.py", label="Go to Dashboard", icon=":material/arrow_back:")
        st.stop()
    return version
