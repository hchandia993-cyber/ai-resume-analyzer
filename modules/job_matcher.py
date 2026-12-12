"""Explainable job matching using sklearn TF-IDF and cosine similarity."""
import re
from functools import lru_cache
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from modules.education_extractor import extract_education
from modules.experience_extractor import extract_sections
from modules.skills_extractor import extract_skills, flatten_skills


@lru_cache(maxsize=1)
def _load_spacy_model():
    import spacy
    return spacy.load("en_core_web_sm")


def extract_keywords(text: str, limit: int = 20) -> list[str]:
    # Use spaCy tokenization and lemmas when the optional English model is installed.
    # The regex path keeps the core app usable when that model is unavailable.
    try:
        nlp = _load_spacy_model()
        words = [token.lemma_.lower() for token in nlp(text[:100000])
                 if token.is_alpha and len(token.lemma_) >= 3 and not token.is_stop]
    except (ImportError, OSError):
        words = re.findall(r"\b[a-zA-Z][a-zA-Z+#.-]{2,}\b", text.lower())
    stop = {"the", "and", "for", "with", "you", "will", "our", "are", "this", "that", "from", "have", "has", "your", "all", "who", "can", "job", "role", "work", "team", "using", "ability", "required", "preferred", "experience"}
    counts = {}
    for word in words:
        if word not in stop:
            counts[word] = counts.get(word, 0) + 1
    return [word for word, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]]


def compare_resume_to_job(resume_text: str, job_text: str) -> dict:
    resume_skills_by_category = extract_skills(resume_text)
    job_skills_by_category = extract_skills(job_text)
    resume_skills, job_skills = set(flatten_skills(resume_skills_by_category)), set(flatten_skills(job_skills_by_category))
    matching, missing = sorted(resume_skills & job_skills), sorted(job_skills - resume_skills)
    priorities = {skill: _skill_priority(skill, job_text) for skill in job_skills}
    importance = {skill: (1.5 if priority == "required" else 0.65 if priority == "preferred" else 1.0)
                  for skill, priority in priorities.items()}
    total_weight = sum(importance.values())
    weighted_coverage = (100.0 * sum(importance[skill] for skill in matching) / total_weight
                         if total_weight else None)
    preferred = sorted(skill for skill, priority in priorities.items() if priority == "preferred")
    required = sorted(skill for skill, priority in priorities.items() if priority == "required")
    category_breakdown = {
        category: {
            "matched": len(set(items) & resume_skills),
            "total": len(items),
            "score": round(100.0 * len(set(items) & resume_skills) / len(items), 1),
        }
        for category, items in job_skills_by_category.items() if items
    }
    resume_sections = extract_sections(resume_text)
    evidence_lines = []
    for section in ("Work Experience", "Internships", "Projects"):
        evidence_lines.extend((section, line) for line in resume_sections[section]["evidence"])
    evidence = {
        skill: [{"section": section, "text": line[:240]}
                for section, line in evidence_lines if skill.casefold() in line.casefold()]
        for skill in matching
    }
    similarity = None
    if job_text.strip() and resume_text.strip():
        try:
            matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5000).fit_transform([resume_text, job_text])
            similarity = round(float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0] * 100), 1)
        except ValueError:
            # Both texts may contain only punctuation, stop words, or terms too short to tokenize.
            similarity = None
    return {"similarity": similarity,
            "coverage": round(weighted_coverage, 1) if weighted_coverage is not None else None,
            "raw_coverage": round(100.0 * len(matching) / len(job_skills), 1) if job_skills else None,
            "resume_skills": sorted(resume_skills), "required_skills": sorted(job_skills),
            "required_priority_skills": required, "preferred_skills": preferred,
            "matching_skills": matching, "missing_skills": missing,
            "category_breakdown": category_breakdown, "resume_evidence": evidence,
            "education_evidence": extract_education(resume_text)["Education-related lines"],
            "keywords": extract_keywords(job_text)}


def _skill_priority(skill: str, job_text: str) -> str:
    """Infer stated priority from the most recent requirement label near the skill."""
    lowered = job_text.casefold()
    needle = skill.casefold()
    position = lowered.find(needle)
    if position < 0:
        return "listed"
    prefix = lowered[:position]
    markers = [(match.start(), match.group(0)) for match in re.finditer(
        r"\b(required|required qualifications?|must[- ]have|essential|minimum requirements?|need to have|preferred|nice to have|bonus|desirable)\b",
        prefix,
    )]
    if markers:
        marker = markers[-1][1]
        return "preferred" if marker in {"preferred", "nice to have", "bonus", "desirable"} else "required"

    # Also recognize suffix wording such as "Python (preferred)".
    suffix = lowered[position + len(needle):]
    clause = re.split(r"[;.!?\n]", suffix, maxsplit=1)[0]
    if re.search(r"\b(preferred|nice to have|bonus|desirable|plus)\b", clause):
        return "preferred"
    if re.search(r"\b(required|essential|must[- ]have)\b", clause):
        return "required"
    return "listed"
