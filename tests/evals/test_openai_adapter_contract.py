from __future__ import annotations

import os

import pytest
from pydantic import BaseModel, HttpUrl

from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings

pytestmark = pytest.mark.live_eval

_LIVE_EVAL_ENABLED = bool(AppSettings().openai_api_key) and os.getenv("RUN_LIVE_EVALS") == "1"

if not _LIVE_EVAL_ENABLED:
    pytest.skip("Live evals require OPENAI_API_KEY and RUN_LIVE_EVALS=1.", allow_module_level=True)


class AdapterContractIssue(BaseModel):
    title: str
    severity: str


class AdapterContractResult(BaseModel):
    homepage: HttpUrl | None
    issues: list[AdapterContractIssue]


def test_openai_adapter_generate_structured_honors_live_json_schema_contract() -> None:
    adapter = OpenAIAdapter(settings=AppSettings())

    result = adapter.generate_structured(
        input_text=(
            "Return JSON with homepage set to https://example.com and issues set to a one-item "
            "list containing an object with title 'Contract preserved' and severity 'low'."
        ),
        text_format=AdapterContractResult,
        instructions=(
            "Return only the requested JSON values. Include every field explicitly and keep the "
            "nested property name 'title' unchanged."
        ),
        temperature=0,
        max_output_tokens=150,
    )

    assert str(result.homepage) == "https://example.com/"
    assert len(result.issues) == 1
    assert result.issues[0].title == "Contract preserved"
    assert result.issues[0].severity == "low"
