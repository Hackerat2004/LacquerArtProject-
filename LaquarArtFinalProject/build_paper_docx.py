import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


BASE_DIR = Path(__file__).resolve().parent
TXT_PATH = BASE_DIR / "漆画艺术期末论文.txt"
OUTPUT_PATH = BASE_DIR / "漆画艺术期末论文_完成版.docx"


BODY_TITLE = "从《泼水节》到生成式再创作：乔十光漆画语言的艺术赏析与技术转译"


def set_run_font(run, cn_font="宋体", en_font="Times New Roman", size=Pt(12), bold=False):
    run.font.name = en_font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn_font)
    run._element.rPr.rFonts.set(qn("w:ascii"), en_font)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), en_font)
    run.font.size = size
    run.bold = bold


def setup_document():
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.5)
    add_page_number(section)
    return doc


def add_page_number(section):
    footer = section.footer
    paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    set_run_font(run, size=Pt(9))

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


def add_paragraph_with_text(doc, text, *, align=None, first_line_indent=True, size=Pt(12), bold=False):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if first_line_indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold)
    return p


def add_labeled_paragraph(doc, label, content, english=False):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    label_run = p.add_run(label)
    set_run_font(
        label_run,
        cn_font="黑体",
        en_font="Times New Roman",
        size=Pt(16 if label in {"摘要：", "Abstract:"} else 12),
        bold=True,
    )

    body_run = p.add_run(content)
    if english:
        set_run_font(body_run, cn_font="宋体", en_font="Times New Roman", size=Pt(12))
    else:
        set_run_font(body_run, cn_font="宋体", en_font="Times New Roman", size=Pt(12))


def parse_source_lines():
    lines = TXT_PATH.read_text(encoding="utf-8").splitlines()
    body_title_index = next(i for i, line in enumerate(lines) if line.strip() == BODY_TITLE)
    cover_lines = lines[:body_title_index]
    body_lines = lines[body_title_index:]
    return cover_lines, body_lines


def build_cover(doc, cover_lines):
    non_empty = [line.strip() for line in cover_lines if line.strip()]
    course_line = next(line for line in non_empty if "课程论文" in line)
    teacher_index = non_empty.index("教师评语：")
    course_index = non_empty.index(course_line)
    title_lines = non_empty[course_index + 1 : teacher_index]
    field_prefixes = ("学    院：", "专    业：", "作    者：", "学    号：", "指导老师：")
    info_lines = [line for line in non_empty if line.startswith(field_prefixes)]

    add_paragraph_with_text(doc, "成绩：", align=WD_ALIGN_PARAGRAPH.LEFT, first_line_indent=False, size=Pt(12))
    for _ in range(2):
        doc.add_paragraph()

    add_paragraph_with_text(
        doc,
        course_line,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        first_line_indent=False,
        size=Pt(16),
        bold=True,
    )
    for _ in range(4):
        doc.add_paragraph()

    for title in title_lines:
        add_paragraph_with_text(
            doc,
            title,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            first_line_indent=False,
            size=Pt(22),
            bold=True,
        )

    for _ in range(2):
        doc.add_paragraph()

    add_paragraph_with_text(doc, "教师评语：", align=WD_ALIGN_PARAGRAPH.LEFT, first_line_indent=False, size=Pt(12))
    for _ in range(6):
        doc.add_paragraph()

    for line in info_lines:
        add_paragraph_with_text(doc, line, align=WD_ALIGN_PARAGRAPH.LEFT, first_line_indent=False, size=Pt(12))

    doc.add_page_break()


def build_body(doc, body_lines):
    first = True
    in_references = False
    for raw_line in body_lines:
        line = raw_line.strip()
        if not line:
            continue

        if first:
            add_paragraph_with_text(
                doc,
                line,
                align=WD_ALIGN_PARAGRAPH.CENTER,
                first_line_indent=False,
                size=Pt(22),
                bold=True,
            )
            first = False
            continue

        if line.startswith("摘要："):
            add_labeled_paragraph(doc, "摘要：", line[len("摘要：") :])
            continue

        if line.startswith("关键词："):
            add_labeled_paragraph(doc, "关键词：", line[len("关键词：") :])
            continue

        if line.startswith("Abstract:"):
            add_labeled_paragraph(doc, "Abstract:", line[len("Abstract:") :], english=True)
            continue

        if line.startswith("Key words:"):
            add_labeled_paragraph(doc, "Key words:", line[len("Key words:") :], english=True)
            continue

        if re.match(r"^[一二三四五六七八九十]+、", line) or line == "参考文献":
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            run = p.add_run(line)
            set_run_font(run, cn_font="黑体", size=Pt(18), bold=True)
            in_references = line == "参考文献"
            continue

        if re.match(r"^（[一二三四五六七八九十]+）", line):
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            run = p.add_run(line)
            set_run_font(run, cn_font="黑体", size=Pt(15), bold=True)
            continue

        if in_references and re.match(r"^\[\d+\]", line):
            add_paragraph_with_text(
                doc,
                line,
                align=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_indent=False,
                size=Pt(12),
            )
            continue

        add_paragraph_with_text(doc, line, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line_indent=True, size=Pt(12))


def main():
    cover_lines, body_lines = parse_source_lines()
    doc = setup_document()
    build_cover(doc, cover_lines)
    build_body(doc, body_lines)
    doc.save(OUTPUT_PATH)
    print(f"Generated: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
