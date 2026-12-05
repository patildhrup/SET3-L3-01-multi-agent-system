"""Report Markdown and PDF generation tests."""

from app.schemas.report import CitationItem, ReportSections
from app.services.report_service import ReportService


def test_markdown_and_pdf_generation():
    sections = ReportSections(
        executive_summary="Executive summary text.",
        research_objective="Objective text.",
        key_findings="- Finding 1\n- Finding 2",
        conclusion="Final conclusion.",
    )
    citations = [CitationItem(index=1, title="Example Source", url="https://example.com", domain="example.com")]
    md = ReportService.build_markdown("Test Research Report", sections, citations)

    assert "# Test Research Report" in md
    assert "## 1. Executive Summary" in md
    assert "## 11. References and Citations" in md
    assert "https://example.com" in md

    pdf_bytes = ReportService.generate_pdf_bytes("Test Research Report", md, sections.executive_summary)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 500

