"""Shared configuration for AI Resume Analyzer."""
from pathlib import Path

APP_NAME = "AI Resume Analyzer"
MAX_DOCUMENT_MB = 10
MAX_DOCUMENT_BYTES = MAX_DOCUMENT_MB * 1024 * 1024
# Compatibility aliases used by older callers.
MAX_PDF_MB = MAX_DOCUMENT_MB
MAX_PDF_BYTES = MAX_DOCUMENT_BYTES
BASE_DIR = Path(__file__).resolve().parent
SKILLS_FILE = BASE_DIR / "data" / "skills_database.json"

# The weights add to 100. Each item is scored from 0 to 1 based on detected evidence.
QUALITY_WEIGHTS = {
    "Contact information": 15,
    "Skills": 20,
    "Education": 15,
    "Projects": 20,
    "Experience": 20,
    "Certifications": 10,
}
