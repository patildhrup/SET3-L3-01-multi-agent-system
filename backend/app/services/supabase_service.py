"""Supabase PostgreSQL PostgREST repository with in-memory fallback when tables are not yet migrated."""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import SupabaseServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)

# Process-wide fallback store used only when Supabase tables do not exist yet (PGRST205)
_MEMORY_STORE: dict[str, list[dict[str, Any]]] = {
    "research_sessions": [],
    "research_tasks": [],
    "agent_executions": [],
    "research_sources": [],
    "research_findings": [],
    "verification_results": [],
    "research_reports": [],
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class _TableMissingError(Exception):
    """Internal signal that Supabase returned PGRST205 (table not in schema cache)."""


class SupabaseService:
    """Reusable async repository for Supabase PostgreSQL tables."""

    def __init__(self, settings: Optional[Settings] = None, http_client: Optional[httpx.AsyncClient] = None):
        self.settings = settings or get_settings()
        self._http_client = http_client

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.SUPABASE_URL and self.settings.supabase_auth_key)

    def _headers(self, prefer: str = "return=representation") -> dict[str, str]:
        key = self.settings.supabase_auth_key
        if not self.settings.SUPABASE_URL or not key:
            raise SupabaseServiceError("SUPABASE_URL or SUPABASE_KEY is not configured.")
        return {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": prefer,
        }

    def _table_url(self, table: str) -> str:
        base = self.settings.SUPABASE_URL.rstrip("/")
        return f"{base}/rest/v1/{table}"

    async def _request(
        self,
        method: str,
        table: str,
        *,
        params: Optional[dict[str, str]] = None,
        json_body: Any = None,
        prefer: str = "return=representation",
    ) -> Any:
        url = self._table_url(table)
        headers = self._headers(prefer=prefer)
        timeout = self.settings.SUPABASE_TIMEOUT_SECONDS
        try:
            if self._http_client is not None:
                response = await self._http_client.request(
                    method, url, headers=headers, params=params, json=json_body, timeout=timeout
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.request(method, url, headers=headers, params=params, json=json_body)
        except httpx.HTTPError as exc:
            raise SupabaseServiceError(f"Supabase connection error on {table}: {exc}", retryable=True) from exc

        if response.status_code == 404 and "PGRST205" in response.text:
            logger.warning(
                "Supabase table '%s' not found (PGRST205). Using in-memory fallback. Run backend/sql/schema.sql in Supabase.",
                table,
            )
            raise _TableMissingError(table)

        if response.status_code >= 400:
            raise SupabaseServiceError(
                f"Supabase error on {table} (HTTP {response.status_code}): {response.text}",
                retryable=response.status_code >= 500,
            )

        if not response.text:
            return []
        return response.json()

    # --- Sessions ---

    async def create_session(
        self,
        session_id: str,
        query: str,
        max_iterations: int = 2,
    ) -> dict[str, Any]:
        payload = {
            "id": session_id,
            "query": query,
            "status": "pending",
            "progress": 0,
            "iteration_count": 0,
            "max_iterations": max_iterations,
            "total_tokens": 0,
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        try:
            rows = await self._request("POST", "research_sessions", json_body=payload)
            return rows[0] if isinstance(rows, list) and rows else payload
        except _TableMissingError:
            _MEMORY_STORE["research_sessions"].insert(0, dict(payload))
            return payload

    async def update_session(self, session_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        updates = {**updates, "updated_at": _now_iso()}
        try:
            rows = await self._request(
                "PATCH",
                "research_sessions",
                params={"id": f"eq.{session_id}"},
                json_body=updates,
            )
            return rows[0] if isinstance(rows, list) and rows else {"id": session_id, **updates}
        except _TableMissingError:
            for row in _MEMORY_STORE["research_sessions"]:
                if row["id"] == session_id:
                    row.update(updates)
                    return row
            return {"id": session_id, **updates}

    async def get_session(self, session_id: str) -> Optional[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_sessions",
                params={"id": f"eq.{session_id}", "select": "*"},
            )
            return rows[0] if isinstance(rows, list) and rows else None
        except _TableMissingError:
            return next((r for r in _MEMORY_STORE["research_sessions"] if r["id"] == session_id), None)

    async def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_sessions",
                params={"select": "*", "order": "created_at.desc", "limit": str(limit)},
            )
            return rows if isinstance(rows, list) else []
        except _TableMissingError:
            return list(_MEMORY_STORE["research_sessions"][:limit])

    async def delete_session(self, session_id: str) -> bool:
        try:
            await self._request(
                "DELETE",
                "research_sessions",
                params={"id": f"eq.{session_id}"},
            )
            return True
        except _TableMissingError:
            for table in _MEMORY_STORE:
                key = "id" if table == "research_sessions" else "session_id"
                _MEMORY_STORE[table] = [r for r in _MEMORY_STORE[table] if r.get(key) != session_id]
            return True

    # --- Tasks ---

    async def create_tasks(self, session_id: str, tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not tasks:
            return []
        payload = [
            {
                "session_id": session_id,
                "title": t["title"],
                "description": t["description"],
                "search_queries": t.get("search_queries", []),
                "status": t.get("status", "pending"),
                "priority": int(t.get("priority", 1)),
            }
            for t in tasks
        ]
        try:
            rows = await self._request("POST", "research_tasks", json_body=payload)
            return rows if isinstance(rows, list) else payload
        except _TableMissingError:
            created = [{**item, "id": str(uuid.uuid4()), "created_at": _now_iso()} for item in payload]
            _MEMORY_STORE["research_tasks"].extend(created)
            return created

    async def update_task(self, task_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        try:
            rows = await self._request(
                "PATCH",
                "research_tasks",
                params={"id": f"eq.{task_id}"},
                json_body=updates,
            )
            return rows[0] if isinstance(rows, list) and rows else {"id": task_id, **updates}
        except _TableMissingError:
            for row in _MEMORY_STORE["research_tasks"]:
                if row["id"] == task_id:
                    row.update(updates)
                    return row
            return {"id": task_id, **updates}

    async def get_tasks(self, session_id: str) -> list[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_tasks",
                params={"session_id": f"eq.{session_id}", "select": "*", "order": "priority.asc,created_at.asc"},
            )
            return rows if isinstance(rows, list) else []
        except _TableMissingError:
            return [r for r in _MEMORY_STORE["research_tasks"] if r.get("session_id") == session_id]

    # --- Agent Executions ---

    async def create_agent_execution(self, record: dict[str, Any]) -> dict[str, Any]:
        try:
            rows = await self._request("POST", "agent_executions", json_body=record)
            return rows[0] if isinstance(rows, list) and rows else record
        except _TableMissingError:
            item = {**record, "id": str(uuid.uuid4())}
            _MEMORY_STORE["agent_executions"].append(item)
            return item

    async def update_agent_execution(self, execution_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        try:
            rows = await self._request(
                "PATCH",
                "agent_executions",
                params={"id": f"eq.{execution_id}"},
                json_body=updates,
            )
            return rows[0] if isinstance(rows, list) and rows else {"id": execution_id, **updates}
        except _TableMissingError:
            for row in _MEMORY_STORE["agent_executions"]:
                if row["id"] == execution_id:
                    row.update(updates)
                    return row
            return {"id": execution_id, **updates}

    async def get_agent_executions(self, session_id: str) -> list[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "agent_executions",
                params={"session_id": f"eq.{session_id}", "select": "*", "order": "started_at.asc"},
            )
            return rows if isinstance(rows, list) else []
        except _TableMissingError:
            return [r for r in _MEMORY_STORE["agent_executions"] if r.get("session_id") == session_id]

    # --- Sources ---

    async def save_sources(self, session_id: str, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not sources:
            return []
        payload = [
            {
                "session_id": session_id,
                "task_id": s.get("task_id"),
                "title": s["title"],
                "url": s["url"],
                "domain": s.get("domain", ""),
                "snippet": s.get("snippet", ""),
                "content": s.get("content", ""),
                "relevance_score": float(s.get("relevance_score", 0.0)),
                "credibility_score": float(s.get("credibility_score", 0.5)),
                "metadata": s.get("metadata", {}),
            }
            for s in sources
        ]
        try:
            rows = await self._request("POST", "research_sources", json_body=payload)
            return rows if isinstance(rows, list) else payload
        except _TableMissingError:
            created = [{**item, "id": str(uuid.uuid4()), "created_at": _now_iso()} for item in payload]
            _MEMORY_STORE["research_sources"].extend(created)
            return created

    async def get_sources(self, session_id: str) -> list[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_sources",
                params={"session_id": f"eq.{session_id}", "select": "*", "order": "relevance_score.desc"},
            )
            return rows if isinstance(rows, list) else []
        except _TableMissingError:
            return [r for r in _MEMORY_STORE["research_sources"] if r.get("session_id") == session_id]

    # --- Findings ---

    async def save_findings(self, session_id: str, findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not findings:
            return []
        payload = [
            {
                "session_id": session_id,
                "category": f.get("category", "finding"),
                "title": f["title"],
                "summary": f["summary"],
                "evidence_urls": f.get("evidence_urls", []),
                "confidence": float(f.get("confidence", 0.7)),
                "metadata": f.get("metadata", {}),
            }
            for f in findings
        ]
        try:
            rows = await self._request("POST", "research_findings", json_body=payload)
            return rows if isinstance(rows, list) else payload
        except _TableMissingError:
            created = [{**item, "id": str(uuid.uuid4()), "created_at": _now_iso()} for item in payload]
            _MEMORY_STORE["research_findings"].extend(created)
            return created

    async def get_findings(self, session_id: str) -> list[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_findings",
                params={"session_id": f"eq.{session_id}", "select": "*", "order": "created_at.asc"},
            )
            return rows if isinstance(rows, list) else []
        except _TableMissingError:
            return [r for r in _MEMORY_STORE["research_findings"] if r.get("session_id") == session_id]

    # --- Verification Results ---

    async def save_verifications(self, session_id: str, verifications: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not verifications:
            return []
        payload = [
            {
                "session_id": session_id,
                "claim": v["claim"],
                "status": v["status"],
                "confidence": float(v.get("confidence", 0.0)),
                "evidence_summary": v.get("evidence_summary", ""),
                "source_urls": v.get("source_urls", []),
                "contradiction_notes": v.get("contradiction_notes"),
                "needs_additional_research": bool(v.get("needs_additional_research", False)),
            }
            for v in verifications
        ]
        try:
            rows = await self._request("POST", "verification_results", json_body=payload)
            return rows if isinstance(rows, list) else payload
        except _TableMissingError:
            created = [{**item, "id": str(uuid.uuid4()), "created_at": _now_iso()} for item in payload]
            _MEMORY_STORE["verification_results"].extend(created)
            return created

    async def get_verifications(self, session_id: str) -> list[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "verification_results",
                params={"session_id": f"eq.{session_id}", "select": "*", "order": "created_at.asc"},
            )
            return rows if isinstance(rows, list) else []
        except _TableMissingError:
            return [r for r in _MEMORY_STORE["verification_results"] if r.get("session_id") == session_id]

    # --- Reports ---

    async def save_report(self, session_id: str, report: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "session_id": session_id,
            "title": report["title"],
            "executive_summary": report["executive_summary"],
            "markdown_content": report["markdown_content"],
            "sections": report.get("sections", {}),
            "citations": report.get("citations", []),
            "verified_claims_count": int(report.get("verified_claims_count", 0)),
            "total_claims_count": int(report.get("total_claims_count", 0)),
            "duration_ms": report.get("duration_ms"),
        }
        try:
            rows = await self._request("POST", "research_reports", json_body=payload)
            return rows[0] if isinstance(rows, list) and rows else payload
        except _TableMissingError:
            created = {**payload, "id": str(uuid.uuid4()), "created_at": _now_iso()}
            _MEMORY_STORE["research_reports"].insert(0, created)
            return created

    async def get_report_by_session(self, session_id: str) -> Optional[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_reports",
                params={"session_id": f"eq.{session_id}", "select": "*", "order": "created_at.desc", "limit": "1"},
            )
            return rows[0] if isinstance(rows, list) and rows else None
        except _TableMissingError:
            return next((r for r in _MEMORY_STORE["research_reports"] if r.get("session_id") == session_id), None)

    async def get_report_by_id(self, report_id: str) -> Optional[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_reports",
                params={"id": f"eq.{report_id}", "select": "*"},
            )
            return rows[0] if isinstance(rows, list) and rows else None
        except _TableMissingError:
            return next((r for r in _MEMORY_STORE["research_reports"] if r.get("id") == report_id), None)

    async def list_reports(self, limit: int = 50) -> list[dict[str, Any]]:
        try:
            rows = await self._request(
                "GET",
                "research_reports",
                params={"select": "*", "order": "created_at.desc", "limit": str(limit)},
            )
            return rows if isinstance(rows, list) else []
        except _TableMissingError:
            return list(_MEMORY_STORE["research_reports"][:limit])
