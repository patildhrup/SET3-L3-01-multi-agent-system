"""Reports history, retrieval, and PDF download API routes."""

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.core.config import Settings, get_settings
from app.core.exceptions import SupabaseServiceError
from app.services.report_service import ReportService
from app.services.supabase_service import SupabaseService

router = APIRouter(prefix="/reports", tags=["Reports"])


def get_supabase(settings: Settings = Depends(get_settings)) -> SupabaseService:
    return SupabaseService(settings)


@router.get("")
async def list_reports(
    limit: int = 50,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[dict[str, Any]]:
    """Retrieve research report history."""
    try:
        return await supabase.list_reports(limit=limit)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc


@router.get("/{report_id}")
async def get_report(
    report_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> dict[str, Any]:
    """Retrieve a specific research report by ID."""
    try:
        report = await supabase.get_report_by_id(report_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc

    if not report:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")
    return report


@router.get("/{report_id}/download")
async def download_report_pdf(
    report_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> Response:
    """Download a research report as a styled PDF."""
    try:
        report = await supabase.get_report_by_id(report_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc

    if not report:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    title = report.get("title") or "Research Report"
    markdown_content = report.get("markdown_content") or ""
    executive_summary = report.get("executive_summary") or ""

    pdf_bytes = ReportService.generate_pdf_bytes(
        title=title,
        markdown_content=markdown_content,
        executive_summary=executive_summary,
    )

    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", title.lower()).strip("-")[:60] or "research-report"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}.pdf"'},
    )

