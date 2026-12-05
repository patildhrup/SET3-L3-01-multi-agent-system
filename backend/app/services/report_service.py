"""Report formatting (Markdown) and PDF generation (ReportLab)."""

import io
import re
from xml.sax.saxutils import escape

from app.schemas.report import CitationItem, ReportSections

SECTION_ORDER: list[tuple[str, str]] = [
    ("executive_summary", "1. Executive Summary"),
    ("research_objective", "2. Research Objective"),
    ("research_methodology", "3. Research Methodology"),
    ("key_findings", "4. Key Findings"),
    ("detailed_analysis", "5. Detailed Analysis"),
    ("industry_trends", "6. Industry Trends"),
    ("advantages_and_disadvantages", "7. Advantages and Disadvantages"),
    ("verified_facts", "8. Verified Facts"),
    ("contradictions_and_limitations", "9. Contradictions and Limitations"),
    ("conclusion", "10. Conclusion"),
    ("references_and_citations", "11. References and Citations"),
]


class ReportService:
    """Renders 11-section Markdown reports and converts them to styled PDF bytes."""

    @staticmethod
    def build_markdown(title: str, sections: ReportSections, citations: list[CitationItem]) -> str:
        lines: list[str] = [f"# {title}", ""]
        section_dict = sections.model_dump()

        for key, heading in SECTION_ORDER:
            content = (section_dict.get(key) or "").strip()
            if key == "references_and_citations" and not content and citations:
                content = "\n".join(
                    f"[{c.index}] {c.title} — {c.url}" for c in citations
                )
            if not content:
                content = "No data recorded for this section."
            lines.append(f"## {heading}")
            lines.append("")
            lines.append(content)
            lines.append("")

        return "\n".join(lines).strip()

    @staticmethod
    def generate_pdf_bytes(title: str, markdown_content: str, executive_summary: str = "") -> bytes:
        """Convert report title and Markdown content into a clean PDF document."""
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=LETTER,
            rightMargin=0.75 * inch,
            leftMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
            title=title,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Title"],
            fontSize=20,
            leading=25,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=14,
        )
        h2_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#1E3A8A"),
            spaceBefore=12,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            "ReportBody",
            parent=styles["BodyText"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=6,
        )
        bullet_style = ParagraphStyle(
            "ReportBullet",
            parent=body_style,
            leftIndent=16,
            bulletIndent=6,
        )

        story = [Paragraph(escape(title), title_style), Spacer(1, 6)]

        if executive_summary and executive_summary.strip() not in markdown_content:
            story.append(Paragraph("Executive Summary", h2_style))
            story.append(Paragraph(escape(executive_summary.strip()), body_style))

        for raw_line in markdown_content.splitlines():
            line = raw_line.strip()
            if not line:
                story.append(Spacer(1, 4))
                continue
            if line.startswith("# ") and line[2:].strip() == title.strip():
                continue
            if line.startswith("## "):
                story.append(Paragraph(escape(line[3:].strip()), h2_style))
                continue
            if line.startswith("### "):
                story.append(Paragraph(f"<b>{escape(line[4:].strip())}</b>", body_style))
                continue
            if line.startswith(("- ", "* ")):
                cleaned = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", escape(line[2:].strip()))
                story.append(Paragraph(f"&bull; {cleaned}", bullet_style))
                continue

            cleaned = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", escape(line))
            story.append(Paragraph(cleaned, body_style))

        doc.build(story)
        return buffer.getvalue()

