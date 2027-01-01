"""Create a downloadable candidate guidance PDF without external services."""
import io
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether

DISCLAIMER = "Role suggestions are educational decision support based on a small, curated dataset; scores are not hiring probabilities or guarantees. Review all extracted information and confirm inferred skills."


def create_pdf(profile, skills, ranked, gap, suggestions):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=44, bottomMargin=44,
                            title="AI Resume Intelligence - Career Guidance")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontSize=9, leading=13, spaceAfter=6, alignment=TA_LEFT))
    styles["Title"].textColor = colors.HexColor("#123749")
    styles["Heading2"].textColor = colors.HexColor("#126b68")
    elements = []

    def p(content, style="BodySmall"):
        elements.append(Paragraph(escape(str(content)), styles[style]))

    def section(title):
        elements.append(Spacer(1, 6))
        p(title, "Heading2")

    p("AI Resume Intelligence", "Title")
    p("Personal career guidance report")
    p("Candidate: " + (profile.get("name") or "Not specified"))
    p(DISCLAIMER)
    section("1. Reviewed profile")
    for field in ("education", "skills", "projects", "experience", "internships", "certifications", "activities"):
        p(field.capitalize() + ": " + (profile.get(field) or "Not provided"))
    section("2. Skill evidence")
    if not skills:
        p("No recognised skills yet.")
    for skill in skills:
        p(f"{skill['name']} | {skill['kind']} | {skill['status'].replace('_', ' ')}")
        p(f"Evidence ({skill['source']}): {skill['evidence']}")
    section("3. Career recommendations")
    for role in ranked[:5]:
        p(f"{role['name']} — {role['score']}/100 suitability indicator")
        p(role["explanation"])
    section("4. Target role: " + gap["role"])
    for title, key in (("Available", "available"), ("Missing", "missing"), ("Needs improvement", "improving")):
        p(title + ": " + (", ".join(e["skill"] for e in gap[key]) or "None"))
    section("5. Prioritised learning roadmap")
    if not gap["roadmap"]:
        p("All listed skills are marked available. Continue practising with real projects.")
    for index, step in enumerate(gap["roadmap"], 1):
        elements.append(KeepTogether([Paragraph(escape(f"{index}. {step['skill']} (priority {step['priority']}/3)"), styles["BodyText"]),
                                      Paragraph(escape(step["activity"]), styles["BodySmall"])]))
    section("6. Resume improvements")
    for idea in suggestions:
        p("• " + idea)
    p("Do not add skills or accomplishments you cannot substantiate.")
    def footer(canvas, document):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(42, 24, "AI Resume Intelligence | Private career guidance")
        canvas.drawRightString(A4[0]-42, 24, str(document.page))
    doc.build(elements, onFirstPage=footer, onLaterPages=footer)
    buffer.seek(0)
    return buffer
