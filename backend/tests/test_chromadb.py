"""ChromaDB integration tests with deterministic local embeddings."""

from app.schemas.research import SourceItem
from app.services.vector_service import VectorService


class DeterministicEmbeddingService:
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for t in texts:
            lower = t.lower()
            vectors.append(
                [
                    1.0 if "langgraph" in lower else 0.1,
                    1.0 if "supabase" in lower else 0.1,
                    float(len(t) % 10) / 10.0,
                ]
            )
        return vectors

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


def test_chromadb_ingest_dedupe_search_and_delete(test_settings):
    service = VectorService(
        settings=test_settings,
        embedding_service=DeterministicEmbeddingService(),
    )
    sources = [
        SourceItem(
            title="LangGraph Guide",
            url="https://example.com/langgraph",
            domain="example.com",
            content="LangGraph is a framework for stateful multi-agent workflows.",
            relevance_score=0.95,
        ),
        SourceItem(
            title="Supabase Guide",
            url="https://example.com/supabase",
            domain="example.com",
            content="Supabase provides managed PostgreSQL storage.",
            relevance_score=0.85,
        ),
    ]

    inserted = service.ingest_sources("sess-chroma-1", sources)
    assert inserted == 2

    # Duplicate prevention
    inserted_again = service.ingest_sources("sess-chroma-1", sources)
    assert inserted_again == 0

    # Semantic search with session metadata filter
    hits = service.semantic_search("LangGraph workflows", session_id="sess-chroma-1", top_k=2)
    assert len(hits) == 2
    assert hits[0]["metadata"]["url"] == "https://example.com/langgraph"

    # Source-based retrieval
    by_src = service.get_by_source("sess-chroma-1", "https://example.com/supabase")
    assert len(by_src) == 1
    assert "PostgreSQL" in by_src[0]["content"]

    # Cleanup
    service.delete_session_vectors("sess-chroma-1")
    assert service.get_by_source("sess-chroma-1", "https://example.com/supabase") == []

