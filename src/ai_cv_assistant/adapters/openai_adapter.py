"""OpenAI Responses API adapter with typed contracts and retries."""

import json
import logging
from collections.abc import Callable
from typing import Any, Protocol, TypeVar, cast

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError
from openai.types.responses.response_text_config_param import ResponseTextConfigParam
from pydantic import BaseModel, ValidationError
from tenacity import (
    Retrying,
    before_sleep_log,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from ai_cv_assistant.adapters.errors import (
    OpenAIConfigurationError,
    OpenAIRateLimitAdapterError,
    OpenAIRequestAdapterError,
    OpenAIResponseFormatError,
    OpenAITimeoutAdapterError,
)
from ai_cv_assistant.config import AppSettings

StructuredResponseT = TypeVar("StructuredResponseT", bound=BaseModel)
ResponseT = TypeVar("ResponseT")

logger = logging.getLogger(__name__)


class ResponsesClientProtocol(Protocol):
    """Expose the subset of the Responses client used by this adapter."""

    def create(self, **kwargs: object) -> Any:
        """Create a response with the supplied OpenAI request payload."""
        ...


class OpenAIClientProtocol(Protocol):
    """Expose the OpenAI client surface consumed by the adapter."""

    @property
    def responses(self) -> ResponsesClientProtocol:
        """Return the responses client used for generation calls."""
        ...


class OpenAIAdapter:
    """Thin wrapper around the OpenAI Responses API."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        client: OpenAIClientProtocol | None = None,
    ) -> None:
        """Initialize the adapter with settings and an optional injected client."""

        self._settings = settings or AppSettings()
        self._model = self._settings.openai_model
        self._timeout_seconds = self._settings.openai_timeout_seconds
        self._max_retries = self._settings.openai_max_retries

        if client is not None:
            self._client = client
            return

        if not self._settings.openai_api_key:
            raise OpenAIConfigurationError("OPENAI_API_KEY must be set to use the OpenAI adapter.")

        self._client = OpenAI(
            api_key=self._settings.openai_api_key,
            timeout=self._timeout_seconds,
        )

    def generate_text(
        self,
        *,
        input_text: str,
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> str:
        """Generate text from the OpenAI Responses API."""

        logger.debug("Generating OpenAI text response with model %s", model or self._model)

        response = cast(
            Any,
            self._run_with_retries(
                lambda: self._client.responses.create(
                    model=model or self._model,
                    input=input_text,
                    instructions=instructions,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    timeout=self._timeout_seconds,
                )
            ),
        )
        output_text = getattr(response, "output_text", None)
        if not isinstance(output_text, str) or not output_text.strip():
            raise OpenAIResponseFormatError("OpenAI response did not include output_text.")
        return output_text

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[StructuredResponseT],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> StructuredResponseT:
        """Generate structured output parsed into a Pydantic model."""

        logger.debug("Generating OpenAI structured response with model %s", model or self._model)

        response_format = self._build_response_format(text_format)
        response = cast(
            Any,
            self._run_with_retries(
                lambda: self._client.responses.create(
                    model=model or self._model,
                    input=input_text,
                    instructions=instructions,
                    text=cast(ResponseTextConfigParam, {"format": response_format}),
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    timeout=self._timeout_seconds,
                )
            ),
        )
        output_text = getattr(response, "output_text", None)
        if not isinstance(output_text, str) or not output_text.strip():
            raise OpenAIResponseFormatError("OpenAI response did not include structured JSON text.")

        try:
            return self._validate_structured_output(output_text, text_format)
        except json.JSONDecodeError as exc:
            raise OpenAIResponseFormatError(
                "OpenAI response could not be parsed into "
                f"{text_format.__name__}: JSON decode error at line {exc.lineno}, "
                f"column {exc.colno}: {exc.msg}"
            ) from exc
        except ValidationError as exc:
            raise OpenAIResponseFormatError(
                "OpenAI response could not be parsed into "
                f"{text_format.__name__}: {self._summarize_validation_error(exc)}"
            ) from exc

    def _run_with_retries(self, operation: Callable[[], ResponseT]) -> ResponseT:
        retrying = Retrying(
            reraise=True,
            stop=stop_after_attempt(self._max_retries + 1),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception(self._is_retryable_exception),
            before_sleep=before_sleep_log(logger, logging.WARNING),
        )

        try:
            for attempt in retrying:
                with attempt:
                    return operation()
        except APITimeoutError as exc:
            raise OpenAITimeoutAdapterError("OpenAI request timed out.") from exc
        except RateLimitError as exc:
            raise OpenAIRateLimitAdapterError("OpenAI rate limit exceeded.") from exc
        except APIConnectionError as exc:
            raise OpenAIRequestAdapterError(
                f"OpenAI request failed: connection error: {exc}"
            ) from exc
        except APIStatusError as exc:
            raise OpenAIRequestAdapterError(self._build_status_error_message(exc)) from exc

        raise OpenAIRequestAdapterError("OpenAI request failed without a response.")

    @classmethod
    def _build_response_format(cls, text_format: type[StructuredResponseT]) -> dict[str, object]:
        return {
            "type": "json_schema",
            "name": text_format.__name__,
            "schema": cls._sanitize_json_schema(text_format.model_json_schema()),
        }

    @staticmethod
    def _validate_structured_output(
        output_text: str, text_format: type[StructuredResponseT]
    ) -> StructuredResponseT:
        payload = json.loads(output_text)
        return text_format.model_validate(payload)

    @staticmethod
    def _summarize_validation_error(error: ValidationError) -> str:
        summarized_errors: list[str] = []
        for item in error.errors()[:3]:
            location = item.get("loc", ())
            path = ".".join(str(part) for part in location)
            message = item.get("msg", "Validation error")
            summarized_errors.append(f"{path}: {message}" if path else str(message))
        if not summarized_errors:
            return "Validation failed."
        return "Validation failed. " + " | ".join(summarized_errors)

    @classmethod
    def _sanitize_json_schema(cls, value: object) -> object:
        return cls._sanitize_json_schema_value(value, inside_properties=False)

    @classmethod
    def _sanitize_json_schema_value(cls, value: object, *, inside_properties: bool) -> object:
        if isinstance(value, dict):
            sanitized = cls._sanitize_json_schema_dict(value, inside_properties=inside_properties)
            return cls._sanitize_object_schema(sanitized)
        if isinstance(value, list):
            return [
                cls._sanitize_json_schema_value(item, inside_properties=inside_properties)
                for item in value
            ]
        return value

    @classmethod
    def _sanitize_json_schema_dict(
        cls,
        value: dict[object, object],
        *,
        inside_properties: bool,
    ) -> dict[object, object]:
        """Sanitize one JSON-schema mapping recursively."""

        return {
            key: cls._sanitize_json_schema_value(
                nested_value,
                inside_properties=key == "properties",
            )
            for key, nested_value in value.items()
            if inside_properties or key not in {"default", "format", "title"}
        }

    @classmethod
    def _sanitize_object_schema(cls, sanitized: dict[object, object]) -> dict[object, object]:
        """Apply OpenAI-compatible object-schema post-processing."""

        properties = sanitized.get("properties")
        if sanitized.get("type") != "object" or not isinstance(properties, dict):
            return sanitized
        for key in cls._provenance_property_keys(properties):
            properties.pop(key, None)
        sanitized["required"] = list(properties.keys())
        sanitized["additionalProperties"] = False
        return sanitized

    @staticmethod
    def _provenance_property_keys(properties: dict[object, object]) -> list[object]:
        """Return schema property keys that should be stripped as provenance-only fields."""

        return [
            key
            for key in properties
            if key == "source_excerpt"
            or (isinstance(key, str) and key.endswith("_source_excerpt"))
            or (isinstance(key, str) and key.endswith("_source_excerpts"))
        ]

    @staticmethod
    def _is_retryable_exception(exception: BaseException) -> bool:
        if isinstance(exception, (APITimeoutError, APIConnectionError, RateLimitError)):
            return True
        if isinstance(exception, APIStatusError):
            status_code = getattr(exception, "status_code", None)
            return isinstance(status_code, int) and (
                status_code in {408, 409} or status_code >= 500
            )
        return False

    @staticmethod
    def _build_status_error_message(exception: APIStatusError) -> str:
        message = "OpenAI request failed."
        status_code = getattr(exception, "status_code", None)
        if isinstance(status_code, int):
            message = f"OpenAI request failed with status {status_code}."

        body = getattr(exception, "body", None)
        if body:
            body_text = str(body)
            message = f"{message} Response body: {body_text}"

        return message


__all__ = ["OpenAIAdapter", "StructuredResponseT"]
