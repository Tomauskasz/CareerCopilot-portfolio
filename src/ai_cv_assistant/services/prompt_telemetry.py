"""Opt-in prompt telemetry helpers for backend services."""

from __future__ import annotations

import logging
import math

from ai_cv_assistant.config import AppSettings


def estimate_prompt_tokens(text: str, *, chars_per_token: float) -> int:
    """Estimate token count from character length using a coarse heuristic."""

    if not text:
        return 0
    return max(1, math.ceil(len(text) / chars_per_token))


def log_prompt_telemetry(
    *,
    logger: logging.Logger,
    settings: AppSettings,
    operation: str,
    input_text: str,
    instructions: str | None = None,
    model: str | None = None,
    schema_name: str | None = None,
    attempt: int | None = None,
) -> None:
    """Emit opt-in prompt size telemetry at DEBUG level."""

    if not settings.prompt_telemetry_enabled:
        return

    instructions_chars = len(instructions or "")
    input_chars = len(input_text)
    total_chars = instructions_chars + input_chars
    chars_per_token = settings.prompt_token_estimate_chars_per_token
    payload = {
        "operation": operation,
        "instructions_chars": instructions_chars,
        "input_chars": input_chars,
        "total_chars": total_chars,
        "estimated_total_tokens": estimate_prompt_tokens(
            (instructions or "") + input_text,
            chars_per_token=chars_per_token,
        ),
        "chars_per_token": chars_per_token,
    }
    if model is not None:
        payload["model"] = model
    if schema_name is not None:
        payload["schema"] = schema_name
    if attempt is not None:
        payload["attempt"] = attempt

    logging.getLogger().debug("Prompt telemetry: %s", payload)


__all__ = ["estimate_prompt_tokens", "log_prompt_telemetry"]
