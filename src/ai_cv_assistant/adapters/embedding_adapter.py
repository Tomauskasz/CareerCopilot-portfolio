"""Sentence-transformers adapter for semantic matching."""

import logging
from threading import Lock
from typing import Protocol, cast

import numpy as np
from sentence_transformers import SentenceTransformer

from ai_cv_assistant.adapters.errors import EmbeddingComputationError, EmbeddingModelLoadError
from ai_cv_assistant.config import AppSettings

logger = logging.getLogger(__name__)


class EmbeddingModelProtocol(Protocol):
    def encode(self, texts: list[str], convert_to_numpy: bool = True) -> np.ndarray:
        """Encode texts into an embedding matrix."""
        del texts, convert_to_numpy
        raise NotImplementedError


_MODEL_CACHE: dict[str, EmbeddingModelProtocol] = {}
_MODEL_CACHE_LOCK = Lock()


class EmbeddingAdapter:
    """Thin wrapper around sentence-transformers embeddings."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        model: EmbeddingModelProtocol | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._model = model

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Embed one or more texts into a 2D numpy array."""

        if not texts:
            raise EmbeddingComputationError("embed_texts requires at least one input text.")

        logger.debug("Embedding %s text inputs", len(texts))

        try:
            embeddings = self._get_model().encode(texts, convert_to_numpy=True)
        except EmbeddingModelLoadError:
            raise
        except Exception as exc:  # pragma: no cover - defensive wrapper around vendor SDK
            raise EmbeddingComputationError("Failed to compute text embeddings.") from exc

        embeddings_array = np.asarray(embeddings, dtype=np.float32)
        if embeddings_array.ndim == 1:
            embeddings_array = embeddings_array.reshape(1, -1)
        elif embeddings_array.ndim != 2:
            raise EmbeddingComputationError("Embedding model returned an invalid embedding shape.")
        return cast(np.ndarray, embeddings_array)

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity between two embedding vectors."""

        vector_a = np.asarray(a, dtype=np.float32)
        vector_b = np.asarray(b, dtype=np.float32)

        if vector_a.ndim != 1 or vector_b.ndim != 1:
            raise EmbeddingComputationError("cosine_similarity expects 1D vectors.")
        if vector_a.shape[0] != vector_b.shape[0]:
            raise EmbeddingComputationError(
                "cosine_similarity expects vectors with matching lengths."
            )

        norm_a = float(np.linalg.norm(vector_a))
        norm_b = float(np.linalg.norm(vector_b))
        if norm_a == 0.0 or norm_b == 0.0:
            raise EmbeddingComputationError("cosine_similarity does not accept zero vectors.")

        return float(np.dot(vector_a, vector_b) / (norm_a * norm_b))

    def _get_model(self) -> EmbeddingModelProtocol:
        if self._model is None:
            model_name = self._settings.embedding_model
            try:
                with _MODEL_CACHE_LOCK:
                    cached_model = _MODEL_CACHE.get(model_name)
                    if cached_model is None:
                        cached_model = cast(
                            EmbeddingModelProtocol,
                            SentenceTransformer(model_name),
                        )
                        _MODEL_CACHE[model_name] = cached_model
                self._model = cached_model
            except Exception as exc:  # pragma: no cover - defensive wrapper around vendor SDK
                raise EmbeddingModelLoadError(
                    f"Failed to load embedding model '{model_name}'."
                ) from exc
        return self._model


__all__ = ["EmbeddingAdapter"]
