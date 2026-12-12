"""Create downloadable PDF and CSV analysis summaries."""
import csv
import io
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def build_csv(analysis: dict) -> bytes:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Section", "Item", "Value"])
    for key, value in analysis["personal"].items():
        writer.writerow(["Contact", key, value or "Not detected"])
    writer.writerow(["Skills", "Detected", ", ".join(analysis["skills"]) or "None detected"])
    writer.writerow(["Education", "Evidence", "; ".join(analysis["education"]["Education-related lines"]) or "None detected"])
    for section, data in analysis.get("sections", {}).items():
        writer.writerow(["Resume section", section, "; ".join(data["evidence"]) if data["detected"] else "Not detected"])
    for key in ("quality", "similarity", "coverage"):
        writer.writerow(["Scores", key, analysis.get(key) if analysis.get(key) is not None else "Not available"])
    if analysis.get("ats"):
        writer.writerow(["Scores", "Estimated ATS compatibility", analysis["ats"].get("score", "Not available")])
        for name, criterion in analysis["ats"].get("criteria", {}).items():
            writer.writerow(["ATS signal", name, f'{criterion["points"]}/{criterion["weight"]}'])
        for finding in analysis["ats"].get("findings", []):
            writer.writerow(["ATS finding", finding["title"], finding["evidence"] + " | " + finding["action"]])
    match = analysis.get("match")
    if match:
        writer.writerow(["Job matching", "Matching skills", ", ".join(match["matching_skills"])])
        writer.writerow(["Job matching", "Missing skills", ", ".join(match["missing_skills"])])
        writer.writerow(["Job matching", "Required priority skills", ", ".join(match.get("required_priority_skills", []))])
        writer.writerow(["Job matching", "Preferred skills", ", ".join(match.get("preferred_skills", []))])
        for skill, evidence in match.get("resume_evidence", {}).items():
            for item in evidence:
                writer.writerow(["Job evidence", skill, f'{item["section"]}: {item["text"]}'])
    for suggestion in analysis["recommendations"]:
        writer.writerow(["Recommendations", "Suggestion", suggestion])
    return output.getvalue().encode("utf-8-sig")


def build_pdf(analysis: dict) -> bytes:
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=letter)
    _, height = letter
    y = height - 50

    def write(text: str, bold: bool = False):
        nonlocal y
        # ReportLab's built-in Helvetica font has limited Unicode support.
        safe_text = str(text).encode("ascii", "replace").decode("ascii")
        for line in _wrap(safe_text, 92):
            if y < 55:
                page.showPage()
                y = height - 50
            page.setFont("Helvetica-Bold" if bold else "Helvetica", 10)
            page.drawString(45, y, line)
            y -= 15

    write("AI Resume Analyzer — Analysis Report", True)
    write("Scores are text-based indicators, not hiring probabilities.")
    write(f"Resume completeness score: {analysis['quality']}/100")
    write(f"Job description similarity: {analysis.get('similarity') if analysis.get('similarity') is not None else 'Not calculated'}%")
    write(f"Skills coverage: {analysis.get('coverage') if analysis.get('coverage') is not None else 'Not calculated'}%")
    if analysis.get("ats"):
        write(f"Estimated ATS parsing compatibility: {analysis['ats'].get('score', 'Not calculated')}/100")
        write(analysis["ats"].get("score_note", ""))
        write("ATS findings", True)
        for finding in analysis["ats"].get("findings", []):
            write(f'{finding["title"]}: {finding["evidence"]}. Next step: {finding["action"]}')
    write("Contact information", True)
    for key, value in analysis["personal"].items():
        write(f"{key}: {value or 'Not detected'}")
    write("Detected skills", True)
    write(", ".join(analysis["skills"]) or "None detected")
    write("Education evidence", True)
    write("; ".join(analysis["education"]["Education-related lines"]) or "None detected")
    write("Resume sections", True)
    for section, data in analysis.get("sections", {}).items():
        write(f"{section}: " + ("; ".join(data["evidence"]) if data["detected"] else "Not detected"))
    if analysis.get("match"):
        write("Matching skills", True)
        write(", ".join(analysis["match"]["matching_skills"]) or "None")
        write("Required priority skills: " + (", ".join(analysis["match"].get("required_priority_skills", [])) or "None detected"))
        write("Preferred skills: " + (", ".join(analysis["match"].get("preferred_skills", [])) or "None detected"))
        write("Evidence in experience or projects", True)
        for skill, evidence in analysis["match"].get("resume_evidence", {}).items():
            for item in evidence:
                write(f'{skill} — {item["section"]}: {item["text"]}')
        write("Missing skills", True)
        write(", ".join(analysis["match"]["missing_skills"]) or "None")
    write("Quality score breakdown", True)
    for label, item in analysis["quality_breakdown"].items():
        write(f"{label}: {item['points']} of {item['weight']} points")
    write("Suggestions", True)
    for item in analysis["recommendations"]:
        write("- " + item)
    page.save()
    return buffer.getvalue()


def _wrap(text: str, limit: int) -> list[str]:
    words, lines, current = text.split(), [], ""
    for word in words:
        if len(current) + len(word) + 1 > limit:
            lines.append(current)
            current = word
        else:
            current = (current + " " + word).strip()
    if current:
        lines.append(current)
    return lines or [""]
