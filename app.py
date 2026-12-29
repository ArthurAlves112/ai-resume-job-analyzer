"""ResumeAI: Streamlit entry point. Run with ``streamlit run app.py``."""

import streamlit as st

from resumeai.config import APP_NAME, VERSION
from ui import state, theme

st.set_page_config(page_title=f"{APP_NAME} | Resume & job match analyzer", page_icon=":material/lab_profile:", layout="wide")
state.init()
theme.apply()

PAGES = {
    "Workspace": [
        st.Page("ui/views/dashboard.py", title="Dashboard", icon=":material/space_dashboard:", default=True),
        st.Page("ui/views/ats_scan.py", title="ATS scan", icon=":material/fact_check:"),
        st.Page("ui/views/job_match.py", title="Job match", icon=":material/target:"),
        st.Page("ui/views/optimize.py", title="Optimize", icon=":material/edit_note:"),
    ],
    "Tools": [
        st.Page("ui/views/versions.py", title="Versions", icon=":material/history:"),
        st.Page("ui/views/batch.py", title="Batch analysis", icon=":material/stacks:"),
        st.Page("ui/views/careers.py", title="Career paths", icon=":material/explore:"),
    ],
    "About": [st.Page("ui/views/methodology.py", title="How it works", icon=":material/help:")],
}
page = st.navigation(PAGES)
st.logo("static/logo.svg", icon_image="static/icon.svg", size="large")

with st.sidebar:
    versions = state.workspace().versions
    if len(versions) > 1:
        current = state.active()
        ids = [v.id for v in versions]
        chosen = st.selectbox(
            "Active version", ids, index=ids.index(current.id),
            format_func=lambda i: state.workspace().get(i).label, help="Every page shows this version.",
        )  # fmt: skip
        if chosen != current.id:
            st.session_state.active_id = chosen
            st.rerun()
    if versions or st.session_state.job_text:
        st.button("Clear all", icon=":material/delete:", on_click=state.clear_all, key="clear_all", width="stretch",
                  help="Remove every resume, version and job description from this session.")  # fmt: skip
    st.html(
        '<div class="ra-side"><b>Private by design.</b> Your resume is processed in this session\'s memory and is not '
        f"saved or sent to an outside AI service.<br><br>Version {VERSION}</div>"
    )

page.run()
