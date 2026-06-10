import argparse
import os
import re
import sys
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

_ap = argparse.ArgumentParser(description="Convert a Minutes markdown file to .docx")
_ap.add_argument("--input", "-i", required=True, help="path to the source minutes .md")
_ap.add_argument("--output", "-o", default=None, help="path to the output .docx (default: alongside input)")
_args = _ap.parse_args()

SRC = _args.input
OUT = _args.output or (os.path.splitext(SRC)[0] + ".docx")

# Emoji -> header shading color (hex) for the summary tables
SECTION_SHADE = {
    "FOR ACTION": "BDD7EE",      # blue
    "APPROVED": "C6E0B4",        # green
    "PENDING": "FFE699",         # yellow
}

doc = Document()

# Base style
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(11)


def set_cell_background(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def add_runs_with_bold(paragraph, text):
    # Handle **bold** segments
    parts = re.split(r"(\*\*.+?\*\*)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(part)


def clean(text):
    return text.strip()


with open(SRC, encoding="utf-8") as f:
    lines = f.read().split("\n")

i = 0
current_shade = None
n = len(lines)

while i < n:
    line = lines[i].rstrip("\n")
    stripped = line.strip()

    # Skip blockquote note -> render as italic paragraph
    if stripped.startswith(">"):
        p = doc.add_paragraph()
        run = p.add_run(stripped.lstrip("> ").strip())
        run.italic = True
        run.font.size = Pt(9)
        i += 1
        continue

    # Horizontal rule
    if stripped == "---":
        i += 1
        continue

    # Headings
    m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
    if m:
        level = len(m.group(1))
        text = m.group(2).strip()
        # Detect summary section color from emoji
        if "FOR ACTION" in text.upper():
            current_shade = SECTION_SHADE["FOR ACTION"]
        elif "APPROVED" in text.upper() or "NAAPRUBAHAN" in text.upper():
            current_shade = SECTION_SHADE["APPROVED"]
        elif "PENDING" in text.upper() or "NAKABINBING" in text.upper():
            current_shade = SECTION_SHADE["PENDING"]
        # Remove emoji characters
        text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]", "", text).strip()
        if level == 1:
            h = doc.add_heading(text, level=0)
        else:
            h = doc.add_heading(text, level=min(level - 1, 4) if level > 1 else 1)
        i += 1
        continue

    # Table block
    if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
        # collect table rows
        table_lines = []
        while i < n and lines[i].strip().startswith("|"):
            table_lines.append(lines[i].strip())
            i += 1
        # parse
        def parse_row(r):
            cells = [c.strip() for c in r.strip().strip("|").split("|")]
            return cells
        header = parse_row(table_lines[0])
        body = [parse_row(r) for r in table_lines[2:]]
        ncol = len(header)
        table = doc.add_table(rows=1, cols=ncol)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        hdr_cells = table.rows[0].cells
        for j, htext in enumerate(header):
            hdr_cells[j].text = ""
            para = hdr_cells[j].paragraphs[0]
            add_runs_with_bold(para, htext)
            for run in para.runs:
                run.bold = True
            if current_shade:
                set_cell_background(hdr_cells[j], current_shade)
        for row in body:
            cells = table.add_row().cells
            for j in range(ncol):
                val = row[j] if j < len(row) else ""
                cells[j].text = ""
                para = cells[j].paragraphs[0]
                add_runs_with_bold(para, val)
        doc.add_paragraph()
        continue

    # Bullet list
    bm = re.match(r"^(\s*)-\s+(.*)$", line)
    if bm:
        indent = len(bm.group(1))
        text = bm.group(2)
        style_name = "List Bullet" if indent < 2 else "List Bullet 2"
        try:
            p = doc.add_paragraph(style=style_name)
        except KeyError:
            p = doc.add_paragraph(style="List Bullet")
        add_runs_with_bold(p, text)
        i += 1
        continue

    # Blank line
    if stripped == "":
        i += 1
        continue

    # Normal paragraph
    p = doc.add_paragraph()
    add_runs_with_bold(p, stripped)
    i += 1

doc.save(OUT)
print("Saved:", OUT)
