"""Transparent ATS-style parsing checks based on text evidence, never vendor scores."""
import re
from collections import Counter

from modules.education_extractor import extract_education
from modules.experience_extractor import extract_sections
from modules.job_matcher import compare_resume_to_job
from modules.personal_info import extract_personal_info


def analyze_ats(resume_text: str, job_text: str = "", file_type: str = "PDF",
                layout_hints: dict | None = None) -> dict:
    """Estimate parsing compatibility from inspectable signals and explain the rubric."""
    clean = resume_text.strip()
    personal = extract_personal_info(clean)
    sections = extract_sections(clean)
    education = extract_education(clean)
    lines = [line.strip() for line in clean.splitlines() if line.strip()]
    words = re.findall(r"[A-Za-z0-9+#.-]+", clean)
    duplicate_lines = sorted(line for line, count in Counter(lines).items() if count > 1)
    odd_symbols = sum(1 for char in clean if char in "�□■")
    symbol_ratio = odd_symbols / max(len(clean), 1)

    section_presence = {
        "Contact details": bool(personal["Email"] and personal["Phone"]),
        "Education": bool(education["Education-related lines"]),
        "Work experience": sections["Work Experience"]["detected"] or sections["Internships"]["detected"],
        "Projects": sections["Projects"]["detected"],
        "Skills": bool(re.search(r"\bskills?\b", clean, re.I)),
        "Certifications": sections["Certifications"]["detected"],
    }
    core_count = sum(section_presence.values())
    layout_hints = layout_hints or {}
    target_match = compare_resume_to_job(clean, job_text) if job_text.strip() else None

    criteria = {
        "Contact parsing": {"weight": 15, "points": 15 if section_presence["Contact details"] else (8 if personal["Email"] or personal["Phone"] else 0)},
        "Recognized sections": {"weight": 25, "points": round(25 * core_count / len(section_presence))},
        "Readable extracted text": {"weight": 20, "points": 20 if len(words) >= 120 and len(lines) >= 10 else (12 if len(words) >= 40 else (5 if words else 0))},
        "Text flow signals": {"weight": 20, "points": 20},
    }
    if target_match and target_match["coverage"] is not None:
        criteria["Job skill alignment"] = {
            "weight": 20,
            "points": round(20 * target_match["coverage"] / 100),
        }

    findings = []
    if not personal["Email"]:
        findings.append({"level": "warning", "title": "Email not detected", "evidence": "No email pattern found in extracted text.", "action": "Check that your email appears as selectable text near the top of the resume."})
    if not personal["Phone"]:
        findings.append({"level": "warning", "title": "Phone number not detected", "evidence": "No phone pattern found in extracted text.", "action": "Review the parsed preview and add a clearly formatted contact number if you want it included."})
    missing_sections = [name for name, present in section_presence.items() if not present]
    if missing_sections:
        findings.append({"level": "info", "title": "Sections not recognized", "evidence": ", ".join(missing_sections), "action": "Use simple, explicit headings and confirm the parsed preview contains the section text."})
    if not clean:
        findings.append({"level": "warning", "title": "No text extracted", "evidence": "The parsed document preview is empty.", "action": "Use a text-based PDF or DOCX file. Scanned PDFs need OCR before this analyzer can read them."})
    if layout_hints.get("multi_column_likely"):
        criteria["Text flow signals"]["points"] = max(0, criteria["Text flow signals"]["points"] - 6)
        findings.append({"level": "warning", "title": "Possible multi-column layout", "evidence": "PDF text positions show repeated large horizontal gaps across lines.", "action": "Review the parsed preview. Consider a single-column copy if the reading order appears mixed."})
    if layout_hints.get("repeated_header_footer"):
        criteria["Text flow signals"]["points"] = max(0, criteria["Text flow signals"]["points"] - 3)
        findings.append({"level": "info", "title": "Repeated header or footer text", "evidence": "Similar text appears in page-margin positions on multiple pages.", "action": "Keep essential contact or section information in the main document body."})
    if any(len(line) > 240 for line in lines):
        criteria["Text flow signals"]["points"] = max(0, criteria["Text flow signals"]["points"] - 4)
        findings.append({"level": "info", "title": "Long extracted lines", "evidence": "At least one extracted line is unusually long.", "action": "Inspect the parsed preview for merged columns, tables, or missing line breaks."})
    if duplicate_lines:
        criteria["Text flow signals"]["points"] = max(0, criteria["Text flow signals"]["points"] - min(5, len(duplicate_lines)))
        findings.append({"level": "info", "title": "Repeated text detected", "evidence": "; ".join(duplicate_lines)[:300], "action": "Remove accidental duplicate lines if they are not intentional."})
    if symbol_ratio > 0.015:
        criteria["Readable extracted text"]["points"] = max(0, criteria["Readable extracted text"]["points"] - 6)
        findings.append({"level": "warning", "title": "Unusual replacement characters", "evidence": f"{symbol_ratio:.1%} of extracted characters are replacement or box symbols.", "action": "Check the source file's text encoding and the parsed preview."})
    if file_type.upper() == "DOCX":
        findings.append({"level": "info", "title": "Visual formatting not inspected", "evidence": "DOCX text was extracted, but this browser analyzer does not evaluate its font or page layout.", "action": "Review the original document visually before submitting it."})
    elif file_type.upper() == "PDF" and not layout_hints:
        findings.append({"level": "info", "title": "Visual checks are limited", "evidence": "Only extracted text signals are available for this file.", "action": "Review the parsed preview. This is an estimate, not a test against a commercial ATS."})
    if not job_text.strip():
        findings.append({"level": "info", "title": "No target job supplied", "evidence": "Job-specific keywords were not assessed because no target job description was provided.", "action": "Add a job description in Role alignment for a job-specific keyword review."})
    if not findings:
        findings.append({"level": "success", "title": "No text-flow warnings found", "evidence": "The available extraction checks did not flag common parsing issues.", "action": "Still review the parsed preview before using the document."})

    available = sum(item["weight"] for item in criteria.values())
    earned = sum(max(0, min(item["weight"], item["points"])) for item in criteria.values())
    score = round(100 * earned / available) if available else None
    return {
        "score": score,
        "label": "Estimated parsing compatibility",
        "criteria": criteria,
        "section_presence": section_presence,
        "recognized_sections": core_count,
        "missing_sections": missing_sections,
        "word_count": len(words),
        "line_count": len(lines),
        "layout_hints": layout_hints,
        "job_match": target_match,
        "findings": findings,
        "parsed_preview": clean[:4000],
        "score_note": "This transparent estimate uses document text and extraction signals. It is not an exact score from any commercial ATS and does not assess candidate quality.",
    }
