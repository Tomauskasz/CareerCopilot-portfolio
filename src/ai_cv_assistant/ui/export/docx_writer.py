"""DOCX writer for normalized export documents."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from ai_cv_assistant.ui.export.models import ExportDocument

_TITLE_COLOR = RGBColor(0x1F, 0x29, 0x37)
_SUBTLE_COLOR = RGBColor(0x5B, 0x65, 0x73)
_WARNING_TEXT_COLOR = RGBColor(0x7C, 0x2D, 0x12)
_WARNING_FILL = "FEF3C7"


def _get_or_create_style(document: Any, name: str):
    styles = document.styles
    try:
        return styles[name]
    except KeyError:
        return styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)


def _configure_styles(document: Any) -> None:
    normal_style = document.styles["Normal"]
    normal_style.font.name = "Aptos"
    normal_style.font.size = Pt(10.5)

    title_style = _get_or_create_style(document, "ExportTitle")
    title_style.base_style = normal_style
    title_style.font.name = "Aptos Display"
    title_style.font.bold = True
    title_style.font.size = Pt(22)
    title_style.font.color.rgb = _TITLE_COLOR
    title_style.paragraph_format.space_after = Pt(4)

    subtitle_style = _get_or_create_style(document, "ExportSubtitle")
    subtitle_style.base_style = normal_style
    subtitle_style.font.size = Pt(11)
    subtitle_style.font.italic = True
    subtitle_style.font.color.rgb = _SUBTLE_COLOR
    subtitle_style.paragraph_format.space_after = Pt(4)

    metadata_style = _get_or_create_style(document, "ExportMetadata")
    metadata_style.base_style = normal_style
    metadata_style.font.size = Pt(9)
    metadata_style.font.color.rgb = _SUBTLE_COLOR
    metadata_style.paragraph_format.space_after = Pt(2)

    section_style = _get_or_create_style(document, "ExportSectionHeading")
    section_style.base_style = normal_style
    section_style.font.name = "Aptos Display"
    section_style.font.bold = True
    section_style.font.size = Pt(15)
    section_style.font.color.rgb = _TITLE_COLOR
    section_style.paragraph_format.space_before = Pt(16)
    section_style.paragraph_format.space_after = Pt(6)

    block_style = _get_or_create_style(document, "ExportBlockHeading")
    block_style.base_style = normal_style
    block_style.font.bold = True
    block_style.font.size = Pt(11.5)
    block_style.font.color.rgb = _TITLE_COLOR
    block_style.paragraph_format.space_before = Pt(8)
    block_style.paragraph_format.space_after = Pt(2)

    body_style = _get_or_create_style(document, "ExportBody")
    body_style.base_style = normal_style
    body_style.font.size = Pt(10.5)
    body_style.paragraph_format.space_after = Pt(5)
    body_style.paragraph_format.line_spacing = 1.2

    bullet_style = _get_or_create_style(document, "ExportBullet")
    bullet_style.base_style = document.styles["List Bullet"]
    bullet_style.font.size = Pt(10.5)
    bullet_style.paragraph_format.space_after = Pt(1)
    bullet_style.paragraph_format.left_indent = Pt(18)
    bullet_style.paragraph_format.first_line_indent = Pt(-9)

    warning_label_style = _get_or_create_style(document, "ExportWarningLabel")
    warning_label_style.base_style = normal_style
    warning_label_style.font.bold = True
    warning_label_style.font.size = Pt(11)
    warning_label_style.font.color.rgb = _WARNING_TEXT_COLOR
    warning_label_style.paragraph_format.space_after = Pt(2)

    warning_bullet_style = _get_or_create_style(document, "ExportWarningBullet")
    warning_bullet_style.base_style = document.styles["List Bullet"]
    warning_bullet_style.font.size = Pt(10)
    warning_bullet_style.font.color.rgb = _WARNING_TEXT_COLOR
    warning_bullet_style.paragraph_format.space_after = Pt(1)
    warning_bullet_style.paragraph_format.left_indent = Pt(18)
    warning_bullet_style.paragraph_format.first_line_indent = Pt(-9)


def _set_cell_fill(cell, fill: str) -> None:
    cell_properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    cell_properties.append(shading)


def _render_warning_callout(document: Any, warnings: list[str]) -> None:
    table = document.add_table(rows=1, cols=1)
    table.alignment = WD_ALIGN_PARAGRAPH.LEFT
    cell = table.cell(0, 0)
    _set_cell_fill(cell, _WARNING_FILL)
    label = cell.paragraphs[0]
    label.style = "ExportWarningLabel"
    label.text = "Warnings"
    for warning in warnings:
        paragraph = cell.add_paragraph(style="ExportWarningBullet")
        paragraph.text = warning


def write_docx_document(document: ExportDocument) -> bytes:
    """Render a normalized export document as DOCX bytes."""

    doc = Document()
    _configure_styles(doc)
    title = doc.add_paragraph(style="ExportTitle")
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    title.add_run(document.title)
    if document.subtitle is not None:
        doc.add_paragraph(document.subtitle, style="ExportSubtitle")
    for line in document.metadata:
        doc.add_paragraph(line, style="ExportMetadata")
    if document.warnings:
        _render_warning_callout(doc, document.warnings)
    for section in document.sections:
        if section.title is not None:
            doc.add_paragraph(section.title, style="ExportSectionHeading")
        for block in section.blocks:
            if block.heading is not None:
                doc.add_paragraph(block.heading, style="ExportBlockHeading")
            if block.body is not None:
                for paragraph in block.body.splitlines() or [block.body]:
                    if paragraph.strip():
                        doc.add_paragraph(paragraph, style="ExportBody")
            for bullet in block.bullets:
                doc.add_paragraph(bullet, style="ExportBullet")

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


__all__ = ["write_docx_document"]
