"""How the scores work, in plain language."""

import streamlit as st

from resumeai.matching.engine import CREDIT_INFERRED, CREDIT_LISTED, WEIGHTS
from resumeai.nlp.skills import all_skills
from ui import components as c

c.page_header("How it works", "What the scores mean, what they do not, and what happens to your data.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("ATS readiness score")
    st.write(
        "A fixed list of checks in four groups: file parsing, structure, content strength and readability. "
        "Your score is points earned divided by points available. Checks that cannot be measured are left out, not passed."
    )
    st.write(
        "Applicant tracking systems differ, and their vendors do not publish how they rank people. This score is not a copy of "
        "any of them. It tells you whether software and a busy reader can find what matters."
    )
    st.subheader("Rewriting")
    st.write(
        "Rewrites follow visible rules, then pass a fact guard that rejects any new number, skill or claim. "
        '"Helped build" becomes "Contributed to building", never "Built". Where only you know the answer, you get a question instead.'
    )
with right:
    st.subheader("Job match score")
    c.facts([(name, f"up to {weight:.0%}") for name, weight in WEIGHTS.items()])
    st.write(
        f"Skills shown in your work earn full credit, skills only listed earn {CREDIT_LISTED:.0%}, and skills implied by a related tool "
        f"earn {CREDIT_INFERRED:.0%}. If a posting says nothing about one part, its weight moves to the others."
    )
    st.subheader("The AI model")
    st.write(
        f"Requirements are compared with your statements by MiniLM, a small neural language model that runs inside this app. It is combined "
        f"with a list of {len(all_skills())} skills, because the model alone can confuse related tools such as Java and Python."
    )

st.subheader("Your data")
c.bullets([
    "Files are read in memory and kept only for your session. The app does not write them to disk or a database.",
    "Resume text is not sent to an outside AI service, and logs never contain it.",
    "The app itself runs on a hosting provider's servers (Streamlit Community Cloud for the public demo). For full control, run it on your own computer.",
])  # fmt: skip
st.subheader("Known limits")
c.bullets([
    "English resumes and postings only.",
    "Scanned or image-only PDFs cannot be read, because there is no text to extract.",
    "Skills outside the built-in list are matched only by meaning and recurring terms.",
    "Unusual layouts can still confuse section or column detection. Check the parser view on the ATS scan page.",
    "A high score does not mean you will be interviewed, and a low one does not mean you should not apply.",
])  # fmt: skip
