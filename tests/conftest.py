"""Builds real PDF and DOCX files so the parsers are tested on what users upload."""

from __future__ import annotations

import io

import pytest
from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from resumeai import samples
from resumeai.parsing.loader import build_resume
from resumeai.pipeline import run_analysis

LEFT = [
    "CONTACT", "maria.lopez@example.com", "(305) 555-0188", "SKILLS", "Python and SQL", "Tableau", "Excel",
    "Docker", "EDUCATION", "BS Statistics", "Coastal University", "Graduated 2021",
]  # fmt: skip
RIGHT = [
    "EXPERIENCE", "Data Analyst at Fabrikam Foods", "Jan 2022 - Present",
    "• Built weekly revenue reports for 9 regional managers", "• Reduced report runtime by 40% with better queries",
    "• Trained 3 colleagues on dashboard design", "Intern at Tailspin Toys", "Jun 2021 - Dec 2021",
    "• Cleaned 20,000 survey records for analysis", "• Presented findings to the marketing team",
    "PROJECTS", "• Created a housing price model with scikit-learn",
]  # fmt: skip


def make_pdf(draw) -> bytes:
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=LETTER)
    draw(page)
    page.save()
    return buffer.getvalue()


@pytest.fixture
def two_column_pdf() -> bytes:
    def draw(c):
        c.setFont("Helvetica-Bold", 18)
        c.drawString(60, 740, "Maria Lopez")
        c.setFont("Helvetica", 10)
        for i, line in enumerate(LEFT):
            c.drawString(60, 700 - 18 * i, line)
        for i, line in enumerate(RIGHT):
            c.drawString(250, 700 - 18 * i, line)

    return make_pdf(draw)


@pytest.fixture
def dated_single_column_pdf() -> bytes:
    """One column with right-aligned dates, which must not look like two columns."""

    def draw(c):
        y = 740
        c.setFont("Helvetica", 11)
        for line, right in [
            ("Sam Okafor", ""), ("sam.okafor@example.com", ""), ("EXPERIENCE", ""),
            ("Support Engineer, Adventure Works", "Jan 2021 - Present"),
            ("• Resolved 35 tickets per day across email and phone channels", ""),
            ("• Wrote 20 help articles that lowered repeat questions", ""),
            ("Technician, Wingtip", "May 2019 - Dec 2020"), ("• Repaired laptops for 200 students each term", ""),
            ("Assistant, Litware", "Jan 2018 - Apr 2019"), ("• Scheduled appointments for 4 advisors", ""),
            ("Volunteer, Food Bank", "2017 - 2018"), ("• Sorted donations each weekend", ""),
            ("EDUCATION", ""), ("BA History, Hill College", "2017"), ("SKILLS", ""), ("Linux, Python, Customer Service", ""),
        ]:  # fmt: skip
            c.drawString(60, y, line)
            if right:
                c.drawRightString(550, y, right)
            y -= 20

    return make_pdf(draw)


@pytest.fixture
def scanned_pdf() -> bytes:
    from PIL import Image

    picture = ImageReader(Image.new("RGB", (600, 800), "white"))
    return make_pdf(lambda c: c.drawImage(picture, 0, 0, 600, 780))


@pytest.fixture
def tricky_docx() -> bytes:
    """Contact in the header, skills in a table, a text box and two columns."""
    doc = Document()
    doc.sections[0].header.is_linked_to_previous = False
    doc.sections[0].header.paragraphs[0].text = "Lee Chen | lee.chen@example.com | (415) 555-0133"
    doc.add_heading("Experience", 1)
    doc.add_paragraph("Analyst, Proseware  Jan 2020 - Mar 2023")
    doc.add_paragraph("Analyzed 5 years of sales data to plan staffing", style="List Bullet")
    doc.add_paragraph("Automated monthly reporting with Python scripts", style="List Bullet")
    doc.add_heading("Education", 1)
    doc.add_paragraph("Bachelor of Arts in Economics, 2019")
    doc.add_heading("Skills", 1)
    table = doc.add_table(rows=2, cols=2)
    for cell, text in zip([c for r in table.rows for c in r.cells], ["Python", "SQL", "Excel", "Tableau"], strict=True):
        cell.text = text
    box = parse_xml(
        '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:r><w:pict>'
        '<w:txbxContent><w:p><w:r><w:t>Hidden award text for sales excellence</w:t></w:r></w:p></w:txbxContent>'
        "</w:pict></w:r></w:p>"
    )
    doc.element.body.insert(0, box)
    columns = OxmlElement("w:cols")
    columns.set(qn("w:num"), "2")
    for existing in doc.sections[0]._sectPr.findall(qn("w:cols")):
        doc.sections[0]._sectPr.remove(existing)
    doc.sections[0]._sectPr.append(columns)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def sample_resume():
    return build_resume("sample", samples.RESUME)


@pytest.fixture(scope="session")
def sample_analysis():
    return run_analysis(build_resume("sample", samples.RESUME), samples.JOB)
