import streamlit as st
import re
from pypdf import PdfReader

def clear_inputs():
    st.session_state["resume_input"] = ""
    st.session_state["job_input"] = ""
    st.session_state["resume_pdf_key"] += 1
st.set_page_config(
    page_title="AI Resume Analyzer",
    page_icon="📄",
    layout="wide"
)
def contains_term(text, term):
    pattern = rf"(?<!\w){re.escape(term)}(?!\w)"
    return re.search(pattern, text) is not None


def generate_recommendations(missing_skills):
    recommendations = []

    skill_tips = {
        "Python": "Build a small Python project and add it to your portfolio.",
        "Machine Learning": "Complete a beginner machine learning project.",
        "SQL": "Practice writing SQL queries using sample databases.",
        "Communication": "Highlight presentations or collaborative work.",
        "Problem Solving": "Describe a challenge you solved in a project.",
        "Teamwork": "Include examples of successful group projects.",
        "Data Analysis": "Show how you analyzed data and explained results.",
        "Excel": "Practice spreadsheets, formulas, and data organization.",
        "Java": "Build a small Java application.",
        "Artificial Intelligence": "Create a beginner AI project and explain how it works."
    }

    for skill in missing_skills:
        tip = skill_tips.get(
            skill,
            f"Add relevant examples of your {skill} experience."
        )
        recommendations.append(tip)

    return recommendations
def suggest_bullet_improvements(resume):
    suggestions = {
        "helped with projects": "Describe your specific contribution to each project.",
        "worked on python assignments": "Explain what you built using Python.",
        "responsible for data analysis": "Describe the data you analyzed and the methods you used.",
        "assisted with": "Explain exactly what you contributed.",
        "responsible for": "Describe the specific task or responsibility you handled.",
        "worked on": "Explain what you created, improved, or completed."
    }

    improvements = []

    resume_lower = resume.lower()

    for phrase, suggestion in suggestions.items():
        if phrase in resume_lower:
            improvements.append((phrase, suggestion))

    return improvements
def generate_smart_feedback(resume):
    feedback = []
    resume_lower = resume.lower()

    weak_phrases = [
        "helped with",
        "responsible for",
        "worked on",
        "did tasks",
        "assisted with"
    ]

    strong_verbs = [
        "created",
        "developed",
        "managed",
        "designed",
        "implemented",
        "analyzed",
        "improved",
        "organized",
        "built",
        "led"
    ]

    for phrase in weak_phrases:
        if phrase in resume_lower:
            feedback.append(
                f"Consider replacing '{phrase}' with a stronger "
                "action verb that describes what you actually did."
            )

    if not re.search(r"\d+%|\$\d+|\b\d+\b", resume):
        feedback.append(
            "Consider adding measurable results where possible, "
            "such as percentages, project sizes, or time saved."
        )

    if not any(verb in resume_lower for verb in strong_verbs):
        feedback.append(
            "Try starting bullet points with strong action verbs "
            "such as Developed, Created, or Analyzed."
        )

    if not feedback:
        feedback.append(
            "Your resume passed these basic writing checks. "
            "Review it for clarity and accuracy before applying."
        )

    return feedback

def calculate_resume_quality(resume):
    resume_lower = resume.lower()

    sections = {
        "Contact Information": ["email", "phone", "linkedin"],
        "Professional Summary": ["summary", "objective", "profile"],
        "Education": ["education", "university", "college", "school"],
        "Experience or Projects": ["experience", "projects", "employment"],
        "Skills": ["skills", "technical skills"]
    }

    completed_sections = []

    for section, keywords in sections.items():
        if any(contains_term(resume_lower, word) for word in keywords):
            completed_sections.append(section)

    score = (len(completed_sections) / len(sections)) * 100

    return score, completed_sections

    skill_tips = {
        "Python": "Build a small Python project and add it to your portfolio.",
        "Machine Learning": "Complete a beginner machine learning project.",
        "SQL": "Practice writing SQL queries using sample databases.",
        "Communication": "Highlight presentations or collaborative work.",
        "Problem Solving": "Describe a challenge you solved in a project.",
        "Teamwork": "Include examples of successful group projects.",
        "Data Analysis": "Show how you analyzed data and explained results.",
        "Excel": "Practice spreadsheets, formulas, and data organization.",
        "Java": "Build a small Java application.",
        "Artificial Intelligence": "Create a beginner AI project and explain how it works."
    }

    for skill in missing_skills:
        tip = skill_tips.get(
            skill,
            f"Add relevant examples of your {skill} experience."
        )

        recommendations.append(tip)

    return recommendations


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
    color: #f8fafc !important;
}

div[data-testid="stAlert"] p,
div[data-testid="stAlert"] span,
div[data-testid="stAlert"] div {
    color: #0f172a !important;
    font-weight: 500;
}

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

.stTextArea textarea::placeholder {
    color: #94a3b8 !important;
    opacity: 1 !important;
}

[data-testid="stFileUploader"] button {
    background-color: #6366f1;
    color: white !important;
    border: none;
}

[data-testid="stFileUploader"] small,
[data-testid="stFileUploader"] span {
    color: #0f172a !important;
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

/* Download Report Button Fix */
div[data-testid="stDownloadButton"] button {
    background-color: #2563eb !important;
    color: #ffffff !important;
    border: 1px solid #3b82f6 !important;
    font-weight: 700 !important;
}

div[data-testid="stDownloadButton"] button p,
div[data-testid="stDownloadButton"] button span {
    color: #ffffff !important;
}

div[data-testid="stDownloadButton"] button:hover {
    background-color: #1d4ed8 !important;
    border-color: #1d4ed8 !important;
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

st.title("📄 AI Resume & Job Match Analyzer")

st.caption(
    "Analyze your resume, identify skill gaps, "
    "and discover ways to improve your career opportunities."
)

st.divider()

# -------------------------
# INPUT SECTIONS
# -------------------------

top_left, top_right = st.columns(2)

with top_left:
    st.subheader("📄 Your Resume")

uploaded_file = st.file_uploader(
    "Upload your resume (PDF)",
    type=["pdf"],
    key=f"resume_pdf_{st.session_state.get('resume_pdf_key', 0)}"
)

with top_right:
    st.subheader("💼 Job Description")

    st.caption(
        "Copy the job posting from the website and paste it below. "
        "Include the requirements and skills sections."
    )
sample_resume = """Jordan Rivera
jordan.rivera@email.com

PROFESSIONAL SUMMARY
Motivated beginner developer interested in technology and data analysis.

EDUCATION
High School Diploma

PROJECTS
- Worked on Python assignments.
- Helped with projects.
- Responsible for data analysis.
- Assisted with organizing information.

SKILLS
Python, Excel, Communication, Teamwork
"""

sample_job_description = """We are looking for an entry-level developer.

Required Skills:
Python
SQL
Machine Learning
Excel
Communication
Teamwork
Problem Solving
Data Analysis
Artificial Intelligence

Responsibilities:
Analyze data, develop software projects, collaborate with team members, and solve technical problems.
"""

st.divider()

with st.container(border=True):
    st.subheader("🚀 New Here? Try the Live Demo!")

    st.write(
        "Don't have a resume ready? No problem! "
        "Load our sample resume and job description "
        "to see how the analyzer works."
    )

    if st.button(
        "✨ Try Sample Demo",
        type="primary",
        key="load_sample_demo"
    ):
        st.session_state["resume_input"] = sample_resume
        st.session_state["job_input"] = sample_job_description

        st.success(
            "Sample loaded! Scroll down and click Analyze My Resume."
        )

st.divider()
bottom_left, bottom_right = st.columns(2)

with bottom_left:
    resume_text = st.text_area(
        "Or paste your resume here",
        height=280,
        placeholder="Paste your resume content here...",
        key="resume_input"
    )
with bottom_right:
    job_description = st.text_area(
        "Paste the job description",
        height=280,
        placeholder="Paste the job requirements here...",
        key="job_input"
    )

clear_col1, clear_col2 = st.columns(2)

with clear_col1:
    if st.button("🗑️ Clear All", key="clear_all"):
        st.session_state["resume_input"] = ""
        st.session_state["job_input"] = ""
        st.session_state["clear_pdf"] = True
        st.rerun()

st.write("")
# -------------------------
# SKILLS DATABASE
# -------------------------

skill_synonyms = {
    "Python": ["python", "python programming"],
    "Machine Learning": ["machine learning", "ml"],
    "SQL": ["sql", "structured query language"],
    "Communication": ["communication", "verbal communication"],
    "Problem Solving": ["problem solving", "problem-solving"],
    "Teamwork": ["teamwork", "team collaboration"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Excel": ["excel", "microsoft excel"],
    "Java": ["java", "java programming"],
    "Artificial Intelligence": ["artificial intelligence", "ai"]
}

# -------------------------
# READ RESUME (PDF OR TEXT)
# -------------------------

resume = resume_text

if uploaded_file is not None:
    pdf_reader = PdfReader(uploaded_file)

    extracted_text = "\n".join(
        page.extract_text() or ""
        for page in pdf_reader.pages
    )

    if extracted_text.strip():
        resume = extracted_text
        st.success("PDF uploaded and text extracted successfully!")
    else:
        st.warning(
            "Couldn't extract text from this PDF. "
            "Try another PDF or paste your resume manually."
        )

# -------------------------
# ANALYZE BUTTON
# -------------------------

if st.button("Analyze My Resume", type="primary", key="analyze_button"):

    if not resume.strip() or not job_description.strip():

        st.warning("Please enter both your resume and job description.")

    else:

        resume_lower = resume.lower()
        job_lower = job_description.lower()

        resume_skills = []
        for skill, synonyms in skill_synonyms.items():
            if any(contains_term(resume_lower, word) for word in synonyms):
                resume_skills.append(skill)

        job_skills = []
        for skill, synonyms in skill_synonyms.items():
            if any(contains_term(job_lower, word) for word in synonyms):
                job_skills.append(skill)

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

        quality_score, completed_sections = calculate_resume_quality(resume)

        st.subheader("📄 Resume Quality")

        quality_col1, quality_col2 = st.columns([1, 2])

        with quality_col1:
            with st.container(border=True):
                st.metric(
                    "Resume Quality Score",
                    f"{quality_score:.1f}%",
                    help="Based on the five resume sections detected."
                )

        with quality_col2:
            with st.container(border=True):
                st.write("**Detected Resume Sections**")

                for section in completed_sections:
                    st.success(f"✓ {section}")

        st.progress(quality_score / 100)



        st.divider()
        st.subheader("🧠 Smart Resume Feedback")

        smart_feedback = generate_smart_feedback(resume)

        if smart_feedback:
            with st.container(border=True):
                st.write("**Areas to Improve**")

                for suggestion in smart_feedback:
                    st.markdown(f"💡 {suggestion}")
        else:
            st.success("Your resume passed these basic writing checks!")
        st.divider()
        st.subheader("✍️ Bullet-Point Improvement Suggestions")

        bullet_suggestions = suggest_bullet_improvements(resume)

        if bullet_suggestions:
            with st.container(border=True):
                st.write("**Ways to Strengthen Your Resume**")

                for original, suggestion in bullet_suggestions:
                    st.markdown(f"**Current wording:** {original}")

                    st.markdown(
                        f"<p style='color: #f8fafc;'>💡 {suggestion}</p>",
                        unsafe_allow_html=True
                    )

                    st.divider()
        else:
            st.success("No common weak phrases detected.")
        st.subheader("📊 Job Match Overview")

        st.progress(score / 100)

        st.caption(f"Your resume matches {score:.1f}% of the detected job skills.")

        metric1, metric2, metric3 = st.columns(3)

        with metric1:
            with st.container(border=True):
                st.metric("🎯 Match Score", f"{score:.1f}%")

        with metric2:
            with st.container(border=True):
                st.metric("✅ Matching Skills", len(matching))

        with metric3:
            with st.container(border=True):
                st.metric("📈 Skills to Develop", len(missing))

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
        st.subheader("💡 Resume Improvement Suggestions")

        recommendations = generate_recommendations(missing)

        if recommendations:
            for recommendation in recommendations:
                st.info(recommendation)
        else:
            st.success("Your resume includes all detected job skills!")
        st.divider()
        st.subheader("📥 Download Your Analysis Report")

        report_lines = [
            "AI RESUME & JOB MATCH ANALYSIS REPORT",
            "",
            f"Resume Quality Score: {quality_score:.1f}%",
            f"Job Match Score: {score:.1f}%",
            f"Matching Skills: {len(matching)}",
            f"Skills to Develop: {len(missing)}",
            "",
            "DETECTED RESUME SECTIONS:"
        ]

        for section in completed_sections:
            report_lines.append(f"- {section}")

        report_lines.append("")
        report_lines.append("MATCHING SKILLS:")

        for skill in matching:
            report_lines.append(f"- {skill}")

        report_lines.append("")
        report_lines.append("SKILLS TO DEVELOP:")

        for skill in missing:
            report_lines.append(f"- {skill}")

        report_lines.append("")
        report_lines.append("SMART RESUME FEEDBACK:")

        for suggestion in smart_feedback:
            report_lines.append(f"- {suggestion}")

        report_lines.append("")
        report_lines.append("BULLET-POINT IMPROVEMENTS:")

        for original, suggestion in bullet_suggestions:
            report_lines.append(f"- {original}: {suggestion}")

        report_lines.append("")
        report_lines.append("RECOMMENDATIONS:")

        for recommendation in recommendations:
            report_lines.append(f"- {recommendation}")

        report_text = "\n".join(report_lines)

        st.download_button(
            label="📥 Download Analysis Report",
            data=report_text,
            file_name="resume_analysis_report.txt",
            mime="text/plain",
            key="download_report"
        )
        st.info(
            "Always review the results yourself. The analyzer uses "
            "basic keyword matching and may miss related skills."
        )
st.divider()

st.caption(
    "📄 AI Resume & Job Match Analyzer | "
    "Built with Python and Streamlit"
)
