"""Safely extract selectable text from PDF and DOCX bytes in memory."""
from io import BytesIO
from zipfile import BadZipFile, ZipFile
import xml.etree.ElementTree as ET
import pymupdf as fitz


class ResumeParseError(Exception):
    """Safe, user-facing PDF parsing error."""


def validate_pdf_upload(filename: str, pdf_bytes: bytes, max_bytes: int) -> None:
    """Validate extension, size, and PDF signature before attempting extraction."""
    if not filename.lower().endswith(".pdf"):
        raise ResumeParseError("Please upload a file with a .pdf extension.")
    if len(pdf_bytes) > max_bytes:
        raise ResumeParseError("The PDF exceeds the allowed upload size.")
    if b"%PDF-" not in pdf_bytes[:1024]:
        raise ResumeParseError("The uploaded file does not have a valid PDF signature.")


def extract_pdf_text(pdf_bytes: bytes) -> str:
    if not pdf_bytes:
        raise ResumeParseError("The uploaded PDF is empty.")
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
            text = "\n".join(page.get_text("text") for page in document)
    except Exception as exc:
        raise ResumeParseError("This file could not be read as a valid PDF.") from exc
    if not text.strip():
        raise ResumeParseError("No selectable text was found. This may be a scanned or image-only PDF; OCR is needed to read it.")
    return text.strip()


def validate_docx_upload(filename: str, document_bytes: bytes, max_bytes: int) -> None:
    """Validate a DOCX ZIP container and cap both compressed and expanded size."""
    if not filename.lower().endswith(".docx"):
        raise ResumeParseError("Please upload a .docx Word document.")
    if not document_bytes:
        raise ResumeParseError("The DOCX file is empty.")
    if len(document_bytes) > max_bytes:
        raise ResumeParseError("The DOCX exceeds the allowed upload size.")
    if not document_bytes.startswith(b"PK\x03\x04"):
        raise ResumeParseError("The uploaded file does not have a valid DOCX signature.")
    try:
        with ZipFile(BytesIO(document_bytes)) as archive:
            entries = archive.infolist()
            if len(entries) > 10000 or sum(item.file_size for item in entries) > 64 * 1024 * 1024:
                raise ResumeParseError("The expanded DOCX package is too large to process safely.")
            entry = archive.getinfo("word/document.xml")
            if entry.file_size > 32 * 1024 * 1024:
                raise ResumeParseError("The expanded DOCX document is too large to process safely.")
    except (BadZipFile, KeyError, OSError) as exc:
        raise ResumeParseError("This file could not be read as a valid DOCX document.") from exc


def extract_docx_text(document_bytes: bytes, max_expanded_bytes: int = 32 * 1024 * 1024) -> str:
    """Extract document paragraphs without executing or rendering embedded content."""
    if not document_bytes:
        raise ResumeParseError("The DOCX file is empty.")
    if not document_bytes.startswith(b"PK\x03\x04"):
        raise ResumeParseError("The uploaded file does not have a valid DOCX signature.")
    try:
        with ZipFile(BytesIO(document_bytes)) as archive:
            entries = archive.infolist()
            if len(entries) > 10000 or sum(item.file_size for item in entries) > 64 * 1024 * 1024:
                raise ResumeParseError("The expanded DOCX package is too large to process safely.")
            entry = archive.getinfo("word/document.xml")
            if entry.file_size > max_expanded_bytes:
                raise ResumeParseError("The expanded DOCX document is too large to process safely.")
            root = ET.fromstring(archive.read(entry))
    except (BadZipFile, KeyError, ET.ParseError, OSError) as exc:
        raise ResumeParseError("This file could not be read as a valid DOCX document.") from exc

    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs = []
    for paragraph in root.iter(f"{namespace}p"):
        parts = []
        for node in paragraph.iter():
            if node.tag == f"{namespace}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{namespace}tab":
                parts.append("\t")
            elif node.tag in (f"{namespace}br", f"{namespace}cr"):
                parts.append(" ")
        value = "".join(parts).strip()
        if value:
            paragraphs.append(value)
    text = "\n".join(paragraphs).strip()
    if not text:
        raise ResumeParseError("No readable text was found in this DOCX document.")
    return text


def extract_document_text(filename: str, document_bytes: bytes, max_bytes: int) -> str:
    """Validate and extract supported document formats entirely in memory."""
    lowered = filename.lower()
    if lowered.endswith(".pdf"):
        validate_pdf_upload(filename, document_bytes, max_bytes)
        return extract_pdf_text(document_bytes)
    if lowered.endswith(".docx"):
        validate_docx_upload(filename, document_bytes, max_bytes)
        return extract_docx_text(document_bytes)
    raise ResumeParseError("Please upload a selectable-text PDF or a .docx Word document.")
