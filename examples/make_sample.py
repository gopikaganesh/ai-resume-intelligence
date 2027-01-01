"""Generate fictional example documents for local demonstration."""
from pathlib import Path
import fitz
from docx import Document

ROOT = Path(__file__).parent
LINES = [
    "Asha Demo", "asha@example.invalid", "Education", "BSc Computer Science",
    "Skills", "Python, SQL, Excel, Data visualization", "Projects",
    "Built a college website and collaborated with classmates.",
    "Created reports from a sample dataset and presented the findings.",
    "Internships", "Participated in a fictional campus analytics placement.",
    "Certifications", "Introductory Python coursework (fictional example).",
]
doc = Document()
for line in LINES:
    doc.add_paragraph(line)
doc.save(ROOT / "sample_resume.docx")
pdf = fitz.open()
page = pdf.new_page()
for n, line in enumerate(LINES):
    page.insert_text((55,55+18*n), line, fontsize=12)
pdf.save(ROOT / "sample_resume.pdf")
pdf.close()
