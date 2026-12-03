
import streamlit as st

# -------------------------
# PAGE CONFIGURATION
# -------------------------

st.set_page_config(
    page_title="ResumeAI | Resume Analyzer",
    page_icon="📄",
    layout="wide"
)

# -------------------------
# CUSTOM DESIGN
# -------------------------

st.markdown("""
<style>
.stApp {
    background-color: #0b1120;
    color: #f8fafc;
}

[data-testid="stSidebar"] {
    background-color: #111827;
}

.block-container {
    padding-top: 2rem;
    max-width: 1200px;
}

h1, h2, h3, p, label {
st.markdown("""
<style>
.stApp {
    background-color: #0b1120;
    color: #f8fafc;
}

[data-testid="stSidebar"] {
    background-color: #111827;
}

.block-container {
    padding-top: 2rem;
    max-width: 1200px;
}

h1, h2, h3, p, label {
    color: #f8fafc !important;
}

/* Readable text inside alert boxes */
div[data-testid="stAlert"] p,
div[data-testid="stAlert"] span,
div[data-testid="stAlert"] div {
    color: #0f172a !important;
    font-weight: 500;
}

/* Dark top header bar */
header[data-testid="stHeader"] {
    background-color: #0b1120;
}

header[data-testid="stHeader"] * {
    color: #f8fafc !important;
}

div[data-testid="stMetric"] {
    background: #172033;
    border: 1px solid #29364d;
    padding: 22px;
    border-radius: 14px;
}

.stTextArea textarea {
    background-color: #172033;
    color: white;
    border-radius: 10px;
}

.stButton button {
    background-color: #6366f1;
    color: white;
    border-radius: 10px;
    border: none;
    padding: 10px 25px;
    font-weight: 600;
}

.stButton button:hover {
    background-color: #4f46e5;
    color: white;
}
</style>
""", unsafe_allow_html=True)
# -------------------------
# SIDEBAR
# -------------------------

with st.sidebar:
    st.title("📄 ResumeAI")
    st.caption("AI-powered career assistant")

    st.divider()

    st.subheader("Navigation")
    st.write("🏠 Dashboard")
    st.write("📊 Resume Analysis")
    st.write("🎯 Skill Insights")

    st.divider()

    st.caption("Version 2.0")
    st.caption("Built with Python + Streamlit")

# -------------------------
# MAIN DASHBOARD
# -------------------------

st.title("Resume & Job Match Analyzer")

st.write(
    "Discover how well your resume matches a job "
    "description and identify skills you can improve."
)

st.divider()

# -------------------------
# INPUT SECTIONS
# -------------------------

col1, col2 = st.columns(2)

with col1:
    st.subheader("📄 Your Resume")

    resume = st.text_area(
        "Paste your resume",
        height=280,
        placeholder="Paste your resume content here..."
    )

with col2:
    st.subheader("💼 Job Description")

    job_description = st.text_area(
        "Paste the job description",
        height=280,
        placeholder="Paste the job requirements here..."
    )

st.write("")

# -------------------------
# SKILLS DATABASE
# -------------------------

skills = [
    "Python",
    "Machine Learning",
    "SQL",
    "Communication",
    "Problem Solving",
    "Teamwork",
    "Data Analysis",
    "Excel",
    "Java",
    "Artificial Intelligence"
]

# -------------------------
# ANALYZE BUTTON
# -------------------------

if st.button("Analyze My Resume", type="primary"):

    if not resume.strip() or not job_description.strip():

        st.warning("Please enter both your resume and job description.")

    else:

        resume_lower = resume.lower()
        job_lower = job_description.lower()

        resume_skills = [
            skill for skill in skills
            if skill.lower() in resume_lower
        ]

        job_skills = [
            skill for skill in skills
            if skill.lower() in job_lower
        ]

        matching = [
            skill for skill in job_skills
            if skill in resume_skills
        ]

        missing = [
            skill for skill in job_skills
            if skill not in resume_skills
        ]

        if job_skills:
            score = len(matching) / len(job_skills) * 100
        else:
            score = 0

        # -------------------------
        # RESULTS DASHBOARD
        # -------------------------

        st.divider()
        st.header("📊 Your Analysis Results")

        metric1, metric2, metric3 = st.columns(3)

        with metric1:
            st.metric("Match Score", f"{score:.1f}%")

        with metric2:
            st.metric("Matching Skills", len(matching))

        with metric3:
            st.metric("Skills to Develop", len(missing))

        st.progress(score / 100)

        st.caption(
            "This score measures keyword coverage of the skills "
            "in our current database. It does not predict hiring chances."
        )

        st.divider()

        # -------------------------
        # SKILL ANALYSIS
        # -------------------------

        st.subheader("Skill Breakdown")

        result1, result2 = st.columns(2)

        with result1:
            st.markdown("### ✅ Matching Skills")

            if matching:
                for skill in matching:
                    st.success(skill)
            else:
                st.info("No matching skills found.")

        with result2:
            st.markdown("### 🎯 Skills to Develop")

            if missing:
                for skill in missing:
                    st.warning(skill)
            else:
                st.success("No missing skills detected.")

        # -------------------------
        # RECOMMENDATIONS
        # -------------------------

        st.divider()
        st.subheader("💡 Recommendations")

        if missing:
            st.write(
                "Consider learning or gaining experience with "
                "these skills if they are relevant to your career goals:"
            )

            for skill in missing:
                st.write(f"• Explore opportunities to develop {skill}.")

        else:
            st.success(
                "Your resume includes all the skills detected "
                "in this job description."
            )

        st.info(
            "Always review the results yourself. The analyzer uses "
            "basic keyword matching and may miss related skills."
        )
