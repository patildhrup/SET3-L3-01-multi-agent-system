"""FastAPI endpoint tests."""

from fastapi.testclient import TestClient

from app.api.routes_reports import get_supabase as reports_get_supabase
from app.api.routes_research import get_supabase as research_get_supabase
from app.api.routes_research import get_vector_service
from app.main import app


class FakeSupabaseRepo:
    def __init__(self):
        self.sessions = {
            "s1": {
                "id": "s1",
                "query": "AI Agents",
                "status": "completed",
                "current_agent": None,
                "progress": 100,
                "iteration_count": 1,
                "max_iterations": 2,
                "total_tokens": 300,
                "research_plan": {"objective": "Test"},
            }
        }
        self.reports = {
            "r1": {
                "id": "r1",
                "session_id": "s1",
                "title": "AI Agents Report",
                "executive_summary": "Summary",
                "markdown_content": "# AI Agents Report\n\n## 1. Executive Summary\n\nSummary",
                "sections": {},
                "citations": [],
                "verified_claims_count": 1,
                "total_claims_count": 1,
            }
        }

    async def create_session(self, session_id: str, query: str, max_iterations: int = 2):
        self.sessions[session_id] = {"id": session_id, "query": query, "status": "pending", "progress": 0}
        return self.sessions[session_id]

    async def get_session(self, session_id: str):
        return self.sessions.get(session_id)

    async def list_sessions(self, limit: int = 50):
        return list(self.sessions.values())

    async def get_tasks(self, session_id: str):
        return []

    async def get_agent_executions(self, session_id: str):
        return [{"agent_name": "orchestrator", "status": "completed"}]

    async def get_sources(self, session_id: str):
        return [{"title": "Source", "url": "https://example.com"}]

    async def get_findings(self, session_id: str):
        return [{"title": "Finding", "summary": "Detail"}]

    async def get_verifications(self, session_id: str):
        return [{"claim": "Claim", "status": "Verified"}]

    async def get_report_by_session(self, session_id: str):
        return next((r for r in self.reports.values() if r["session_id"] == session_id), None)

    async def get_report_by_id(self, report_id: str):
        return self.reports.get(report_id)

    async def list_reports(self, limit: int = 50):
        return list(self.reports.values())

    async def delete_session(self, session_id: str):
        self.sessions.pop(session_id, None)
        return True


class FakeVectorCleanup:
    def delete_session_vectors(self, session_id: str):
        return None


def test_api_endpoints():
    fake_repo = FakeSupabaseRepo()
    app.dependency_overrides[research_get_supabase] = lambda: fake_repo
    app.dependency_overrides[reports_get_supabase] = lambda: fake_repo
    app.dependency_overrides[get_vector_service] = lambda: FakeVectorCleanup()

    try:
        client = TestClient(app)

        assert client.get("/health").status_code == 200
        assert client.get("/api/research/s1").status_code == 200
        assert client.get("/api/research/s1/status").json()["progress"] == 100
        assert len(client.get("/api/research/s1/agents").json()) == 1
        assert len(client.get("/api/research/s1/sources").json()) == 1
        assert len(client.get("/api/research/s1/findings").json()) == 1
        assert len(client.get("/api/research/s1/verification").json()) == 1
        assert client.get("/api/research/s1/report").json()["id"] == "r1"

        assert len(client.get("/api/reports").json()) == 1
        assert client.get("/api/reports/r1").json()["title"] == "AI Agents Report"

        pdf_resp = client.get("/api/reports/r1/download")
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF-")

        del_resp = client.delete("/api/research/s1")
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted"] is True
    finally:
        app.dependency_overrides.clear()

