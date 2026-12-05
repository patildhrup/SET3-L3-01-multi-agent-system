"""FastAPI router exports."""

from app.api.routes_reports import router as reports_router
from app.api.routes_research import router as research_router

__all__ = ["reports_router", "research_router"]

