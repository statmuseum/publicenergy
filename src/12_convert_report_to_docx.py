from pathlib import Path
import shutil
import subprocess
import sys

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT_DIR / "outputs" / "reports"
MD_NAME = "statistical_analysis_report_official.md"
DOCX_NAME = "statistical_analysis_report_official.docx"


def require_pandoc() -> str:
    pandoc = shutil.which("pandoc")
    if not pandoc:
        raise RuntimeError("pandoc executable was not found in PATH.")
    return pandoc


def run_pandoc(pandoc: str, md_path: Path, docx_path: Path) -> None:
    command = [
        pandoc,
        md_path.name,
        "--from",
        "markdown+pipe_tables+raw_html",
        "--resource-path=.:../figures",
        "--output",
        docx_path.name,
    ]
    subprocess.run(command, cwd=md_path.parent, check=True)


def set_east_asia_font(run, font_name: str) -> None:
    run.font.name = font_name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), font_name)
    rfonts.set(qn("w:ascii"), font_name)
    rfonts.set(qn("w:hAnsi"), font_name)


def style_paragraph_runs(paragraph, font_name: str) -> None:
    for run in paragraph.runs:
        set_east_asia_font(run, font_name)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin_name, value in {
        "top": top,
        "start": start,
        "bottom": bottom,
        "end": end,
    }.items():
        node = tc_mar.find(qn(f"w:{margin_name}"))
        if node is None:
            node = OxmlElement(f"w:{margin_name}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def shade_cell(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def is_policy_priority_table(table) -> bool:
    if not table.rows:
        return False
    header_text = " ".join(cell.text.strip() for cell in table.rows[0].cells)
    return "개선순위" in header_text and "저효율" in header_text and "예상" in header_text


def apply_column_widths(table, widths) -> None:
    for row in table.rows:
        for index, width in enumerate(widths):
            if index < len(row.cells):
                row.cells[index].width = Inches(width)
                tc_pr = row.cells[index]._tc.get_or_add_tcPr()
                tc_w = tc_pr.find(qn("w:tcW"))
                if tc_w is None:
                    tc_w = OxmlElement("w:tcW")
                    tc_pr.append(tc_w)
                tc_w.set(qn("w:w"), str(int(width * 1440)))
                tc_w.set(qn("w:type"), "dxa")


def polish_docx(docx_path: Path) -> None:
    document = Document(docx_path)
    font_name = "Malgun Gothic"

    for section in document.sections:
        section.start_type = WD_SECTION.NEW_PAGE
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.header_distance = Inches(0.49)
        section.footer_distance = Inches(0.49)
        footer_para = section.footer.paragraphs[0]
        footer_para.text = "서울시 공공건축물 에너지 효율 통계분석 보고서"
        footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in footer_para.runs:
            set_east_asia_font(run, font_name)
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(89, 89, 89)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = font_name
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.10

    for style_name, size, color, before, after in [
        ("Title", 18, "0B2545", 0, 10),
        ("Heading 1", 16, "2E74B5", 16, 8),
        ("Heading 2", 13, "2E74B5", 12, 6),
        ("Heading 3", 12, "1F4D78", 8, 4),
    ]:
        if style_name in styles:
            style = styles[style_name]
            style.font.name = font_name
            style.font.size = Pt(size)
            style.font.bold = True
            style.font.color.rgb = RGBColor.from_string(color)
            style.paragraph_format.space_before = Pt(before)
            style.paragraph_format.space_after = Pt(after)
            style.paragraph_format.keep_with_next = True

    for paragraph in document.paragraphs:
        style_paragraph_runs(paragraph, font_name)
        if paragraph.text.startswith("그림 ") or paragraph.text.startswith("표 "):
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in paragraph.runs:
                run.font.size = Pt(9)
                run.font.bold = True
                run.font.color.rgb = RGBColor(54, 54, 54)
        if paragraph.text.startswith("※"):
            for run in paragraph.runs:
                run.font.size = Pt(9)
                run.font.color.rgb = RGBColor(89, 89, 89)

    max_width = Inches(6.3)
    for shape in document.inline_shapes:
        if shape.width and shape.width > max_width:
            ratio = max_width / shape.width
            shape.width = max_width
            shape.height = int(shape.height * ratio)

    available_table_styles = {
        style.name for style in styles if getattr(style, "type", None) == 3
    }
    preferred_table_style = None
    for candidate in ("Table Grid", "TableGrid", "Grid Table 1 Light"):
        if candidate in available_table_styles:
            preferred_table_style = candidate
            break

    for table in document.tables:
        if preferred_table_style:
            table.style = preferred_table_style
        table.autofit = False
        policy_table = is_policy_priority_table(table)
        if policy_table:
            apply_column_widths(table, [0.55, 1.25, 0.75, 0.4, 1.05, 0.75, 1.0, 0.75])
        for row_index, row in enumerate(table.rows):
            for cell_index, cell in enumerate(row.cells):
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                if policy_table and row_index > 0 and cell_index == len(row.cells) - 1:
                    cell.text = "정밀진단 등 우선 검토"
                set_cell_margins(cell)
                for paragraph in cell.paragraphs:
                    style_paragraph_runs(paragraph, font_name)
                    paragraph.paragraph_format.space_after = Pt(3)
                    if policy_table and cell_index in (0, 3, 5, 6):
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in paragraph.runs:
                        run.font.size = Pt(8 if policy_table else 9)
                if row_index == 0:
                    shade_cell(cell, "F2F4F7")
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            run.font.bold = True

    document.core_properties.title = "서울시 공공건축물 에너지 효율 통계분석 보고서"
    document.core_properties.subject = "2025년 전기·가스 실측 기반 공공건축물 에너지 효율 통계분석"
    document.core_properties.author = "seoul_public_energy_project"
    document.save(docx_path)


def main() -> int:
    md_path = REPORT_DIR / MD_NAME
    docx_path = REPORT_DIR / DOCX_NAME
    if not md_path.exists():
        raise FileNotFoundError(md_path)

    pandoc = require_pandoc()
    run_pandoc(pandoc, md_path, docx_path)
    polish_docx(docx_path)
    print(docx_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
