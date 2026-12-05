"""ChromaDB local persistent vector store for document ingestion and semantic retrieval."""

import hashlib
from typing import Any, Optional

from app.core.config import Settings, get_settings
from app.core.exceptions import VectorStoreError
from app.core.logging import get_logger
from app.schemas.research import SourceItem
from app.services.embedding_service import EmbeddingService

logger = get_logger(__name__)


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> list[str]:
    """Split text into overlapping character chunks for vector ingestion."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = start + chunk_size
        chunks.append(cleaned[start:end])
        if end >= len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


class VectorService:
    """ChromaDB persistent vector repository with duplicate prevention and metadata filtering."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        embedding_service: Optional[EmbeddingService] = None,
        client: Any = None,
    ):
        self.settings = settings or get_settings()
        self.embedding_service = embedding_service or EmbeddingService(self.settings)
        self._client = client
        self._collection = None

    def _get_collection(self):
        if self._collection is not None:
            return self._collection
        try:
            if self._client is None:
                import chromadb

                self._client = chromadb.PersistentClient(path=self.settings.CHROMA_PERSIST_DIRECTORY)
            self._collection = self._client.get_or_create_collection(
                name=self.settings.CHROMA_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            return self._collection
        except Exception as exc:
            raise VectorStoreError(f"Failed to initialize ChromaDB collection: {exc}") from exc

    @staticmethod
    def _make_doc_id(session_id: str, url: str, chunk_index: int) -> str:
        raw = f"{session_id}::{url.strip()}::{chunk_index}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def ingest_sources(self, session_id: str, sources: list[SourceItem]) -> int:
        """Ingest source documents into ChromaDB, preventing duplicates by deterministic ID."""
        if not sources:
            return 0

        collection = self._get_collection()
        candidate_ids: list[str] = []
        candidate_docs: list[str] = []
        candidate_metas: list[dict[str, Any]] = []

        for source in sources:
            body = source.content or source.snippet
            chunks = chunk_text(body)
            for idx, chunk in enumerate(chunks):
                doc_id = self._make_doc_id(session_id, source.url, idx)
                candidate_ids.append(doc_id)
                candidate_docs.append(chunk)
                candidate_metas.append(
                    {
                        "session_id": session_id,
                        "title": source.title[:500],
                        "url": source.url,
                        "domain": source.domain,
                        "relevance_score": float(source.relevance_score),
                        "chunk_index": idx,
                    }
                )

        if not candidate_ids:
            return 0

        try:
            existing = collection.get(ids=candidate_ids)
            existing_ids = set(existing.get("ids") or [])

            new_ids: list[str] = []
            new_docs: list[str] = []
            new_metas: list[dict[str, Any]] = []
            for doc_id, doc, meta in zip(candidate_ids, candidate_docs, candidate_metas):
                if doc_id not in existing_ids and doc_id not in new_ids:
                    new_ids.append(doc_id)
                    new_docs.append(doc)
                    new_metas.append(meta)

            if not new_ids:
                return 0

            embeddings = self.embedding_service.embed_texts(new_docs)
            collection.add(
                ids=new_ids,
                documents=new_docs,
                embeddings=embeddings,
                metadatas=new_metas,
            )
            logger.info(
                "Ingested %s chunks into ChromaDB",
                len(new_ids),
                extra={"session_id": session_id},
            )
            return len(new_ids)
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError(f"ChromaDB ingestion failed: {exc}") from exc

    def semantic_search(
        self,
        query: str,
        *,
        session_id: Optional[str] = None,
        source_url: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Perform similarity-based retrieval with optional session/source metadata filtering."""
        collection = self._get_collection()
        try:
            where_filter: Optional[dict[str, Any]] = None
            if session_id and source_url:
                where_filter = {"$and": [{"session_id": session_id}, {"url": source_url}]}
            elif session_id:
                where_filter = {"session_id": session_id}
            elif source_url:
                where_filter = {"url": source_url}

            query_embedding = self.embedding_service.embed_query(query)
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=where_filter,
            )

            docs = (results.get("documents") or [[]])[0]
            metas = (results.get("metadatas") or [[]])[0]
            dists = (results.get("distances") or [[]])[0]

            items: list[dict[str, Any]] = []
            for doc, meta, dist in zip(docs, metas, dists):
                similarity = max(0.0, min(1.0, 1.0 - float(dist)))
                items.append(
                    {
                        "content": doc,
                        "metadata": meta or {},
                        "similarity": round(similarity, 4),
                    }
                )
            return items
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError(f"ChromaDB semantic search failed: {exc}") from exc

    def get_by_source(self, session_id: str, source_url: str) -> list[dict[str, Any]]:
        """Retrieve all stored chunks for a specific source URL within a session."""
        collection = self._get_collection()
        try:
            res = collection.get(where={"$and": [{"session_id": session_id}, {"url": source_url}]})
            docs = res.get("documents") or []
            metas = res.get("metadatas") or []
            return [{"content": d, "metadata": m or {}} for d, m in zip(docs, metas)]
        except Exception as exc:
            raise VectorStoreError(f"ChromaDB source retrieval failed: {exc}") from exc

    def delete_session_vectors(self, session_id: str) -> None:
        """Delete all vectors belonging to a research session."""
        collection = self._get_collection()
        try:
            collection.delete(where={"session_id": session_id})
        except Exception as exc:
            raise VectorStoreError(f"ChromaDB delete failed: {exc}") from exc

