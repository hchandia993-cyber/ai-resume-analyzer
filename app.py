"""Streamlit interface for the local, explainable AI Resume Analyzer."""
from pathlib import Path
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import plotly.express as px
from config import APP_NAME, BASE_DIR, MAX_DOCUMENT_BYTES, MAX_DOCUMENT_MB
from modules.resume_parser import extract_document_text, ResumeParseError
from modules.personal_info import extract_personal_info
from modules.skills_extractor import extract_skills, flatten_skills
from modules.education_extractor import extract_education
from modules.experience_extractor import extract_sections
from modules.resume_scorer import score_resume
from modules.job_matcher import compare_resume_to_job
from modules.recommendations import generate_recommendations
from modules.report_generator import build_pdf, build_csv
from modules.ats_analyzer import analyze_ats
from modules.ai_service import ai_configuration, generate_resume_review, AIServiceError

st.set_page_config(page_title=APP_NAME, page_icon="📄", layout="wide")
st.markdown((BASE_DIR / "assets" / "style.css").read_text(encoding="utf-8"), unsafe_allow_html=True)
st.session_state.setdefault("resume_text", "")
st.session_state.setdefault("filename", "")

with st.sidebar:
    st.markdown("## 📄 Resume IQ")
    st.caption("Private, local resume analysis")
    page_name = st.radio("Navigation", ["Home", "Upload Resume", "Resume Analysis", "Job Matching", "ATS Compatibility", "Recommendations", "About Project"], label_visibility="collapsed")
    st.divider()
    st.caption("The app does not save uploaded files to a database.")


def analyze(job_text: str = "") -> dict:
    text = st.session_state.resume_text
    personal = extract_personal_info(text)
    categorized = extract_skills(text)
    skills = flatten_skills(categorized)
    education = extract_education(text)
    sections = extract_sections(text)
    quality = score_resume(personal, skills, education, sections)
    match = compare_resume_to_job(text, job_text) if job_text.strip() else None
    recs = generate_recommendations(personal, skills, education, sections, match)
    ats = analyze_ats(text, job_text, st.session_state.filename.rsplit(".", 1)[-1].upper())
    return {"personal": personal, "skills": skills, "categorized_skills": categorized,
            "education": education, "sections": sections, "quality": quality["score"],
            "quality_breakdown": quality["breakdown"], "match": match,
            "similarity": match["similarity"] if match else None,
            "coverage": match["coverage"] if match else None, "ats": ats,
            "recommendations": recs}


def require_resume() -> bool:
    if not st.session_state.resume_text:
        st.info("Upload a text-based PDF or DOCX first to see analysis.")
        return False
    return True


def show_metrics(result: dict):
    a, b, c, d = st.columns(4)
    a.metric("Resume quality", f"{result['quality']}/100")
    b.metric("Detected skills", len(result["skills"]))
    c.metric("Job similarity", f"{result['similarity']}%" if result["similarity"] is not None else "Add job description")
    d.metric("Skills coverage", f"{result['coverage']}%" if result["coverage"] is not None else "Add job description")


def upload_panel():
    st.markdown("### Upload a resume")
    uploaded = st.file_uploader("Choose a PDF or DOCX resume", type=["pdf", "docx"], help=f"PDF or DOCX, up to {MAX_DOCUMENT_MB} MB. Analysis occurs in memory.")
    if uploaded is not None:
        st.write(f"Selected file: **{uploaded.name}**")
        try:
            uploaded_bytes = uploaded.getvalue()
            st.session_state.resume_text = extract_document_text(uploaded.name, uploaded_bytes, MAX_DOCUMENT_BYTES)
            st.session_state.filename = uploaded.name
            st.success("Resume text extracted. Review it below before using the analysis.")
        except ResumeParseError as error:
            st.session_state.resume_text = ""
            st.error(str(error))
    if st.session_state.resume_text:
        with st.expander("Review extracted resume text"):
            st.text_area("Extracted text", st.session_state.resume_text, height=260, disabled=True)


st.markdown(f'<div class="hero"><h1>{APP_NAME}</h1><p>Understand your resume, see job alignment, and find practical next steps.</p></div>', unsafe_allow_html=True)

if page_name == "Home":
    st.subheader("Dashboard overview")
    st.markdown('<div class="note">Scores describe document completeness and text similarity. They do not predict hiring outcomes.</div>', unsafe_allow_html=True)
    if not st.session_state.resume_text:
        st.markdown("#### Get started")
        st.write("1. Upload a selectable-text PDF or DOCX.  2. Review the extracted text.  3. Compare recognized skills with a job description.")
        upload_panel()
    else:
        result = analyze()
        show_metrics(result)
        st.success(f"Loaded: {st.session_state.filename}")
        st.write("Open **Job Matching** to compare the resume to a job description, or **ATS Compatibility** for transparent parsing checks.")
elif page_name == "Upload Resume":
    upload_panel()
elif page_name == "Resume Analysis":
    if require_resume():
        result = analyze()
        show_metrics(result)
        st.subheader("Resume quality score")
        st.caption("Transparent completeness rubric, not an industry-standard or hiring score.")
        breakdown = pd.DataFrame([{"Category": k, "Points": v["points"], "Available points": v["weight"], "Evidence found": "Yes" if v["present"] else "No"} for k, v in result["quality_breakdown"].items()])
        st.dataframe(breakdown, hide_index=True, use_container_width=True)
        figure, axis = plt.subplots(figsize=(8, 3.5))
        axis.barh(breakdown["Category"], breakdown["Points"], color="#2b6cb0")
        axis.set_xlabel("Points earned")
        axis.set_xlim(0, max(breakdown["Available points"].max(), 1))
        axis.invert_yaxis()
        figure.tight_layout()
        st.pyplot(figure)
        plt.close(figure)
        left, right = st.columns(2)
        with left:
            st.subheader("Contact details")
            st.json(result["personal"])
            st.subheader("Education evidence")
            st.json(result["education"])
        with right:
            st.subheader("Detected skills")
            st.write(f"{len(result['skills'])} skill phrases found")
            for category, found in result["categorized_skills"].items():
                if found:
                    st.markdown(f"**{category}:** " + ", ".join(found))
            st.subheader("Sections detected")
            for name, section in result["sections"].items():
                st.markdown(f"**{name}:** " + ("Detected" if section["detected"] else "Not detected"))
                if section["evidence"]:
                    st.caption(" · ".join(section["evidence"]))
        st.subheader("Download report")
        st.download_button("Download PDF report", build_pdf(result), file_name="resume_analysis_report.pdf", mime="application/pdf")
        st.download_button("Download CSV report", build_csv(result), file_name="resume_analysis_report.csv", mime="text/csv")
        with st.expander("Optional AI resume review"):
            configuration = ai_configuration()
            if not configuration["configured"]:
                st.info("AI review is disabled until the server owner configures " + " and ".join(configuration["missing_variables"]) + ". The Vercel website is static and does not currently have this AI backend.")
            else:
                st.warning("If you continue, the extracted resume text and any job description you add below will be sent to OpenAI for this request. They are not saved by this app. Review the text and remove details you do not want to share.")
                ai_job_text = st.text_area("Optional job description for the AI review", key="ai-review-job")
                consent = st.checkbox("I understand and consent to send this resume text and optional job description to OpenAI for this review.", key="ai-review-consent")
                if st.button("Generate evidence-based AI review", disabled=not consent):
                    try:
                        with st.spinner("Requesting a review from the configured AI provider…"):
                            review = generate_resume_review(st.session_state.resume_text, ai_job_text, consent_given=consent)
                        st.markdown(review)
                    except AIServiceError as error:
                        st.error(str(error))
elif page_name == "Job Matching":
    if require_resume():
        job_text = st.text_area("Paste the job description", height=240, placeholder="Paste the complete job description here...")
        if job_text.strip():
            result = analyze(job_text)
            match = result["match"]
            st.subheader("Job matching results")
            show_metrics(result)
            count_a, count_b = st.columns(2)
            count_a.metric("Matching skills", len(match["matching_skills"]))
            count_b.metric("Missing skills", len(match["missing_skills"]))
            st.caption("Text similarity is a general wording signal. Weighted skills match gives more weight to explicitly required skills and less to preferred skills. Neither is a hiring probability or proof of proficiency.")
            left, right = st.columns(2)
            with left:
                st.markdown("**Matching skills**")
                st.write(", ".join(match["matching_skills"]) if match["matching_skills"] else "No recognized matching skills found.")
                st.markdown("**Missing recognized skills**")
                st.write(", ".join(match["missing_skills"]) if match["missing_skills"] else "No recognized missing skills found.")
                st.markdown("**Priority in the job description**")
                st.write("Required: " + (", ".join(match["required_priority_skills"]) or "None detected"))
                st.write("Preferred: " + (", ".join(match["preferred_skills"]) or "None detected"))
            with right:
                st.markdown("**Frequent job description keywords**")
                st.write(", ".join(match["keywords"]) or "No keywords found.")
                st.markdown("**Detected skill groups**")
                st.dataframe(pd.DataFrame([{"Group": category, "Matched": data["matched"], "Recognized": data["total"], "Text alignment": f'{data["score"]}%'} for category, data in match["category_breakdown"].items()]), hide_index=True, use_container_width=True)
                if match["required_skills"]:
                    chart = pd.DataFrame({"Type": ["Matched", "Missing"], "Count": [len(match["matching_skills"]), len(match["missing_skills"])]})
                    st.plotly_chart(px.pie(chart, names="Type", values="Count", hole=.55, color_discrete_sequence=["#3182ce", "#cbd5e0"]), use_container_width=True)
            st.download_button("Download job match report (PDF)", build_pdf(result), file_name="job_match_report.pdf", mime="application/pdf")
            st.download_button("Download job match report (CSV)", build_csv(result), file_name="job_match_report.csv", mime="text/csv")
        else:
            st.info("Paste a job description to calculate similarity and skills coverage. Metrics remain unavailable until text is provided.")
elif page_name == "ATS Compatibility":
    if require_resume():
        job_text = st.text_area("Optional: paste a target job description for keyword checks", height=180)
        result = analyze_ats(st.session_state.resume_text, job_text, st.session_state.filename.rsplit(".", 1)[-1].upper())
        st.metric("Estimated parsing compatibility", f'{result["score"]}/100')
        st.caption(result["score_note"])
        st.dataframe(pd.DataFrame([{"Signal": name, "Points": f'{value["points"]}/{value["weight"]}'} for name, value in result["criteria"].items()]), hide_index=True, use_container_width=True)
        st.subheader("Findings and next steps")
        for finding in result["findings"]:
            st.markdown(f'**{finding["title"]}**  \nEvidence: {finding["evidence"]}  \nNext step: {finding["action"]}')
        with st.expander("Parsed resume preview"):
            st.text(result["parsed_preview"])
elif page_name == "Recommendations":
    if require_resume():
        job_text = st.text_area("Optional: paste a job description for targeted suggestions", height=180)
        for suggestion in analyze(job_text)["recommendations"]:
            st.markdown(f"- {suggestion}")
elif page_name == "About Project":
    st.subheader("How the analysis works")
    st.markdown("""
**PDF and DOCX extraction:** PyMuPDF reads selectable PDF text; the Python standard library extracts DOCX paragraphs from the Word XML package in memory. Image-only scans need OCR, which this project does not perform.

**Skill extraction:** Case-insensitive regular expressions search for known phrases from `data/skills_database.json`. Detection means the phrase appears; it does not verify proficiency. Extend the JSON file to add skills.

**TF-IDF and cosine similarity:** TF-IDF gives more weight to words useful in one document and less to words common everywhere. Cosine similarity compares the direction of the two weighted word vectors. This is a text overlap signal, not candidate quality or hiring likelihood.

**Skills alignment:** recognized job skills are compared with resume phrases. Explicitly required skills receive higher weight than preferred skills. Resume mentions in detected work and project evidence are shown separately; phrase detection does not verify proficiency. If no dictionary skills are found in the job text, skill coverage is unavailable.

**ATS estimate:** A transparent heuristic uses contact extraction, recognizable sections, text readability, text-flow hints, and optional job skill alignment. It is not calibrated to any commercial ATS. Font/layout inspection is limited, especially for DOCX.

**Resume quality:** contact (15), skills (20), education (15), projects (20), experience or internship (20), certifications (10). Points are awarded when the app detects evidence; this is a simple completeness rubric, not an industry standard.

**Privacy:** The app does not write uploaded files to a database. Resume content remains in Streamlit's running session memory and is not sent to an external API. Use a private device for sensitive documents.
""")
