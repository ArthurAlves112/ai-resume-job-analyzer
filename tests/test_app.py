"""Drives the real Streamlit app, page by page, without a browser."""

import pytest
from streamlit.testing.v1 import AppTest

from resumeai import samples

PAGES = ["dashboard", "ats_scan", "job_match", "optimize", "versions", "batch", "careers", "methodology"]


@pytest.fixture
def app():
    return AppTest.from_file("../app.py", default_timeout=60).run()


def healthy(app):
    assert not app.exception, [e.value for e in app.exception]
    return app


def page_text(app):
    return " ".join(str(getattr(e, "body", "") or getattr(e, "value", "")) for e in app.main)


def test_first_visit_on_every_page(app):
    healthy(app)
    for page in PAGES:
        healthy(app.switch_page(f"ui/views/{page}.py").run())


def test_sample_flows_through_every_page(app):
    healthy(app.button(key="load_sample").click().run())
    for page in PAGES:
        healthy(app.switch_page(f"ui/views/{page}.py").run())
    # Results must survive navigation; the original app lost them on any interaction.
    healthy(app.switch_page("ui/views/dashboard.py").run())
    assert app.session_state.workspace.versions[0].analysis.match.score > 0


def test_edits_survive_navigation_and_can_be_saved(app):
    app.button(key="load_sample").click().run()
    app.switch_page("ui/views/optimize.py").run()
    version = app.session_state.workspace.versions[0]
    original = app.session_state.drafts[version.id]["bullets"]
    app.text_input(key=f"text_{version.id}_0").set_value("My own wording for this line").run()
    app.switch_page("ui/views/ats_scan.py").run()
    healthy(app.switch_page("ui/views/optimize.py").run())
    assert app.text_input(key=f"text_{version.id}_0").value == "My own wording for this line"
    assert original
    healthy(app.button(key="save_version").click().run())
    saved = app.session_state.workspace.versions[-1]
    assert saved.origin == "optimized" and "My own wording for this line" in saved.analysis.resume.text
    healthy(app.switch_page("ui/views/versions.py").run())


def test_paste_then_compare(app):
    app.text_area(key="resume_text_0").set_value(samples.RESUME)
    healthy(app.button(key="analyze_paste").click().run())
    assert app.session_state.workspace.versions[0].analysis.match is None
    job_box = next(t for t in app.text_area if t.label == "Job description")
    job_box.set_value(samples.JOB)
    healthy(app.button(key="compare_job").click().run())
    assert app.session_state.workspace.versions[0].analysis.match is not None


def test_short_input_shows_a_message_not_a_crash(app):
    app.text_area(key="resume_text_0").set_value("too short")
    healthy(app.button(key="analyze_paste").click().run())
    assert "only 2 words" in app.error[0].value


def test_clear_all(app):
    app.button(key="load_sample").click().run()
    healthy(app.button(key="clear_all").click().run())
    assert not app.session_state.workspace.versions and not app.session_state.job_text
