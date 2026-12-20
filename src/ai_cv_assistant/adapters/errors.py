"""Typed error hierarchy for external adapters."""


class AdapterError(Exception):
    """Base exception for adapter-level failures."""


class AdapterConfigurationError(AdapterError):
    """Raised when adapter configuration is missing or invalid."""


class OpenAIAdapterError(AdapterError):
    """Base exception for OpenAI adapter failures."""


class OpenAIConfigurationError(AdapterConfigurationError, OpenAIAdapterError):
    """Raised when OpenAI settings are incomplete."""


class OpenAITimeoutAdapterError(OpenAIAdapterError):
    """Raised when an OpenAI request times out."""


class OpenAIRateLimitAdapterError(OpenAIAdapterError):
    """Raised when OpenAI rejects a request due to rate limits."""


class OpenAIRequestAdapterError(OpenAIAdapterError):
    """Raised for non-timeout request failures against OpenAI."""


class OpenAIResponseFormatError(OpenAIAdapterError):
    """Raised when an OpenAI response cannot be converted into the expected shape."""


class DoclingAdapterError(AdapterError):
    """Base exception for document parsing adapter failures."""


class UnsupportedDocumentTypeError(DoclingAdapterError):
    """Raised when a file type is not supported by the parser."""


class DocumentParsingError(DoclingAdapterError):
    """Raised when a supported document cannot be parsed successfully."""


class EmbeddingAdapterError(AdapterError):
    """Base exception for embedding adapter failures."""


class EmbeddingModelLoadError(AdapterConfigurationError, EmbeddingAdapterError):
    """Raised when the embedding model cannot be loaded."""


class EmbeddingComputationError(EmbeddingAdapterError):
    """Raised when embeddings cannot be computed."""


__all__ = [
    "AdapterConfigurationError",
    "AdapterError",
    "DoclingAdapterError",
    "DocumentParsingError",
    "EmbeddingAdapterError",
    "EmbeddingComputationError",
    "EmbeddingModelLoadError",
    "OpenAIAdapterError",
    "OpenAIConfigurationError",
    "OpenAIRateLimitAdapterError",
    "OpenAIRequestAdapterError",
    "OpenAIResponseFormatError",
    "OpenAITimeoutAdapterError",
    "UnsupportedDocumentTypeError",
]
