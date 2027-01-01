# -*- coding: utf-8 -*-
"""把 issue.json 排成真正可编辑的 Word（.docx）——不依赖 Typst 或随包字体。

用法：python build_docx.py issue-YYYY-NN.json 求是YYYY年第N期-可编辑版.docx

设计要点：
* A4，封面 / 目录 / 正文三节；正文独立分页并从 1 起编页码，目录用小写罗马数字。
* 标题使用内置 Heading 1 / Heading 2（Word 导航窗格可跳转）；目录是内部超链接。
* 正文宋体小四、首行缩进 2 字符、1.5 倍行距；图注 Caption 样式并紧跟图片不分页。
* 图片真实嵌入文档并按比例限宽高；表格为真正的 Word 表格，表头跨页重复。
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor
from PIL import Image

from imagekit import validate_issue_images

ROOT = Path(__file__).resolve().parent
ACCENT = RGBColor(0xA8, 0x19, 0x1C)
INK = RGBColor(0x14, 0x14, 0x14)
GREY = RGBColor(0x60, 0x60, 0x60)
LIGHT_GREY = RGBColor(0x80, 0x80, 0x80)
ACCENT_HEX = "A8191C"

BODY_FONT, HEAD_FONT, KAI_FONT = "宋体", "黑体", "楷体"
BODY_PT = 12
PAGE_W, PAGE_H = Cm(21.0), Cm(29.7)
BODY_MAX_W, BODY_MAX_H = Cm(15.6), Cm(17.2)


# --------------------------------------------------------------------------
# 低层 XML 辅助
# --------------------------------------------------------------------------
def _set_fonts(rpr_owner, name: str) -> None:
    """同时设置西文、东亚等字体，并去掉主题字体引用，避免 Word 换回等线。"""
    rpr = rpr_owner.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        rfonts.set(qn("w:" + attr), name)
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        rfonts.attrib.pop(qn("w:" + attr), None)


def _style_font(style, name: str, size: float, *, bold: bool = False,
                color: RGBColor | None = None) -> None:
    style.font.name = name
    _set_fonts(style.element, name)
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color
        # 去掉内置标题样式自带的主题色。
        rpr = style.element.get_or_add_rPr()
        for node in rpr.findall(qn("w:color")):
            for attr in ("themeColor", "themeShade", "themeTint"):
                node.attrib.pop(qn("w:" + attr), None)


def _run_font(run, name: str | None = None, size: float | None = None, *,
              bold: bool | None = None, italic: bool | None = None,
              color: RGBColor | None = None) -> None:
    if name:
        run.font.name = name
        _set_fonts(run._r, name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _set_first_line_chars(style_or_par, chars: int | None) -> None:
    """w:firstLineChars 是 Word 的中文“按字符缩进”属性；0 表示取消。"""
    # 样式对象与段落对象的 XML 入口不同：样式是 .element，段落是 ._p。
    owner = style_or_par.element if hasattr(style_or_par, "element") else style_or_par._p
    ppr = owner.get_or_add_pPr()
    ind = ppr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        ppr.append(ind)
    ind.set(qn("w:firstLineChars"), str(chars or 0))


def _paragraph_border(paragraph, side: str, color: str, sz: int = 8, space: int = 1) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = ppr.find(qn("w:pBdr"))
    if pbdr is None:
        pbdr = OxmlElement("w:pBdr")
        # 遵循 CT_PPr 的元素顺序：pBdr 在 spacing / ind / jc 之前、shd 之前。
        ppr.insert_element_before(
            pbdr, "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
            "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi",
            "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing",
            "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
            "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr",
            "w:pPrChange")
    edge = OxmlElement("w:" + side)
    edge.set(qn("w:val"), "single")
    edge.set(qn("w:sz"), str(sz))
    edge.set(qn("w:space"), str(space))
    edge.set(qn("w:color"), color)
    pbdr.append(edge)


def _add_style(doc, name: str, *, base: str = "Normal"):
    from docx.enum.style import WD_STYLE_TYPE
    styles = doc.styles
    try:
        return styles[name]
    except KeyError:
        style = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = styles[base]
        style.quick_style = True
        return style


def _reset_para(style, *, align, line: float | None = None, before: float = 0,
                after: float = 0, keep_next: bool = False) -> None:
    pf = style.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Pt(0)
    # 自定义样式继承 Normal 的“首行缩进 2 字符”；只写 firstLine=0 不够，
    # Word/WPS 仍会按继承的 firstLineChars=200 把居中标题、图片和署名右移。
    _set_first_line_chars(style, 0)
    pf.left_indent = Pt(0)
    pf.right_indent = Pt(0)
    if line is not None:
        pf.line_spacing = line
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.keep_with_next = keep_next
    pf.keep_together = True
    pf.widow_control = True


def _configure_styles(doc) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    _style_font(normal, BODY_FONT, BODY_PT, color=INK)
    pf = normal.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.first_line_indent = Pt(BODY_PT * 2)
    _set_first_line_chars(normal, 200)
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.widow_control = True

    h1 = styles["Heading 1"]
    _style_font(h1, HEAD_FONT, 21, bold=True, color=INK)
    _reset_para(h1, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.32, before=2, after=8, keep_next=True)

    h2 = styles["Heading 2"]
    _style_font(h2, HEAD_FONT, 14, bold=True, color=ACCENT)
    _reset_para(h2, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.35, before=14, after=7, keep_next=True)

    caption = styles["Caption"]
    _style_font(caption, KAI_FONT, 10, bold=False, color=GREY)
    caption.font.italic = False
    _reset_para(caption, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.2, before=2, after=10)

    col = _add_style(doc, "求是·栏目")
    _style_font(col, HEAD_FONT, 11, bold=True, color=ACCENT)
    _reset_para(col, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.2, before=0, after=7, keep_next=True)

    author = _add_style(doc, "求是·作者")
    _style_font(author, KAI_FONT, 11, color=GREY)
    _reset_para(author, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.25, before=0, after=6, keep_next=True)

    subtitle = _add_style(doc, "求是·副题")
    _style_font(subtitle, KAI_FONT, 13, bold=False, color=RGBColor(0x33, 0x33, 0x33))
    _reset_para(subtitle, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.4, before=0, after=12, keep_next=True)

    address = _add_style(doc, "求是·称呼")
    _style_font(address, BODY_FONT, BODY_PT, bold=True, color=INK)
    _reset_para(address, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.5, before=5, after=0, keep_next=True)

    quote = _add_style(doc, "求是·引文")
    _style_font(quote, KAI_FONT, 11.5, color=RGBColor(0x3A, 0x3A, 0x3A))
    _reset_para(quote, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line=1.4, before=6, after=6)
    quote.paragraph_format.left_indent = Cm(0.75)
    quote.paragraph_format.right_indent = Cm(0.4)
    ppr = quote.element.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "18")
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), ACCENT_HEX)
    pbdr.append(left)
    ppr.insert_element_before(
        pbdr, "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
        "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi",
        "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing",
        "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
        "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr",
        "w:pPrChange")

    pic = _add_style(doc, "求是·图片")
    _reset_para(pic, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.0, before=8, after=2, keep_next=True)

    toc = _add_style(doc, "求是·目录条目")
    _style_font(toc, BODY_FONT, 12, color=INK)
    _reset_para(toc, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.25, before=3, after=3)

    table_text = _add_style(doc, "求是·表格文字")
    _style_font(table_text, BODY_FONT, 10.5, color=INK)
    _reset_para(table_text, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.2, before=1, after=1)


# --------------------------------------------------------------------------
# 文档结构辅助
# --------------------------------------------------------------------------
def _setup_section(section, *, top: float = 2.54, bottom: float = 2.54,
                   left: float = 2.6, right: float = 2.6,
                   header: float = 1.5, footer: float = 1.5) -> None:
    section.page_width, section.page_height = PAGE_W, PAGE_H
    section.top_margin, section.bottom_margin = Cm(top), Cm(bottom)
    section.left_margin, section.right_margin = Cm(left), Cm(right)
    section.header_distance, section.footer_distance = Cm(header), Cm(footer)


def _plain(paragraph, *, align=WD_ALIGN_PARAGRAPH.LEFT, before: float = 0, after: float = 0,
           line: float | None = None, keep_next: bool = False, page_break: bool = False):
    pf = paragraph.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Pt(0)
    _set_first_line_chars(paragraph, 0)
    pf.left_indent = Pt(0)
    pf.right_indent = Pt(0)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line is not None:
        pf.line_spacing = line
    pf.keep_with_next = keep_next
    pf.page_break_before = page_break
    return paragraph


def _add_runs(paragraph, runs: list[dict], *, force_bold: bool | None = None) -> None:
    for item in runs:
        text = item.get("x", "")
        if not text:
            continue
        lines = text.split("\n")
        run = paragraph.add_run(lines[0])
        for more in lines[1:]:
            run.add_break()
            run.add_text(more)
        if item.get("b"):
            run.bold = True
        if force_bold is True:
            run.bold = True
        if item.get("i"):
            run.italic = True
        if item.get("k"):
            run.font.superscript = True


def _set_page_numbering(section, fmt: str, start: int = 1) -> None:
    sect_pr = section._sectPr
    for old in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(old)
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), fmt)
    pg.set(qn("w:start"), str(start))
    sect_pr.insert_element_before(
        pg, "w:cols", "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg",
        "w:textDirection", "w:bidi", "w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange")


def _add_page_field(paragraph, placeholder: str = "1") -> None:
    run = paragraph.add_run()
    _run_font(run, BODY_FONT, 9, color=GREY)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    run._r.append(begin)
    instr_run = paragraph.add_run()
    _run_font(instr_run, BODY_FONT, 9, color=GREY)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    instr_run._r.append(instr)
    sep_run = paragraph.add_run()
    _run_font(sep_run, BODY_FONT, 9, color=GREY)
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    sep_run._r.append(sep)
    text_run = paragraph.add_run(placeholder)
    _run_font(text_run, BODY_FONT, 9, color=GREY)
    end_run = paragraph.add_run()
    _run_font(end_run, BODY_FONT, 9, color=GREY)
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)


def _enable_update_fields(doc) -> None:
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        node = OxmlElement("w:updateFields")
        node.set(qn("w:val"), "true")
        settings.append(node)


def _bookmark(paragraph, name: str, bookmark_id: int) -> None:
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bookmark_id))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bookmark_id))
    ppr = paragraph._p.find(qn("w:pPr"))
    insert_at = 1 if ppr is not None else 0
    paragraph._p.insert(insert_at, start)
    paragraph._p.append(end)


def _add_internal_link(paragraph, anchor: str, parts: list[tuple[str, dict]]) -> None:
    """在同一段内加入指向书签的 w:hyperlink；parts=(文字, run 字体参数)。"""
    link = OxmlElement("w:hyperlink")
    link.set(qn("w:anchor"), anchor)
    link.set(qn("w:history"), "1")
    for text, opts in parts:
        run = paragraph.add_run(text)
        _run_font(run, **opts)
        paragraph._p.remove(run._r)
        link.append(run._r)
    paragraph._p.append(link)


def _shade_cell(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def _row_flag(row, tag: str) -> None:
    trpr = row._tr.get_or_add_trPr()
    node = OxmlElement("w:" + tag)
    trpr.append(node)


# --------------------------------------------------------------------------
# 封面 / 目录 / 正文
# --------------------------------------------------------------------------
def _title_parts(title: str) -> tuple[str, str]:
    """《求是》社论：xxx → 栏目名, 主题；用于显示主标题时保留完整的正式题名。"""
    m = re.match(r"^(《求是》[^：:]{1,8})[：:](.+)$", title)
    if m:
        return m.group(1), m.group(2)
    return "", title


def _add_cover(doc, meta: dict, base: Path) -> None:
    issue_cn = "%d 年　第 %d 期" % (int(meta["year"]), int(meta["no"]))
    try:
        _pub = datetime.strptime(meta["publish"], "%Y-%m-%d %H:%M:%S")
        day_cn = "%d 年 %d 月 %d 日" % (_pub.year, _pub.month, _pub.day)
    except (KeyError, TypeError, ValueError):
        day_cn = str(meta.get("publish_day") or "")

    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=34, after=15, line=1.15)
    _run_font(p.add_run("中国共产党中央委员会主办"), BODY_FONT, 11, color=GREY)

    cover_rel = meta.get("cover") or "img/cover.jpg"
    with Image.open(base / cover_rel) as im:
        iw, ih = im.size
    width_emu = int(Cm(11.2))
    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=10, line=1.0, keep_next=True)
    run = p.add_run()
    run.add_picture(str(base / cover_rel), width=Emu(width_emu), height=Emu(int(width_emu * ih / iw)))

    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=2, after=4, line=1.05, keep_next=True)
    _run_font(p.add_run("《求是》"), BODY_FONT, 27, bold=True, color=INK)

    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=7, line=1.0)
    p.paragraph_format.left_indent, p.paragraph_format.right_indent = Cm(7.4), Cm(7.4)
    _paragraph_border(p, "bottom", ACCENT_HEX, sz=12, space=1)

    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=5, line=1.15)
    _run_font(p.add_run(issue_cn), BODY_FONT, 18, color=INK)

    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=0, line=1.15)
    _run_font(p.add_run(day_cn), BODY_FONT, 11.5, color=GREY)

    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=78, after=0, line=1.15)
    _run_font(p.add_run("求是杂志社　主办"), BODY_FONT, 11, color=GREY)


def _add_toc(doc, arts: list[dict], meta: dict, bookmarks: list[str]) -> None:
    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.LEFT, before=4, after=4, line=1.1, keep_next=True)
    _run_font(p.add_run("目　录"), BODY_FONT, 24, bold=True, color=INK)
    p2 = doc.add_paragraph(style="Normal")
    _plain(p2, align=WD_ALIGN_PARAGRAPH.LEFT, before=0, after=13, line=1.0, keep_next=True)
    _paragraph_border(p2, "bottom", ACCENT_HEX, sz=10, space=1)

    for art, anchor in zip(arts, bookmarks):
        idx = "%02d" % int(art.get("idx", 0))
        title = (art.get("title") or "").strip()
        column = (art.get("column") or "").strip()
        p = doc.add_paragraph(style="求是·目录条目")
        _run_font(p.add_run(idx + "  "), BODY_FONT, 10.5, color=LIGHT_GREY)
        parts: list[tuple[str, dict]] = []
        if column:
            parts.append((column + "　", dict(name=HEAD_FONT, size=10, bold=True, color=ACCENT)))
        parts.append((title, dict(name=BODY_FONT, size=12, bold=False, color=ACCENT)))
        parts.append(("  ›", dict(name=BODY_FONT, size=12, bold=True, color=ACCENT)))
        _add_internal_link(p, anchor, parts)

    p = doc.add_paragraph(style="Normal")
    _plain(p, align=WD_ALIGN_PARAGRAPH.RIGHT, before=15, after=0, line=1.15)
    _run_font(p.add_run("点击篇名可跳转至正文"), KAI_FONT, 9.5, color=LIGHT_GREY)


def _add_image(doc, block: dict, base: Path) -> None:
    src = block["src"]
    with Image.open(base / src) as im:
        px_w, px_h = im.size
    # 以 96 dpi 的自然大小为基础，只缩小不放大。
    native_w, native_h = Emu(px_w * 9525), Emu(px_h * 9525)
    scale = min(1.0, BODY_MAX_W / native_w, BODY_MAX_H / native_h)
    width = Emu(int(native_w * scale))
    p = doc.add_paragraph(style="求是·图片")
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    run = p.add_run()
    run.add_picture(str(base / src), width=width)


def _add_table(doc, rows: list[list[str]]) -> None:
    if not rows:
        return
    cols = max(len(r) for r in rows)
    rows = [r + [""] * (cols - len(r)) for r in rows]
    table = doc.add_table(rows=len(rows), cols=cols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    has_header = len(rows) > 1
    for ri, row in enumerate(rows):
        tr = table.rows[ri]
        _row_flag(tr, "cantSplit")
        if ri == 0 and has_header:
            _row_flag(tr, "tblHeader")
        for ci, text in enumerate(row):
            cell = table.cell(ri, ci)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.style = doc.styles["求是·表格文字"]
            if ri == 0 and has_header:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _shade_cell(cell, "F2EFEA")
            text = (text or "").strip()
            lines = text.split("\n")
            run = p.add_run(lines[0])
            for more in lines[1:]:
                run.add_break()
                run.add_text(more)
            if ri == 0 and has_header:
                run.bold = True
    spacer = doc.add_paragraph(style="Normal")
    _plain(spacer, before=0, after=0, line=Pt(4), keep_next=False)
    spacer.paragraph_format.line_spacing = Pt(4)


def _add_article(doc, art: dict, base: Path, *, first: bool, bookmark: str, bookmark_id: int) -> None:
    title = (art.get("title") or "").strip()
    column = (art.get("column") or "").strip()
    author = (art.get("author") or "").strip()
    subtitle = (art.get("subtitle") or "").strip()
    blocks = art.get("blocks") or []
    new_page = not first

    # 篇名页眉式栏目签（在标题之上时负责分页；标题保持 Heading 1 供导航）。
    if column:
        cp = doc.add_paragraph(style="求是·栏目")
        cp.paragraph_format.page_break_before = new_page
        _run_font(cp.add_run(column), HEAD_FONT, 11, bold=True, color=ACCENT)

    h = doc.add_paragraph(style="Heading 1")
    h.paragraph_format.page_break_before = new_page and not column
    h.paragraph_format.keep_with_next = True
    _run_font(h.add_run(title), HEAD_FONT, 21, bold=True, color=INK)
    _bookmark(h, bookmark, bookmark_id)

    if author:
        ap = doc.add_paragraph(style="求是·作者")
        _run_font(ap.add_run(author), KAI_FONT, 11, color=GREY)

    if subtitle:
        sp = doc.add_paragraph(style="求是·副题")
        _run_font(sp.add_run(subtitle), KAI_FONT, 13, color=RGBColor(0x33, 0x33, 0x33))

    n = len(blocks)
    # “作者单位／执笔”等文末署名不能脱离正文成为孤行。若全文最后一块是署名，
    # 让前一段与它同页且不拆开：必要时整段一起移到末页，而不是只剩一行署名。
    tail_i = n - 1
    while tail_i >= 0 and blocks[tail_i].get("t") in ("img", "cap"):
        tail_i -= 1
    tail_text = "".join(r.get("x", "") for r in (blocks[tail_i].get("runs") or [])).strip() if tail_i >= 0 else ""
    keep_prev_with_tail = bool(
        re.match(r"^(?:作者单位|作者系|执笔|责任编辑|作者)\s*[：:]", tail_text)
        and tail_i > 0 and blocks[tail_i - 1].get("t") in (None, "p")
    )
    i = 0
    while i < n:
        block = blocks[i]
        kind = block.get("t")
        runs = block.get("runs") or []
        plain = "".join(r.get("x", "") for r in runs).strip()

        if kind == "h":
            # 卷首页的引言式图片之后的重复主题、文章副题字段都不再算小标题。
            suffix_title = title
            m = re.match(r"^《求是》[^：:]{0,8}社论[：:](.+)$", title)
            is_duplicate = bool(plain) and (
                plain == title or plain == subtitle or plain == author or plain == column or
                (m and plain == m.group(1).strip()) or title.endswith("：" + plain) or title.endswith(":" + plain)
            )
            if is_duplicate:
                i += 1
                continue
            if re.fullmatch(r".{0,12}同志[们]?[：:]", plain):
                p = doc.add_paragraph(style="求是·称呼")
                _add_runs(p, runs, force_bold=True)
                for r in p.runs:
                    _run_font(r, BODY_FONT, BODY_PT, bold=True, color=INK)
            else:
                p = doc.add_paragraph(style="Heading 2")
                ordinal = bool(re.fullmatch(r"[一二三四五六七八九十百]+", plain) or
                               re.fullmatch(r"[（(][一二三四五六七八九十百]+[）)]", plain))
                if ordinal:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_before = Pt(12)
                    p.paragraph_format.space_after = Pt(6)
                _add_runs(p, runs, force_bold=True)
                for r in p.runs:
                    _run_font(r, HEAD_FONT, 15 if ordinal else 14, bold=True, color=ACCENT)
        elif kind == "img":
            _add_image(doc, block, base)
            # 仅当紧随其后的块确实是图注时才一并消费；不能先无条件推进 i，
            # 否则“图片后面直接接正文”的文章会丢掉紧邻的正文段落。
            if i + 1 < n and blocks[i + 1].get("t") == "cap":
                i += 1
                cap = blocks[i]
                cp = doc.add_paragraph(style="Caption")
                _add_runs(cp, cap.get("runs") or [])
                for r in cp.runs:
                    if not r.font.name:
                        _run_font(r, KAI_FONT)
        elif kind == "cap":
            # 独立图注（源里偶尔单独出现）：仍用 Caption，紧随前一幅图。
            cp = doc.add_paragraph(style="Caption")
            _add_runs(cp, runs)
        elif kind == "table":
            _add_table(doc, block.get("rows") or [])
        elif kind == "quote":
            p = doc.add_paragraph(style="求是·引文")
            _add_runs(p, runs)
        else:
            if runs:
                p = doc.add_paragraph(style="Normal")
                _add_runs(p, runs)
                if keep_prev_with_tail and i == tail_i - 1:
                    p.paragraph_format.keep_together = True
                    p.paragraph_format.keep_with_next = True
        i += 1


def build(issue_path: str | Path, out_path: str | Path) -> Path:
    issue_path, out_path = Path(issue_path), Path(out_path)
    issue = json.loads(issue_path.read_text(encoding="utf-8"))
    base = issue_path.resolve().parent
    problems = validate_issue_images(issue, base)
    if problems:
        raise SystemExit("生成 Word 前图片预检失败：\n  - " + "\n  - ".join(problems) +
                         "\n请运行 python make.py --force 重新抓取，或删除对应缓存后重试。")

    meta = issue["issue"]
    arts = issue.get("articles") or []
    year, no = int(meta["year"]), int(meta["no"])
    doc = Document()
    _enable_update_fields(doc)
    doc.core_properties.title = "求是 %d年第%d期（可编辑版）" % (year, no)
    doc.core_properties.author = "求是杂志社"
    doc.core_properties.subject = "《求是》%d年第%d期数字阅读版" % (year, no)
    doc.core_properties.comments = "文字与图片来自求是网，仅供个人学习阅读。"
    _configure_styles(doc)

    # ---------- 第 1 节：封面（无页眉页码） ----------
    cover = doc.sections[0]
    _setup_section(cover, top=2.0, bottom=2.0, left=2.5, right=2.5)
    cover.header.is_linked_to_previous = False
    cover.footer.is_linked_to_previous = False
    _add_cover(doc, meta, base)

    # ---------- 第 2 节：目录（罗马页码） ----------
    front = doc.add_section(WD_SECTION.NEW_PAGE)
    _setup_section(front, top=2.54, bottom=2.2, left=2.6, right=2.6)
    front.header.is_linked_to_previous = False
    front.footer.is_linked_to_previous = False
    _set_page_numbering(front, "lowerRoman", 1)
    fp = front.footer.paragraphs[0]
    _plain(fp, align=WD_ALIGN_PARAGRAPH.RIGHT, before=0, after=0, line=1.0)
    _add_page_field(fp, "i")
    bookmarks = ["_Toc_Qiushi_%03d" % int(a.get("idx", n + 1)) for n, a in enumerate(arts)]
    _add_toc(doc, arts, meta, bookmarks)

    # ---------- 第 3 节：正文（阿拉伯页码从 1，页眉期名） ----------
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    _setup_section(body, top=2.54, bottom=2.54, left=2.6, right=2.6)
    body.header.is_linked_to_previous = False
    body.footer.is_linked_to_previous = False
    _set_page_numbering(body, "decimal", 1)
    hp = body.header.paragraphs[0]
    _plain(hp, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=3, line=1.0)
    _run_font(hp.add_run("《求是》%d年第%d期" % (year, no)), BODY_FONT, 9, color=GREY)
    _paragraph_border(hp, "bottom", "B8B8B8", sz=4, space=2)
    bp_footer = body.footer.paragraphs[0]
    _plain(bp_footer, align=WD_ALIGN_PARAGRAPH.RIGHT, before=0, after=0, line=1.0)
    _add_page_field(bp_footer, "1")

    for n, art in enumerate(arts):
        _add_article(doc, art, base, first=(n == 0), bookmark=bookmarks[n], bookmark_id=1000 + n)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    n_img = sum(1 for a in arts for b in a.get("blocks", []) if b.get("t") == "img")
    n_tab = sum(1 for a in arts for b in a.get("blocks", []) if b.get("t") == "table")
    print("wrote %s: %d articles, %d images, %d tables" % (out_path.name, len(arts), n_img, n_tab))
    return out_path


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or len(args) > 2 or any(a in ("-h", "--help") for a in args):
        print(__doc__)
        raise SystemExit(0 if args else 2)
    src = Path(args[0])
    out = Path(args[1]) if len(args) > 1 else src.with_name("求是-可编辑版.docx")
    build(src, out)


if __name__ == "__main__":
    main()
