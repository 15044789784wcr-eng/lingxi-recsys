# -*- coding: utf-8 -*-
"""把 项目报告.md 转成排版良好的 Word (.docx)."""
import re, os
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "项目报告.md")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "项目报告.docx")

INK = RGBColor(0x23, 0x23, 0x23)
MINT = RGBColor(0x1E, 0x7A, 0x4B)   # 深一点的薄荷绿, 保证打印可读
GREY = RGBColor(0x68, 0x68, 0x68)

doc = Document()
# 中文字体
style = doc.styles["Normal"]
style.font.name = "Microsoft YaHei"
style.font.size = Pt(11)
style.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
for sec in doc.sections:
    sec.top_margin = sec.bottom_margin = Inches(0.9)
    sec.left_margin = sec.right_margin = Inches(1.0)

def set_font(run, name="微软雅黑"):
    run.font.name = "Microsoft YaHei"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)

def add_bold_runs(par, text):
    # 处理 **加粗** 与 `代码`
    parts = re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text)
    for p in parts:
        if not p: continue
        if p.startswith("**") and p.endswith("**"):
            r = par.add_run(p[2:-2]); r.bold = True; set_font(r)
        elif p.startswith("`") and p.endswith("`"):
            r = par.add_run(p[1:-1]); r.font.name = "Consolas"; r.font.color.rgb = MINT
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        else:
            r = par.add_run(p); set_font(r)

def add_heading(text, level):
    h = doc.add_heading("", level=level)
    h.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = h.add_run(text); set_font(r); r.bold = True
    r.font.color.rgb = INK
    r.font.size = Pt({1: 20, 2: 15, 3: 13, 4: 12}.get(level, 12))
    return h

def _fresh_num_id():
    """为每个编号列表新建一个从 1 开始的编号定义, 避免 Word 跨列表续号(如 8-14)."""
    numbering = doc.part.numbering_part.element
    # 取「List Number」样式实际引用的 abstractNumId (decimal 编号)
    abs_id = "0"
    try:
        style_el = doc.styles["List Number"]._element
        numId_el = style_el.find(qn("w:pPr")).find(qn("w:numPr")).find(qn("w:numId"))
        base_num_id = numId_el.get(qn("w:val"))
        for n in numbering.findall(qn("w:num")):
            if n.get(qn("w:numId")) == base_num_id:
                a = n.find(qn("w:abstractNumId"))
                if a is not None:
                    abs_id = a.get(qn("w:val"))
                break
    except Exception:
        pass
    nums = numbering.findall(qn("w:num"))
    max_id = max((int(n.get(qn("w:numId"))) for n in nums), default=0)
    new_id = max_id + 1
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), str(new_id))
    abs_el = OxmlElement("w:abstractNumId"); abs_el.set(qn("w:val"), abs_id)
    num.append(abs_el)
    lvl = OxmlElement("w:lvlOverride"); lvl.set(qn("w:ilvl"), "0")
    start = OxmlElement("w:startOverride"); start.set(qn("w:val"), "1")
    lvl.append(start); num.append(lvl)
    numbering.append(num)
    return new_id

def _set_num_id(paragraph, num_id):
    pPr = paragraph._p.get_or_add_pPr()
    for el in pPr.findall(qn("w:numPr")):
        pPr.remove(el)
    numPr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl"); ilvl.set(qn("w:val"), "0")
    numId = OxmlElement("w:numId"); numId.set(qn("w:val"), str(num_id))
    numPr.append(ilvl); numPr.append(numId)
    pPr.append(numPr)

lines = open(SRC, encoding="utf-8").read().split("\n")
i = 0
while i < len(lines):
    ln = lines[i].rstrip()
    if not ln.strip():
        i += 1; continue
    # 表格
    if ln.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i+1]):
        header_cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        i += 2
        rows = []
        while i < len(lines) and lines[i].strip().startswith("|"):
            rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
            i += 1
        t = doc.add_table(rows=1 + len(rows), cols=len(header_cells))
        t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for c, htxt in enumerate(header_cells):
            cell = t.cell(0, c); cell.text = ""
            p = cell.paragraphs[0]; r = p.add_run(htxt); r.bold = True; set_font(r); r.font.size = Pt(10)
        for ri, row in enumerate(rows):
            for c, val in enumerate(row):
                if c >= len(header_cells): break
                cell = t.cell(ri + 1, c); cell.text = ""
                p = cell.paragraphs[0]; add_bold_runs(p, val)
                for r in p.runs: r.font.size = Pt(10)
        doc.add_paragraph()
        continue
    # 代码块
    if ln.strip().startswith("```"):
        i += 1; code = []
        while i < len(lines) and not lines[i].strip().startswith("```"):
            code.append(lines[i]); i += 1
        i += 1
        p = doc.add_paragraph()
        r = p.add_run("\n".join(code)); r.font.name = "Consolas"; r.font.size = Pt(9.5)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        p.paragraph_format.left_indent = Inches(0.25)
        continue
    # 标题
    m = re.match(r"^(#{1,4})\s+(.*)$", ln)
    if m:
        add_heading(m.group(2), len(m.group(1))); i += 1; continue
    # 列表
    m = re.match(r"^[-*]\s+(.*)$", ln)
    if m:
        p = doc.add_paragraph(style="List Bullet")
        add_bold_runs(p, m.group(1)); i += 1; continue
    m = re.match(r"^\d+\.\s+(.*)$", ln)
    if m:
        if i == 0 or not re.match(r"^\d+\.\s+", lines[i-1]):
            _num_id = _fresh_num_id()
        p = doc.add_paragraph(style="List Number")
        _set_num_id(p, _num_id)
        add_bold_runs(p, m.group(1)); i += 1; continue
    # 引用
    if ln.strip().startswith(">"):
        p = doc.add_paragraph(); add_bold_runs(p, ln.strip().lstrip("> ").strip())
        for r in p.runs: r.italic = True; r.font.color.rgb = GREY
        p.paragraph_format.left_indent = Inches(0.25)
        i += 1; continue
    # 普通段落
    p = doc.add_paragraph(); add_bold_runs(p, ln.strip())
    p.paragraph_format.space_after = Pt(6)
    i += 1

doc.save(OUT)
print("saved", OUT)
