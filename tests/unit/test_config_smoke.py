from pathlib import Path

from ai_cv_assistant.config import AppSettings


def test_app_settings_defaults(monkeypatch) -> None:
    monkeypatch.setitem(AppSettings.model_config, "env_file", None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("OPENAI_MAX_RETRIES", raising=False)
    monkeypatch.delenv("RETRIES", raising=False)
    monkeypatch.delenv("GROUNDING_REVIEW_MODEL", raising=False)
    monkeypatch.delenv("PROMPT_TELEMETRY_ENABLED", raising=False)
    monkeypatch.delenv("PROMPT_TOKEN_ESTIMATE_CHARS_PER_TOKEN", raising=False)
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)

    settings = AppSettings()

    assert settings.openai_api_key is None
    assert settings.openai_model == "gpt-4.1-mini"
    assert settings.openai_timeout_seconds == 30.0
    assert settings.openai_max_retries == 2
    assert settings.retries == 1
    assert settings.grounding_review_model is None
    assert settings.prompt_telemetry_enabled is False
    assert settings.prompt_token_estimate_chars_per_token == 4.0
    assert settings.data_dir == Path("data")
    assert settings.log_level == "INFO"
    assert settings.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"


def test_app_settings_reads_environment(monkeypatch) -> None:
    monkeypatch.setitem(AppSettings.model_config, "env_file", None)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-test")
    monkeypatch.setenv("OPENAI_TIMEOUT_SECONDS", "12.5")
    monkeypatch.setenv("OPENAI_MAX_RETRIES", "4")
    monkeypatch.setenv("RETRIES", "3")
    monkeypatch.setenv("GROUNDING_REVIEW_MODEL", "gpt-review")
    monkeypatch.setenv("PROMPT_TELEMETRY_ENABLED", "true")
    monkeypatch.setenv("PROMPT_TOKEN_ESTIMATE_CHARS_PER_TOKEN", "3.5")
    monkeypatch.setenv("DATA_DIR", "./custom-data")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("EMBEDDING_MODEL", "custom/embed")

    settings = AppSettings()

    assert settings.openai_api_key == "test-key"
    assert settings.openai_model == "gpt-test"
    assert settings.openai_timeout_seconds == 12.5
    assert settings.openai_max_retries == 4
    assert settings.retries == 3
    assert settings.grounding_review_model == "gpt-review"
    assert settings.prompt_telemetry_enabled is True
    assert settings.prompt_token_estimate_chars_per_token == 3.5
    assert settings.data_dir == Path("custom-data")
    assert settings.log_level == "DEBUG"
    assert settings.embedding_model == "custom/embed"
