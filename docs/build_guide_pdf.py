"""Produce the printable implementation report from the versioned Markdown guide."""
from pathlib import Path
import re
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Preformatted, Table, TableStyle, Spacer, PageBreak

ROOT = Path(__file__).parent
SOURCE = ROOT / "STUDENT_GUIDE.md"
OUT = ROOT / "Implementation_Report.pdf"
INK = colors.HexColor("#16384A")
TEAL = colors.HexColor("#116A65")
GRAY = colors.HexColor("#526777")
PALE = colors.HexColor("#EEF6F5")
STYLES = getSampleStyleSheet()
for name, size, leading, color, space in [
    ("GuideBody", 10.3, 15, INK, 7), ("GuideSmall", 8.8, 12, INK, 3),
    ("GuideH1", 18, 23, TEAL, 11), ("GuideH2", 13, 18, TEAL, 8),
    ("GuideBullet", 10, 14, INK, 5), ("GuideTable", 8.9, 12, INK, 2),
    ("GuideTableHead", 8.9, 12, colors.white, 2),
]:
    STYLES.add(ParagraphStyle(name=name,fontName="Helvetica-Bold" if name in ("GuideH1","GuideH2","GuideTableHead") else "Helvetica",fontSize=size,leading=leading,textColor=color,spaceAfter=space,keepWithNext=name in ("GuideH1","GuideH2"),wordWrap="LTR"))
STYLES.add(ParagraphStyle(name="Cover",fontName="Helvetica-Bold",fontSize=33,leading=39,textColor=INK,spaceAfter=18))
STYLES.add(ParagraphStyle(name="CoverSub",fontSize=18,leading=25,textColor=TEAL,spaceAfter=20))
STYLES.add(ParagraphStyle(name="CodeBlock",fontName="Courier",fontSize=8.4,leading=12.5,textColor=INK,backColor=PALE,borderPadding=8,spaceBefore=5,spaceAfter=12))
STYLES.add(ParagraphStyle(name="TOCItem",fontSize=11,leading=17,textColor=INK,spaceAfter=3))


def inline(s):
    s=escape(s.replace("—"," – ").replace("→"," > ").replace("×"," x ").replace("–","-"))
    s=re.sub(r"`([^`]+)`",r'<font name="Courier">\1</font>',s)
    s=re.sub(r"\*\*([^*]+)\*\*",r'<b>\1</b>',s)
    return s


def para(s, style="GuideBody"):
    return Paragraph(inline(s),STYLES[style])


def render():
    lines=SOURCE.read_text(encoding="utf8").splitlines()
    doc=SimpleDocTemplate(str(OUT),pagesize=A4,rightMargin=42,leftMargin=42,topMargin=48,bottomMargin=45,title="AI Resume Intelligence - Student Implementation Guide",author="Project documentation")
    blocks=[Spacer(1,80),para("FINAL-YEAR ACADEMIC PROJECT","GuideH2"),Spacer(1,15),
            para("AI Resume<br/>Intelligence".replace("<br/>"," "),"Cover"),para("Student implementation guide and project report","CoverSub"),
            para("Python · Flask · SQLite · Rule-based NLP · scikit-learn","GuideH2"),Spacer(1,22),
            para("A complete guide from requirements to source code, system architecture, algorithms, test results, setup, demonstration and viva questions."),
            Spacer(1,20),para("EDUCATIONAL PROTOTYPE","GuideH2"),
            para("This system provides career exploration and learning guidance. Suitability indicators are not hiring probabilities."),
            PageBreak(),para("Contents","GuideH1")]
    for line in lines:
        if line.startswith("### "):
            blocks.append(para(line[4:],"TOCItem"))
    blocks.append(PageBreak())
    i=0
    while i<len(lines):
        line=lines[i].strip()
        if not line or line.startswith("# ") or line.startswith("## "):
            i+=1;continue
        if line.startswith("```"):
            code=[];i+=1
            while i<len(lines) and not lines[i].startswith("```"):
                code.append(lines[i]);i+=1
            i+=1
            blocks.append(Preformatted("\n".join(code),STYLES["CodeBlock"],maxLineLength=94))
            continue
        if line.startswith("|"):
            rows=[]
            while i<len(lines) and lines[i].strip().startswith("|"):
                cells=[c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"[:\- ]+",c) for c in cells): rows.append(cells)
                i+=1
            if rows:
                n=len(rows[0]);width=A4[0]-84
                widths=[width*.34,width*.66] if n==2 else [width*.42,width*.4,width*.18] if n==3 and rows[0][-1]=="Observed" else [width/n]*n
                formatted=[[para(c,"GuideTableHead" if r==0 else "GuideTable") for c in row] for r,row in enumerate(rows)]
                t=Table(formatted,colWidths=widths,repeatRows=1,hAlign="LEFT",splitByRow=1)
                t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),TEAL),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,PALE]),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),("LINEBELOW",(0,0),(-1,-1),.3,colors.HexColor("#D9E6E4"))]))
                blocks += [t,Spacer(1,12)]
            continue
        if line.startswith("### "):
            blocks.append(Spacer(1,9));blocks.append(para(line[4:],"GuideH1"))
        elif line.startswith("**") and line.endswith("**") and len(line)<100:
            blocks.append(para(line.strip("*"),"GuideH2"))
        elif line.startswith("- "):
            blocks.append(para("• "+line[2:],"GuideBullet"))
        else:
            blocks.append(para(line))
        i+=1
    def page(canvas,doc):
        w,h=A4
        canvas.setStrokeColor(TEAL);canvas.setLineWidth(2);canvas.line(42,h-27,w-42,h-27)
        canvas.setFont("Helvetica",8);canvas.setFillColor(GRAY)
        canvas.drawString(42,25,"AI RESUME INTELLIGENCE  |  STUDENT IMPLEMENTATION GUIDE")
        canvas.drawRightString(w-42,25,f"{doc.page}")
    doc.build(blocks,onFirstPage=page,onLaterPages=page)

if __name__=="__main__":
    render()
