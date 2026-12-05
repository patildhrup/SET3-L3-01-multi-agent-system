"""Agent 2: Research Agent - executes Tavily searches, deduplicates, ranks, and ingests into ChromaDB."""

import asyncio
import json
import time
from typing import Optional

from app.agents.base import BaseAgent
from app.core.config import Settings
from app.schemas.agent import ResearcherInput, ResearcherOutput, TokenUsage
from app.schemas.research import SourceItem
from app.services.llm_service import LLMService
from app.services.search_service import SearchService, normalize_url
from app.services.vector_service import VectorService


class ResearchAgent(BaseAgent):
    agent_name = "researcher"
    prompt_filename = "researcher.txt"

    def __init__(
        self,
        llm_service: Optional[LLMService] = None,
        search_service: Optional[SearchService] = None,
        vector_service: Optional[VectorService] = None,
        settings: Optional[Settings] = None,
    ):
        super().__init__(llm_service=llm_service, settings=settings)
        self.search_service = search_service or SearchService(self.settings)
        self.vector_service = vector_service or VectorService(self.settings)

    async def run(
        self,
        agent_input: ResearcherInput,
    ) -> tuple[ResearcherOutput, TokenUsage, int]:
        start = time.perf_counter()
        queries = [q.strip() for q in agent_input.subtask.search_queries if q.strip()]
        if not queries:
            queries = [f"{agent_input.query} {agent_input.subtask.title}".strip()]

        # Execute subtask queries concurrently via Tavily
        search_tasks = [
            self.search_service.search(
                q,
                max_results=self.settings.TAVILY_MAX_RESULTS,
                session_id=agent_input.session_id,
            )
            for q in queries[:3]
        ]
        results_per_query = await asyncio.gather(*search_tasks, return_exceptions=True)

        seen_urls = {normalize_url(u) for u in agent_input.existing_urls if u}
        merged_sources: list[SourceItem] = []

        for result in results_per_query:
            if isinstance(result, Exception):
                self.logger.warning(
                    "Sub-query search failed: %s",
                    result,
                    extra={"session_id": agent_input.session_id, "agent_name": self.agent_name},
                )
                continue
            for src in result:
                norm = normalize_url(src.url)
                if norm in seen_urls:
                    continue
                seen_urls.add(norm)
                src.task_id = agent_input.subtask.id
                src.session_id = agent_input.session_id
                merged_sources.append(src)

        merged_sources.sort(
            key=lambda s: (s.relevance_score * 0.7 + s.credibility_score * 0.3),
            reverse=True,
        )

        # Ingest into ChromaDB (non-blocking thread if needed, fast local call)
        if merged_sources:
            try:
                await asyncio.to_thread(
                    self.vector_service.ingest_sources,
                    agent_input.session_id,
                    merged_sources,
                )
            except Exception as exc:
                self.logger.warning(
                    "ChromaDB ingestion warning: %s",
                    exc,
                    extra={"session_id": agent_input.session_id, "agent_name": self.agent_name},
                )

        # Synthesize extracts via LLM grounded in retrieved sources
        sources_context = [
            {
                "title": s.title,
                "url": s.url,
                "relevance_score": s.relevance_score,
                "snippet": s.snippet,
                "content_preview": s.content[:1500],
            }
            for s in merged_sources[:6]
        ]

        tokens = TokenUsage()
        key_extracts: list[str] = []
        summary = f"Retrieved {len(merged_sources)} sources for subtask '{agent_input.subtask.title}'."

        if sources_context:
            user_prompt = json.dumps(
                {
                    "research_query": agent_input.query,
                    "subtask_title": agent_input.subtask.title,
                    "subtask_description": agent_input.subtask.description,
                    "sources": sources_context,
                },
                ensure_ascii=False,
            )
            raw, tokens, _ = await self.invoke_llm(user_prompt, session_id=agent_input.session_id)
            key_extracts = [str(x) for x in (raw.get("key_extracts") or []) if str(x).strip()]
            summary = str(raw.get("summary") or summary)

        duration_ms = int((time.perf_counter() - start) * 1000)
        output = ResearcherOutput(
            subtask_title=agent_input.subtask.title,
            search_queries=queries,
            sources=merged_sources,
            key_extracts=key_extracts,
            summary=summary,
        )
        return output, tokens, duration_ms

