import json
from types import SimpleNamespace
from typing import cast

import pytest
from openai import APIStatusError
from pydantic import BaseModel, Field, HttpUrl

from ai_cv_assistant.adapters.errors import (
    OpenAIConfigurationError,
    OpenAIRateLimitAdapterError,
    OpenAIRequestAdapterError,
    OpenAIResponseFormatError,
    OpenAITimeoutAdapterError,
)
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings


class StructuredResult(BaseModel):
    summary: str


class UrlStructuredResult(BaseModel):
    homepage: HttpUrl | None = None


class NestedTitleItem(BaseModel):
    title: str
    severity: str


class NestedTitleResult(BaseModel):
    issues: list[NestedTitleItem]


class ProvenanceItem(BaseModel):
    title: str
    source_excerpt: str | None = None
    field_source_excerpts: dict[str, str] = Field(default_factory=dict)


class ProvenanceResult(BaseModel):
    items: list[ProvenanceItem]


def build_timeout_error() -> Exception:
    from openai import APITimeoutError

    class TestTimeoutError(APITimeoutError):
        def __init__(self) -> None:
            Exception.__init__(self, "timeout")

    return TestTimeoutError()


def build_connection_error() -> Exception:
    from openai import APIConnectionError

    class TestConnectionError(APIConnectionError):
        def __init__(self) -> None:
            Exception.__init__(self, "connection")

    return TestConnectionError()


def build_rate_limit_error() -> Exception:
    from openai import RateLimitError

    class TestRateLimitError(RateLimitError):
        def __init__(self) -> None:
            Exception.__init__(self, "rate limit")
            self.status_code = 429

    return TestRateLimitError()


def build_status_error(status_code: int) -> Exception:
    from openai import APIStatusError

    class TestStatusError(APIStatusError):
        def __init__(self, code: int) -> None:
            Exception.__init__(self, f"status {code}")
            self.status_code = code

    return TestStatusError(status_code)


def build_status_error_with_body(status_code: int, body: object) -> Exception:
    from openai import APIStatusError

    class TestStatusError(APIStatusError):
        def __init__(self, code: int, response_body: object) -> None:
            Exception.__init__(self, f"status {code}")
            self.status_code = code
            self.body = response_body

    return TestStatusError(status_code, body)


class FakeResponsesClient:
    def __init__(self) -> None:
        self.create_calls: list[dict[str, object]] = []
        self.create_result: object = SimpleNamespace(output_text="generated text")
        self.create_results: list[object] = []

    def create(self, **kwargs: object) -> object:
        self.create_calls.append(kwargs)
        result = self.create_results.pop(0) if self.create_results else self.create_result
        if isinstance(result, Exception):
            raise result
        return result


class FakeOpenAIClient:
    def __init__(self, responses: FakeResponsesClient) -> None:
        self._responses = responses

    @property
    def responses(self) -> FakeResponsesClient:
        return self._responses


def test_openai_adapter_requires_api_key_without_client() -> None:
    settings = AppSettings.model_validate({"OPENAI_API_KEY": None})

    with pytest.raises(OpenAIConfigurationError):
        OpenAIAdapter(settings=settings)


def test_generate_text_uses_default_model_and_timeout() -> None:
    responses = FakeResponsesClient()
    client = FakeOpenAIClient(responses)
    settings = AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "OPENAI_MODEL": "gpt-test",
            "OPENAI_TIMEOUT_SECONDS": 12.5,
        }
    )
    adapter = OpenAIAdapter(settings=settings, client=client)

    output = adapter.generate_text(input_text="Hello", instructions="Be concise")

    assert output == "generated text"
    assert responses.create_calls[0]["model"] == "gpt-test"
    assert responses.create_calls[0]["timeout"] == 12.5


def test_generate_structured_retries_retryable_failures() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [
        build_connection_error(),
        SimpleNamespace(output_text='{"summary": "done"}'),
    ]
    client = FakeOpenAIClient(responses)
    settings = AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "OPENAI_MAX_RETRIES": 2,
        }
    )
    adapter = OpenAIAdapter(settings=settings, client=client)

    result = adapter.generate_structured(input_text="Hello", text_format=StructuredResult)

    assert result.summary == "done"
    assert len(responses.create_calls) == 2


def test_generate_structured_forwards_timeout_and_schema_type() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [SimpleNamespace(output_text='{"summary": "done"}')]
    settings = AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "OPENAI_MODEL": "gpt-structured",
            "OPENAI_TIMEOUT_SECONDS": 9.5,
        }
    )
    adapter = OpenAIAdapter(settings=settings, client=FakeOpenAIClient(responses))

    result = adapter.generate_structured(input_text="Hello", text_format=StructuredResult)

    assert result.summary == "done"
    assert responses.create_calls[0]["model"] == "gpt-structured"
    assert responses.create_calls[0]["timeout"] == 9.5
    assert responses.create_calls[0]["text"] == {
        "format": {
            "type": "json_schema",
            "name": "StructuredResult",
            "schema": {
                "additionalProperties": False,
                "properties": {"summary": {"type": "string"}},
                "required": ["summary"],
                "type": "object",
            },
        }
    }


def test_sanitize_json_schema_adds_additional_properties_false_to_nested_objects() -> None:
    schema = OpenAIAdapter._sanitize_json_schema(NestedTitleResult.model_json_schema())

    assert isinstance(schema, dict)
    assert schema["additionalProperties"] is False
    issue_items = schema["$defs"]["NestedTitleItem"]
    assert issue_items["additionalProperties"] is False
    assert issue_items["properties"]["title"]["type"] == "string"


def test_sanitize_json_schema_drops_audit_only_source_fields() -> None:
    schema = OpenAIAdapter._sanitize_json_schema(ProvenanceResult.model_json_schema())

    assert isinstance(schema, dict)
    provenance_item = schema["$defs"]["ProvenanceItem"]
    assert "source_excerpt" not in provenance_item["properties"]
    assert "field_source_excerpts" not in provenance_item["properties"]
    assert provenance_item["required"] == ["title"]


def test_generate_structured_raises_on_invalid_json_output() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [SimpleNamespace(output_text="not-json")]
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(OpenAIResponseFormatError):
        adapter.generate_structured(input_text="Hello", text_format=StructuredResult)


def test_generate_structured_includes_validation_details_in_error_message() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [SimpleNamespace(output_text='{"other": "wrong"}')]
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(OpenAIResponseFormatError) as exc_info:
        adapter.generate_structured(input_text="Hello", text_format=StructuredResult)

    assert "Validation failed" in str(exc_info.value)
    assert "summary" in str(exc_info.value)


def test_generate_text_converts_timeout_to_typed_error() -> None:
    responses = FakeResponsesClient()
    responses.create_result = build_timeout_error()
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate(
            {
                "OPENAI_API_KEY": "test-key",
                "OPENAI_MAX_RETRIES": 0,
            }
        ),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(OpenAITimeoutAdapterError):
        adapter.generate_text(input_text="Hello")


def test_generate_text_converts_rate_limit_to_typed_error() -> None:
    responses = FakeResponsesClient()
    responses.create_result = build_rate_limit_error()
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate(
            {
                "OPENAI_API_KEY": "test-key",
                "OPENAI_MAX_RETRIES": 0,
            }
        ),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(OpenAIRateLimitAdapterError):
        adapter.generate_text(input_text="Hello")


def test_status_error_message_keeps_full_response_body() -> None:
    full_body = {"detail": "x" * 400}

    message = OpenAIAdapter._build_status_error_message(
        cast(APIStatusError, build_status_error_with_body(500, full_body))
    )

    assert str(full_body) in message
    assert "..." not in message


def test_generate_text_retries_retryable_status_errors() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [
        build_status_error(503),
        SimpleNamespace(output_text="generated text"),
    ]
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate(
            {
                "OPENAI_API_KEY": "test-key",
                "OPENAI_MAX_RETRIES": 1,
            }
        ),
        client=FakeOpenAIClient(responses),
    )

    output = adapter.generate_text(input_text="Hello")

    assert output == "generated text"
    assert len(responses.create_calls) == 2


def test_generate_text_does_not_retry_non_retryable_status_errors() -> None:
    responses = FakeResponsesClient()
    responses.create_result = build_status_error(400)
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate(
            {
                "OPENAI_API_KEY": "test-key",
                "OPENAI_MAX_RETRIES": 2,
            }
        ),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(OpenAIRequestAdapterError):
        adapter.generate_text(input_text="Hello")


def test_generate_text_includes_status_details_for_status_errors() -> None:
    responses = FakeResponsesClient()
    responses.create_result = build_status_error_with_body(
        400, {"error": "context_length_exceeded"}
    )
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate(
            {
                "OPENAI_API_KEY": "test-key",
                "OPENAI_MAX_RETRIES": 0,
            }
        ),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(
        OpenAIRequestAdapterError,
        match="status 400.*context_length_exceeded",
    ):
        adapter.generate_text(input_text="Hello")

    assert len(responses.create_calls) == 1


def test_generate_text_raises_request_error_for_empty_output() -> None:
    responses = FakeResponsesClient()
    responses.create_result = SimpleNamespace(output_text="")
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(OpenAIResponseFormatError):
        adapter.generate_text(input_text="Hello")


def test_generate_structured_rejects_wrong_output_type() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [SimpleNamespace(output_text='{"other": "wrong"}')]
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        client=FakeOpenAIClient(responses),
    )

    with pytest.raises(OpenAIResponseFormatError):
        adapter.generate_structured(input_text="Hello", text_format=StructuredResult)


def test_generate_structured_sanitizes_unsupported_schema_formats() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [SimpleNamespace(output_text='{"homepage": "https://example.com"}')]
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        client=FakeOpenAIClient(responses),
    )

    result = adapter.generate_structured(input_text="Hello", text_format=UrlStructuredResult)

    schema_payload = cast(dict[str, object], responses.create_calls[0]["text"])
    assert result.homepage is not None
    assert str(result.homepage) == "https://example.com/"
    format_payload = cast(dict[str, object], schema_payload["format"])
    schema = cast(dict[str, object], format_payload["schema"])
    assert "format" not in json.dumps(format_payload["schema"])
    assert schema["required"] == ["homepage"]


def test_generate_structured_preserves_fields_named_title_inside_properties() -> None:
    responses = FakeResponsesClient()
    responses.create_results = [
        SimpleNamespace(
            output_text='{"issues": [{"title": "Missing contact details", "severity": "high"}]}'
        )
    ]
    adapter = OpenAIAdapter(
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        client=FakeOpenAIClient(responses),
    )

    result = adapter.generate_structured(input_text="Hello", text_format=NestedTitleResult)

    schema_payload = cast(dict[str, object], responses.create_calls[0]["text"])
    format_payload = cast(dict[str, object], schema_payload["format"])
    schema = cast(dict[str, object], format_payload["schema"])
    properties = cast(dict[str, object], schema["properties"])
    issue_items = cast(dict[str, object], properties["issues"])
    issue_defs = cast(dict[str, object], issue_items["items"])
    if "$ref" in issue_defs:
        ref_name = str(issue_defs["$ref"]).rsplit("/", maxsplit=1)[-1]
        defs = cast(dict[str, object], schema["$defs"])
        issue_defs = cast(dict[str, object], defs[ref_name])
    issue_properties = cast(dict[str, object], issue_defs["properties"])

    assert result.issues[0].title == "Missing contact details"
    assert "title" in issue_properties
