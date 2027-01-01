"""Read supported file formats and extract a reviewable profile."""
import io
import re
import zipfile
from pathlib import Path
import fitz
from docx import Document

MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TEXT = 100_000
MAX_PAGES = 30
FIELDS = ("education", "skills", "projects", "experience", "internships", "certifications", "activities")
HEADINGS = {
    "education": ("education", "academic qualifications", "academics", "qualifications", "academic background"),
    "skills": ("skills", "technical skills", "soft skills", "core skills", "skills and tools", "competencies"),
    "projects": ("projects", "academic projects", "personal projects", "project experience"),
    "experience": ("experience", "work experience", "professional experience", "employment", "work history"),
    "internships": ("internship", "internships", "industrial training"),
    "certifications": ("certification", "certifications", "certificates", "courses and certifications"),
    "activities": ("activities", "achievements", "volunteering", "extracurricular activities", "leadership"),
}
HEADER = {alias: k for k, aliases in HEADINGS.items() for alias in aliases}
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d ().-]{7,20}\d)(?!\w)")


class ResumeError(ValueError):
    """A file cannot be processed safely or reliably."""


def extract_text(filename: str, data: bytes) -> str:
    """Extract readable text; no OCR and no external network requests."""
    ext = Path(filename).suffix.lower()
    if ext not in (".pdf", ".docx"):
        raise ResumeError("Only PDF and DOCX resumes are supported.")
    if not data or len(data) > MAX_FILE_BYTES:
        raise ResumeError("Choose a non-empty file no larger than 8 MB.")
    try:
        if ext == ".pdf":
            if not data.startswith(b"%PDF-"):
                raise ResumeError("This file does not contain a valid PDF.")
            with fitz.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise ResumeError("Password-protected PDFs are not supported.")
                if len(doc) > MAX_PAGES:
                    raise ResumeError("Resumes must have 30 pages or fewer.")
                text = "\n".join(page.get_text(sort=True) for page in doc)
        else:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                files = archive.infolist()
                if len(files) > 1000 or sum(f.file_size for f in files) > 40 * 1024 * 1024:
                    raise ResumeError("DOCX expands beyond the safe size limit.")
                if "word/document.xml" not in archive.namelist():
                    raise ResumeError("This file does not contain a valid DOCX document.")
            doc = Document(io.BytesIO(data))
            lines = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                for row in table.rows:
                    lines.append(" | ".join(c.text for c in row.cells))
            text = "\n".join(lines)
    except ResumeError:
        raise
    except Exception as exc:
        raise ResumeError("Cannot read this file. Export a new PDF or DOCX and try again.") from exc
    text = text.replace("\x00", "").strip()
    if len(text) < 25 or not re.search(r"[A-Za-z]{3}", text):
        raise ResumeError("No readable resume text found. Please upload a text-based file; scanned PDFs need OCR first.")
    if len(text) > MAX_TEXT:
        raise ResumeError("Resume text exceeds 100,000 characters.")
    return text


def parse_profile(text: str) -> dict:
    """Heuristic headings and contact extraction, not a guarantee of accuracy."""
    profile = {key: "" for key in ("name", "email", "phone", *FIELDS, "other")}
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    m = EMAIL.search(text)
    profile["email"] = m.group(0) if m else ""
    for p in PHONE.finditer("\n".join(lines[:12])):
        if 9 <= len(re.sub(r"\D", "", p.group())) <= 15:
            profile["phone"] = p.group().strip()
            break
    for line in lines[:5]:
        candidate = line.strip(" -•")
        if (2 <= len(candidate.split()) <= 5 and len(candidate) <= 70
                and re.fullmatch(r"[\w.' -]+", candidate, flags=re.UNICODE)
                and not any(ch.isdigit() for ch in candidate)
                and candidate.lower() not in HEADER
                and candidate.lower() not in ("resume", "curriculum vitae", "student resume", "profile", "summary")):
            profile["name"] = candidate
            break
    current = "other"
    sections = {k: [] for k in (*FIELDS, "other")}
    for line in lines:
        stripped = line.lstrip("•-* ").strip()
        heading, sep, inline = stripped.partition(":")
        key = HEADER.get(heading.lower().strip())
        if key and (sep or heading == stripped):
            current = key
            if inline.strip():
                sections[current].append(inline.strip())
            continue
        if line == profile["name"] or EMAIL.fullmatch(line) or (profile["phone"] and line == profile["phone"]):
            continue
        sections[current].append(line)
    for key, values in sections.items():
        profile[key] = "\n".join(values)
    return profile
