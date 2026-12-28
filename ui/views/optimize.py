"""Review suggested edits, tailor to the job, then export."""

import streamlit as st

from resumeai.ats.analyzer import comparable_scores, headline
from resumeai.export.report import report_pdf
from resumeai.optimize.rewriter import draft_summary, repeated_verbs, review_bullets, skills_to_highlight
from resumeai.optimize.tailor import Edits
from resumeai.security import safe_filename
from ui import components as c
from ui import state

version = state.require_resume()
analysis = version.analysis
resume, job, match = analysis.resume, analysis.job, analysis.match
draft = state.draft(version)
reviews = review_bullets(resume)

c.page_header("Optimize", "You approve every change. Automatic rewrites never add a number, skill or claim that is not already in your resume.")
if version.origin == "optimized":
    st.info("This version was already optimized. You can keep refining it.", icon=":material/info:")

points, summary_tab, skills_tab, export_tab = st.tabs(["1. Statements", "2. Summary", "3. Skills and order", "4. Preview and download"])

with points:
    changed = [r for r in reviews if r.changed]
    manual = [r for r in reviews if not r.changed and (r.prompts or r.verb_ideas)]
    fine = len(reviews) - len(changed) - len(manual)
    if not reviews:
        st.warning("No statements were found under experience or projects, so there is nothing to rewrite.", icon=":material/warning:")
    if changed:
        st.subheader(f"Suggested rewrites ({len(changed)})")
        st.write("Selected rewrites go into your new resume. Edit the wording or untick any that misstate what you did.")
    for i, r in enumerate(changed):
        with st.container(border=True, key=f"card_rewrite_{i}"):
            c.before_after(r.original, r.rewrite)
            use = st.checkbox("Use this", value=draft["accept"].get(r.original, True), key=f"use_{version.id}_{i}")
            draft["accept"][r.original] = use
            text = st.text_input("Final wording", value=draft["bullets"].get(r.original, r.rewrite),
                                 key=f"text_{version.id}_{i}", disabled=not use)  # fmt: skip
            draft["bullets"][r.original] = text
            c.note(" ".join(f"{x}." for x in r.changes))
            if r.verb_ideas:
                c.note("Stronger verbs, only if accurate: " + ", ".join(r.verb_ideas))
            for question in r.prompts:
                c.note(f"To strengthen it: {question}")
    if manual:
        st.subheader(f"Needs a detail from you ({len(manual)})")
        st.write("These cannot be improved without facts only you know. Answer the question by editing the line.")
    for i, r in enumerate(manual):
        with st.container(border=True, key=f"card_manual_{i}"):
            c.bullets(r.prompts or ["Start with a verb that says what you did."])
            text = st.text_input("Statement", value=draft["bullets"].get(r.original, r.original), key=f"manual_{version.id}_{i}")
            draft["bullets"][r.original] = text
            if r.verb_ideas:
                c.note("Verb ideas, only if accurate: " + ", ".join(r.verb_ideas))
    if fine:
        c.note(f"{fine} other statement(s) already read well.")
    for verb, (count, options) in repeated_verbs(resume).items():
        st.info(f"You open {count} statements with \"{verb}\". Alternatives: {', '.join(options) or 'vary the wording'}.", icon=":material/info:")

with summary_tab:
    current = resume.section("summary")
    if current:
        st.subheader("Your current summary")
        c.raw_text(current.text)
    st.subheader("Drafted from your resume")
    years = match.years_detected if match else None
    suggestion = draft_summary(resume, job, years)
    if suggestion:
        st.write("Built only from skills and results already in your resume, with the job's priorities first. Rewrite it in your own voice.")
        draft["use_summary"] = st.checkbox(
            "Replace my summary with this" if current else "Add this summary", value=draft["use_summary"], key=f"use_summary_{version.id}"
        )
        if draft["summary"] is None or draft.get("summary_source") != suggestion:
            draft["summary"], draft["summary_source"] = suggestion, suggestion
        draft["summary"] = st.text_area("Summary", value=draft["summary"], height=130, key=f"summary_{version.id}_{hash(suggestion)}")
    else:
        st.write("There is not enough detail in your resume to draft a summary honestly. Add skills or statements first.")

with skills_tab:
    if job:
        groups = skills_to_highlight(resume, job)
        ready = [*groups["add_to_skills"], *groups["name_explicitly"]]
        st.subheader("Add to your skills section")
        if ready:
            st.write("Your resume already supports these, but your skills section does not name them.")
            supported = st.multiselect("Supported by your resume", ready, default=[s for s in draft["skills"] if s in ready],
                                       key=f"ready_{version.id}")  # fmt: skip
        else:
            supported = []
            st.write("Your skills section already names every job skill your resume supports.")
        confirmed = []
        if groups["confirm"]:
            confirmed = st.multiselect(
                "Not found in your resume. Select only skills you genuinely have", groups["confirm"],
                default=[s for s in draft["skills"] if s in groups["confirm"]], key=f"confirm_{version.id}",
                help="Be ready to discuss anything you add in an interview.",
            )  # fmt: skip
        draft["skills"] = [*supported, *confirmed]
        st.subheader("Put the most relevant content first")
        draft["prioritize"] = st.toggle("List the job's skills first", value=draft["prioritize"], key=f"prioritize_{version.id}")
        draft["reorder"] = st.toggle("Within each role, move the most relevant statements up", value=draft["reorder"], key=f"reorder_{version.id}")
    else:
        st.info("Add a job description on the Dashboard to get skill and ordering suggestions.", icon=":material/info:")

edits = Edits(
    bullets={r.original: draft["bullets"][r.original].strip() or r.original
             for r in reviews if draft["accept"].get(r.original, True) and draft["bullets"].get(r.original, r.original) != r.original},
    summary=draft["summary"] if draft["use_summary"] else None,
    add_skills=draft["skills"] if job else [],
    prioritize_skills=bool(job and draft["prioritize"]),
    reorder_bullets=bool(job and draft["reorder"]),
)  # fmt: skip

with export_tab, state.friendly_errors():
    with st.spinner("Building and re-scanning your new resume"):
        result = state.optimized(analysis, edits)
    before, after = comparable_scores(analysis.ats, result.analysis.ats)
    left, right = st.columns(2)
    with left, st.container(border=True, key="card_after_ats", height="stretch"):
        band, tone = headline(after)
        c.score_ring(after, "ATS readiness after edits", band, tone, f"Was {before:.0f} on the same checks.")
    with right, st.container(border=True, key="card_after_match", height="stretch"):
        if result.analysis.match:
            new = result.analysis.match.score
            detail = f"Was {match.score:.0f}. " + (
                "Rewording alone rarely moves this; new, true evidence does." if abs(new - match.score) < 1 else "Reflects the skills and evidence you added.")  # fmt: skip
            from resumeai.matching.engine import match_band

            band, tone = match_band(new)
            c.score_ring(new, "Job match after edits", band, tone, detail)
        else:
            st.write("Add a job description to see how your edits change the match.")
    c.note("Measured by exporting the new file and scanning it again, using only checks that apply to both files.")

    name = safe_filename(resume.contact.name or version.label)
    with st.container(horizontal=True):
        st.download_button("Word resume", result.docx, f"{name}_resume.docx", type="primary", on_click="ignore",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           icon=":material/download:", key="dl_docx")  # fmt: skip
        if result.pdf:
            st.download_button("PDF resume", result.pdf, f"{name}_resume.pdf", "application/pdf", on_click="ignore",
                               icon=":material/download:", key="dl_pdf")  # fmt: skip
        st.download_button("Plain text", result.document.to_text(), f"{name}_resume.txt", "text/plain", on_click="ignore",
                           icon=":material/download:", key="dl_txt")  # fmt: skip
        st.download_button("Before and after report", report_pdf(resume, analysis.ats, job, match, reviews, result.analysis.ats),
                           f"{name}_final_report.pdf", "application/pdf", on_click="ignore", icon=":material/lab_profile:", key="dl_report")  # fmt: skip
        if st.button("Save as a version", icon=":material/bookmark_add:", key="save_version"):
            state.workspace().add(f"{version.label} (optimized)", result.analysis, "optimized")
            st.toast("Saved. Compare it on the Versions page.", icon=":material/check:")
    if result.pdf is None:
        st.warning("The PDF font does not cover some characters in your resume, so use the Word file.", icon=":material/warning:")
    st.write("Read it through before you apply. You are responsible for the accuracy of what you send.")
    c.document_preview(result.document)
