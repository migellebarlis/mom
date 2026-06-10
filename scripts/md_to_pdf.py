import argparse
import re
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    ListFlowable, ListItem, HRFlowable,
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os

_ap = argparse.ArgumentParser(description="Convert a Minutes markdown file to .pdf")
_ap.add_argument("--input", "-i", required=True, help="path to the source minutes .md")
_ap.add_argument("--output", "-o", default=None, help="path to the output .pdf (default: alongside input)")
_args = _ap.parse_args()

SRC = _args.input
OUT = _args.output or (os.path.splitext(SRC)[0] + ".pdf")
DOC_TITLE = os.path.splitext(os.path.basename(SRC))[0]

# Register a TTF font that supports the peso sign (₱). Fall back to Helvetica.
BASE_FONT = "Helvetica"
BOLD_FONT = "Helvetica-Bold"
ITALIC_FONT = "Helvetica-Oblique"
_fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
try:
    pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(_fonts, "arial.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", os.path.join(_fonts, "arialbd.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Italic", os.path.join(_fonts, "ariali.ttf")))
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu-Italic", boldItalic="DejaVu-Bold")
    BASE_FONT, BOLD_FONT, ITALIC_FONT = "DejaVu", "DejaVu-Bold", "DejaVu-Italic"
except Exception as e:
    print("Font fallback (Helvetica):", e)

SECTION_SHADE = {
    "FOR ACTION": colors.HexColor("#BDD7EE"),
    "APPROVED": colors.HexColor("#C6E0B4"),
    "PENDING": colors.HexColor("#FFE699"),
}

styles = getSampleStyleSheet()
styles.add(ParagraphStyle("Title0", parent=styles["Title"], fontName=BOLD_FONT, fontSize=18, spaceAfter=4))
styles.add(ParagraphStyle("Sub0", parent=styles["Heading2"], fontName=BOLD_FONT, fontSize=13, textColor=colors.HexColor("#444444"), spaceAfter=8))
styles.add(ParagraphStyle("H1x", parent=styles["Heading1"], fontName=BOLD_FONT, fontSize=14, spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#1F3864")))
styles.add(ParagraphStyle("H2x", parent=styles["Heading2"], fontName=BOLD_FONT, fontSize=12, spaceBefore=8, spaceAfter=3, textColor=colors.HexColor("#2E5496")))
styles.add(ParagraphStyle("H3x", parent=styles["Heading3"], fontName=BOLD_FONT, fontSize=11, spaceBefore=6, spaceAfter=2, textColor=colors.HexColor("#2E5496")))
styles.add(ParagraphStyle("Body0", parent=styles["BodyText"], fontName=BASE_FONT, fontSize=9.5, leading=13, spaceAfter=3))
styles.add(ParagraphStyle("Note0", parent=styles["BodyText"], fontName=ITALIC_FONT, fontSize=8.5, leading=11, textColor=colors.HexColor("#666666")))
styles.add(ParagraphStyle("Cell", parent=styles["BodyText"], fontName=BASE_FONT, fontSize=8.5, leading=11))
styles.add(ParagraphStyle("CellH", parent=styles["BodyText"], fontName=BOLD_FONT, fontSize=9, leading=11))
styles.add(ParagraphStyle("Bullet0", parent=styles["BodyText"], fontName=BASE_FONT, fontSize=9.5, leading=13))

EMOJI_RE = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


def md_inline(text):
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", text)
    return text


def strip_emoji(text):
    return EMOJI_RE.sub("", text).strip()


with open(SRC, encoding="utf-8") as f:
    lines = f.read().split("\n")

flow = []
i = 0
n = len(lines)
current_shade = None
title_done = False

while i < n:
    raw = lines[i]
    line = raw.rstrip()
    stripped = line.strip()

    if stripped.startswith(">"):
        flow.append(Paragraph("<i>" + md_inline(stripped.lstrip("> ").strip()) + "</i>", styles["Note0"]))
        flow.append(Spacer(1, 4))
        i += 1
        continue

    if stripped == "---":
        flow.append(Spacer(1, 4))
        flow.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#999999")))
        flow.append(Spacer(1, 4))
        i += 1
        continue

    m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
    if m:
        level = len(m.group(1))
        text = m.group(2).strip()
        up = text.upper()
        if "FOR ACTION" in up:
            current_shade = SECTION_SHADE["FOR ACTION"]
        elif "APPROVED" in up or "NAAPRUBAHAN" in up:
            current_shade = SECTION_SHADE["APPROVED"]
        elif "PENDING" in up or "NAKABINBING" in up:
            current_shade = SECTION_SHADE["PENDING"]
        text = strip_emoji(text)
        text = md_inline(text)
        if level == 1 and not title_done:
            flow.append(Paragraph(text, styles["Title0"]))
            title_done = True
        elif level == 2 and "##" :
            flow.append(Paragraph(text, styles["H1x"]))
        elif level == 3:
            flow.append(Paragraph(text, styles["H2x"]))
        else:
            flow.append(Paragraph(text, styles["H3x"]))
        i += 1
        continue

    # Table
    if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
        table_lines = []
        while i < n and lines[i].strip().startswith("|"):
            table_lines.append(lines[i].strip())
            i += 1

        def parse_row(r):
            return [c.strip() for c in r.strip().strip("|").split("|")]

        header = parse_row(table_lines[0])
        body = [parse_row(r) for r in table_lines[2:]]
        ncol = len(header)

        data = []
        data.append([Paragraph(md_inline(strip_emoji(h)), styles["CellH"]) for h in header])
        for row in body:
            cells = []
            for j in range(ncol):
                val = row[j] if j < len(row) else ""
                cells.append(Paragraph(md_inline(val), styles["Cell"]))
            data.append(cells)

        # column widths: heuristic — narrow first col if it's a number col
        avail = 17.0 * cm
        if header[0] in ("#",):
            widths = [0.9 * cm]
            rest = avail - 0.9 * cm
            others = ncol - 1
            # distribute: make last/detail columns wider
            base = rest / others
            widths += [base] * others
        else:
            widths = [avail / ncol] * ncol

        t = Table(data, colWidths=widths, repeatRows=1)
        shade = current_shade or colors.HexColor("#D9D9D9")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), shade),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#AAAAAA")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
        ]))
        flow.append(t)
        flow.append(Spacer(1, 6))
        continue

    # Bullet list (collect consecutive)
    if re.match(r"^\s*-\s+", line):
        items = []
        while i < n and re.match(r"^\s*-\s+", lines[i]):
            btext = re.sub(r"^\s*-\s+", "", lines[i].rstrip())
            items.append(ListItem(Paragraph(md_inline(btext), styles["Bullet0"]), leftIndent=12))
            i += 1
        flow.append(ListFlowable(items, bulletType="bullet", start="•", leftIndent=10))
        flow.append(Spacer(1, 4))
        continue

    if stripped == "":
        i += 1
        continue

    flow.append(Paragraph(md_inline(stripped), styles["Body0"]))
    i += 1

doc = SimpleDocTemplate(
    OUT, pagesize=A4,
    leftMargin=1.8 * cm, rightMargin=1.8 * cm,
    topMargin=1.6 * cm, bottomMargin=1.6 * cm,
    title=DOC_TITLE,
)
doc.build(flow)
print("Saved:", OUT)
