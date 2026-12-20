import logging

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.services.prompt_telemetry import log_prompt_telemetry


def test_log_prompt_telemetry_emits_debug_payload_when_enabled(caplog) -> None:
    settings = AppSettings.model_validate(
        {
            "PROMPT_TELEMETRY_ENABLED": True,
            "PROMPT_TOKEN_ESTIMATE_CHARS_PER_TOKEN": 4.0,
        }
    )

    with caplog.at_level(logging.DEBUG):
        log_prompt_telemetry(
            logger=logging.getLogger("ai_cv_assistant.services.test"),
            settings=settings,
            operation="test.operation",
            input_text="abcdefgh",
            instructions="abcd",
            model="gpt-test",
            schema_name="ExampleSchema",
            attempt=2,
        )

    assert "Prompt telemetry:" in caplog.text
    assert "test.operation" in caplog.text
    assert "estimated_total_tokens': 3" in caplog.text


def test_log_prompt_telemetry_is_silent_when_disabled(caplog) -> None:
    settings = AppSettings.model_validate({"PROMPT_TELEMETRY_ENABLED": False})

    with caplog.at_level(logging.DEBUG):
        log_prompt_telemetry(
            logger=logging.getLogger("ai_cv_assistant.services.test"),
            settings=settings,
            operation="test.operation",
            input_text="abcdefgh",
            instructions="abcd",
        )

    assert caplog.text == ""
