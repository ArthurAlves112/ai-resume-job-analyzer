from datetime import date

import pytest

from resumeai import config, samples
from resumeai.errors import InvalidFileError, InvalidInputError, NoTextError
from resumeai.parsing.loader import build_resume, extract_text, load_resume
from resumeai.parsing.sections import achievement_lines, heading_kind, split_entries
from resumeai.parsing.text import normalize, years_of_experience


def test_two_column_pdf_is_flagged_and_read_in_order(two_column_pdf):
    resume = load_resume("maria.pdf", two_column_pdf)
    assert resume.layout.multi_column
    assert resume.contact.name == "Maria Lopez"
    assert resume.contact.email == "maria.lopez@example.com"
    # Sidebar text must not be interleaved with the main column.
    assert "Python" in resume.section("skills").text
    assert "Fabrikam" not in resume.section("skills").text
    assert len(achievement_lines(resume.sections)) == 6


def test_right_aligned_dates_are_not_a_second_column(dated_single_column_pdf):
    resume = load_resume("sam.pdf", dated_single_column_pdf)
    assert not resume.layout.multi_column
    assert len(split_entries(resume.section("experience"))) == 4


def test_docx_hidden_content_is_found_and_flagged(tricky_docx):
    resume = load_resume("lee.docx", tricky_docx)
    assert resume.layout.tables == 1
    assert resume.layout.text_boxes == 1
    assert resume.layout.multi_column
    assert resume.contact.email == "lee.chen@example.com"  # only in the page header
    assert "Hidden award text" in resume.text
    assert "• Analyzed 5 years" in resume.text


def test_scanned_pdf_gives_a_helpful_error(scanned_pdf):
    with pytest.raises(NoTextError, match="scanned"):
        load_resume("scan.pdf", scanned_pdf)


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("resume.exe", b"MZ", "Only PDF"),
        ("resume.doc", b"x", "Save it as .docx"),
        ("resume.pdf", b"", "empty"),
        ("resume.pdf", b"hello", "not a PDF"),
        ("resume.pdf", b"%PDF-1.4 broken", "could not be"),
        ("resume.docx", b"PK broken", "corrupt"),
        ("resume.pdf", b"%PDF-" + b"0" * config.MAX_UPLOAD_BYTES, "larger than"),
        ("noextension", b"abc", "Only PDF"),
    ],
)
def test_bad_uploads_raise_friendly_errors(name, data, message):
    with pytest.raises(InvalidFileError, match=message):
        extract_text(name, data)


def test_encrypted_pdf(two_column_pdf):
    import io

    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(two_column_pdf)))
    writer.encrypt("secret", algorithm="RC4-128")
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(InvalidFileError, match="password"):
        load_resume("locked.pdf", buffer.getvalue())


def test_docx_decompression_bomb_is_rejected(monkeypatch, tricky_docx):
    monkeypatch.setattr(config, "MAX_DOCX_UNCOMPRESSED_BYTES", 1000)
    with pytest.raises(InvalidFileError, match="too large"):
        extract_text("bomb.docx", tricky_docx)


def test_short_and_long_text_are_rejected():
    with pytest.raises(InvalidInputError, match="only 2 words"):
        build_resume("x", "hello world")
    with pytest.raises(InvalidInputError, match="longer than"):
        build_resume("x", "word " * config.MAX_TEXT_CHARS)


@pytest.mark.parametrize(
    ("line", "kind"),
    [
        ("EXPERIENCE", "experience"), ("Work Experience:", "experience"), ("S K I L L S", "skills"),
        ("## Education", "education"), ("Skills & Tools", "skills"), ("Honors and Awards", "awards"),
        ("Improved the customer experience", None), ("Python, SQL, Excel", None),
    ],
)  # fmt: skip
def test_heading_detection(line, kind):
    found = heading_kind(line)
    assert (found[0] if found else None) == kind


def test_languages_inside_skills_is_not_a_new_section():
    text = samples.RESUME.replace("SKILLS\n", "SKILLS\nLanguages: Python, SQL\nTools: Git, Docker\n")
    resume = build_resume("x", text)
    assert not resume.has("languages")
    assert "Docker" in resume.section("skills").text


def test_wrapped_bullets_are_joined():
    text = samples.RESUME.replace("in SQL and Excel for 14", "in SQL\n  and Excel for 14")
    bullets = [b for _, b in achievement_lines(build_resume("x", text).sections)]
    assert "Responsible for building weekly sales reports in SQL and Excel for 14 store managers" in bullets


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("Jan 2020 - Jan 2022", 2.0),
        ("Jan 2020 - Jan 2022\nJan 2021 - Jan 2023", 3.0),  # overlap counted once
        ("Jan 2024 to Present", 2.0),
        ("03/2020 – 03/2021", 1.0),
        ("no dates here", None),
    ],
)
def test_years_of_experience(text, years):
    assert years_of_experience(text, today=date(2026, 1, 15)) == years


def test_normalize_repairs_pdf_ligatures_and_quotes():
    assert normalize("e\ufb03cient \u201cwork\u201d\u00a0here") == 'efficient "work" here'


def test_windows_1252_text_file():
    text, _ = extract_text("a.txt", samples.RESUME.replace("Jordan", "José").encode("cp1252"))
    assert "José Rivera" in text
