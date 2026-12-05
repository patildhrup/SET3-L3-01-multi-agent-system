"""Hugging Face embeddings service with HF Inference API and local ONNX fallback."""

from typing import TYPE_CHECKING, Optional

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import VectorStoreError
from app.core.logging import get_logger

if TYPE_CHECKING:
    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

logger = get_logger(__name__)


class EmbeddingService:
    """Generates dense vector embeddings using Hugging Face models."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._local_ef: Optional["ONNXMiniLM_L6_V2"] = None

    def _get_local_ef(self) -> "ONNXMiniLM_L6_V2":
        if self._local_ef is None:
            try:
                from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
            except ImportError as exc:
                raise VectorStoreError(
                    "chromadb is not installed in the active Python environment. "
                    "Run the backend using backend\\venv\\Scripts\\uvicorn.exe."
                ) from exc
            self._local_ef = ONNXMiniLM_L6_V2()
        return self._local_ef

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts via Hugging Face Inference API or local ONNX MiniLM."""
        if not texts:
            return []

        cleaned = [t.strip() if t and t.strip() else " " for t in texts]

        if self.settings.HUGGINGFACE_API_KEY:
            try:
                return self._embed_via_hf_api(cleaned)
            except Exception as exc:
                logger.warning("HF Inference API failed (%s); falling back to local ONNX MiniLM.", exc)

        try:
            ef = self._get_local_ef()
            vectors = ef(cleaned)
            return [[float(x) for x in vec] for vec in vectors]
        except Exception as exc:
            raise VectorStoreError(f"Failed to generate embeddings: {exc}") from exc

    def embed_query(self, query: str) -> list[float]:
        """Embed a single search query."""
        vectors = self.embed_texts([query])
        if not vectors:
            raise VectorStoreError("Empty embedding returned for query.")
        return vectors[0]

    def _embed_via_hf_api(self, texts: list[str]) -> list[list[float]]:
        url = f"https://router.huggingface.co/hf-inference/models/{self.settings.HF_EMBEDDING_MODEL}/pipeline/feature-extraction"
        headers = {"Authorization": f"Bearer {self.settings.HUGGINGFACE_API_KEY}"}
        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, headers=headers, json={"inputs": texts, "options": {"wait_for_model": True}})
        if response.status_code >= 400:
            raise VectorStoreError(f"HF Inference API returned {response.status_code}: {response.text}")
        data = response.json()
        if not isinstance(data, list) or not data:
            raise VectorStoreError("Unexpected HF Inference API embedding format.")
        # Handle token-level output vs sentence-level output
        result: list[list[float]] = []
        for item in data:
            if item and isinstance(item[0], list):
                # Mean pool token vectors
                dim = len(item[0])
                pooled = [sum(tok[i] for tok in item) / len(item) for i in range(dim)]
                result.append(pooled)
            else:
                result.append([float(x) for x in item])
        return result

