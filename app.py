
import streamlit as st

# Page configuration
st.set_page_config(
    page_title="AI Resume Analyzer",
    page_icon="📄",
    layout="wide"
)

# Main title
st.title("AI Resume & Job Match Analyzer")

st.write(
    "Analyze your resume against a job description "
    "and discover opportunities to improve."
)

st.divider()

# Input sections
col1, col2 = st.columns(2)

with col1:
    st.subheader("Your Resume")
    resume = st.text_area(
        "Paste your resume here",
        height=300,
        placeholder="Paste your resume..."
    )

with col2:
    st.subheader("Job Description")
    job_description = st.text_area(
        "Paste the job description here",
        height=300,
        placeholder="Paste the job description..."
    )

# Skills database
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

# Analyze button
if st.button("Analyze Resume", type="primary"):

    if not resume.strip() or not job_description.strip():
        st.warning("Please enter both your resume and a job description.")

    else:
        resume_lower = resume.lower()
        job_lower = job_description.lower()

        # Find skills in both documents
        resume_skills = [
            skill for skill in skills
            if skill.lower() in resume_lower
        ]

        job_skills = [
            skill for skill in skills
            if skill.lower() in job_lower
        ]

        # Find matching and missing skills
        matching = [
            skill for skill in job_skills
            if skill in resume_skills
        ]

        missing = [
            skill for skill in job_skills
            if skill not in resume_skills
        ]

        # Calculate match percentage
        if job_skills:
            score = len(matching) / len(job_skills) * 100
        else:
            score = 0

        # Display results
        st.divider()
        st.header("Your Analysis Results")

        st.metric("Resume Match Score", f"{score:.1f}%")

        st.progress(score / 100)

        col3, col4 = st.columns(2)

        with col3:
            st.subheader("Matching Skills")
            if matching:
                for skill in matching:
                    st.success(skill)
            else:
                st.write("No matching skills found.")

        with col4:
            st.subheader("Skills to Develop")
            if missing:
                for skill in missing:
                    st.warning(skill)
            else:
                st.write("No missing skills detected.")

        st.info(
            "This is an initial keyword-based analysis, "
            "not a prediction of your hiring chances. "
            "Review all recommendations for accuracy."
        )
