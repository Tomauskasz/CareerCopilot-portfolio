"""PDF writer for normalized export documents."""

from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Flowable,
    ListFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ai_cv_assistant.ui.export.models import ExportDocument


def _paragraph_text(value: str) -> str:
    return escape(value).replace("\n", "<br/>")


def write_pdf_document(document: ExportDocument) -> bytes:
    """Render a normalized export document as PDF bytes."""

    buffer = BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ExportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1F2937"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ExportSubtitle",
        parent=styles["BodyText"],
        fontName="Helvetica-Oblique",
        fontSize=11,
        leading=13,
        textColor=colors.HexColor("#5B6573"),
        spaceAfter=3,
    )
    metadata_style = ParagraphStyle(
        "ExportMetadata",
        parent=styles["BodyText"],
        fontSize=8.8,
        leading=10.5,
        textColor=colors.HexColor("#5B6573"),
        spaceAfter=2,
    )
    section_style = ParagraphStyle(
        "ExportSectionHeading",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=17,
        textColor=colors.HexColor("#1F2937"),
        spaceBefore=10,
        spaceAfter=5,
    )
    block_style = ParagraphStyle(
        "ExportBlockHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=14,
        textColor=colors.HexColor("#1F2937"),
        spaceBefore=6,
        spaceAfter=2,
    )
    body_style = ParagraphStyle(
        "ExportBody",
        parent=styles["BodyText"],
        fontSize=10.25,
        leading=13,
        textColor=colors.HexColor("#24303F"),
        spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "ExportBullet",
        parent=styles["BodyText"],
        fontSize=10.1,
        leading=12.5,
        textColor=colors.HexColor("#24303F"),
        leftIndent=4,
        spaceAfter=1,
    )
    warning_label_style = ParagraphStyle(
        "ExportWarningLabel",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=10.8,
        leading=13,
        textColor=colors.HexColor("#7C2D12"),
        spaceAfter=4,
    )
    warning_style = ParagraphStyle(
        "ExportWarning",
        parent=styles["BodyText"],
        fontSize=9.8,
        leading=12,
        textColor=colors.HexColor("#7C2D12"),
        spaceAfter=3,
    )
    story: list[Flowable] = [Paragraph(_paragraph_text(document.title), title_style)]
    if document.subtitle is not None:
        story.extend([Paragraph(_paragraph_text(document.subtitle), subtitle_style), Spacer(1, 3)])
    for line in document.metadata:
        story.append(Paragraph(_paragraph_text(line), metadata_style))
    if document.metadata:
        story.append(Spacer(1, 8))
    if document.warnings:
        warning_rows: list[list[Flowable]] = [[Paragraph("Warnings", warning_label_style)]]
        for warning in document.warnings:
            warning_rows.append([Paragraph(_paragraph_text(warning), warning_style)])
        warning_table = Table(warning_rows, colWidths=[6.4 * inch])
        warning_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor("#F59E0B")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#FCD34D")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.extend([warning_table, Spacer(1, 10)])
    for section in document.sections:
        if section.title is not None:
            story.append(Paragraph(_paragraph_text(section.title), section_style))
        for block in section.blocks:
            if block.heading is not None:
                story.append(Paragraph(_paragraph_text(block.heading), block_style))
            if block.body is not None:
                story.append(Paragraph(_paragraph_text(block.body), body_style))
            if block.bullets:
                story.append(
                    ListFlowable(
                        [
                            Paragraph(_paragraph_text(bullet), bullet_style)
                            for bullet in block.bullets
                        ],
                        bulletType="bullet",
                        leftIndent=18,
                        spaceBefore=2,
                        spaceAfter=4,
                    )
                )
            story.append(Spacer(1, 6 if block.bullets else 4))
    pdf.build(story)
    return buffer.getvalue()


__all__ = ["write_pdf_document"]
