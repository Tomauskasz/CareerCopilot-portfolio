"""Adapters for external providers and SDKs."""

from ai_cv_assistant.adapters.docling_adapter import DoclingAdapter
from ai_cv_assistant.adapters.embedding_adapter import EmbeddingAdapter
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter

__all__ = ["DoclingAdapter", "EmbeddingAdapter", "OpenAIAdapter"]
