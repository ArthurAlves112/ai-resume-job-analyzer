"""The end-to-end workflow, usable from the UI, a script or a test."""

from __future__ import annotations

from dataclasses import dataclass

from resumeai.ats.analyzer import analyze
from resumeai.errors import ResumeAIError
from resumeai.export.docx_writer import write_docx
from resumeai.export.pdf_writer import unsupported_characters, write_pdf
from resumeai.matching.engine import match
from resumeai.matching.job_parser import parse_job
from resumeai.models import ATSReport, JobProfile, MatchReport, ParsedResume
from resumeai.optimize.tailor import Edits, ResumeDocument, build_document
from resumeai.parsing.loader import load_resume


@dataclass
class Analysis:
    resume: ParsedResume
    ats: ATSReport
    job: JobProfile | None = None
    match: MatchReport | None = None


@dataclass
class OptimizedResume:
    document: ResumeDocument
    docx: bytes
    pdf: bytes | None  # None when the text uses characters our PDF font lacks
    analysis: Analysis  # measured by re-scanning the exported file


def run_analysis(resume: ParsedResume, job: JobProfile | str | None = None) -> Analysis:
    profile = parse_job(job) if isinstance(job, str) else job
    return Analysis(resume, analyze(resume), profile, match(resume, profile) if profile else None)


def optimize(resume: ParsedResume, edits: Edits, job: JobProfile | None = None) -> OptimizedResume:
    """Build the improved files, then score them by reading them back in.

    Re-scanning the real DOCX means the "after" number is a measurement of the
    file the user downloads, not an estimate of what the edits should achieve.
    """
    document = build_document(resume, edits, job)
    docx = write_docx(document)
    pdf = None if unsupported_characters(document.to_text()) else write_pdf(document)
    return OptimizedResume(document, docx, pdf, run_analysis(load_resume("optimized.docx", docx), job))


@dataclass
class BatchRow:
    filename: str
    analysis: Analysis | None = None
    error: str = ""


def run_batch(files: list[tuple[str, bytes]], job: JobProfile | None = None) -> list[BatchRow]:
    """Analyze many files; one bad file never stops the rest."""
    rows = []
    for filename, data in files:
        try:
            rows.append(BatchRow(filename, run_analysis(load_resume(filename, data), job)))
        except ResumeAIError as error:
            rows.append(BatchRow(filename, error=str(error)))
    return sorted(
        rows,
        key=lambda r: -((r.analysis.match.score if r.analysis.match else r.analysis.ats.score) if r.analysis else -1),
    )
