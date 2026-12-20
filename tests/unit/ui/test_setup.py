from __future__ import annotations

from dataclasses import dataclass
from typing import cast
from unittest.mock import ANY

import pytest
from streamlit.delta_generator import DeltaGenerator

from ai_cv_assistant.ui import setup as setup_ui
from ai_cv_assistant.ui.state import FlowConfig


@dataclass
class DummyUpload:
    name: str = "role.pdf"

    def getbuffer(self) -> memoryview:
        return memoryview(b"role")


class DummyContext:
    def __enter__(self) -> DummyContext:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None


@pytest.fixture
def job_description_session_state(
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, object]:
    session_state: dict[str, object] = {
        setup_ui.JOB_DESCRIPTION_TEXT_KEY: "Applied text",
        setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY: "Applied text",
        setup_ui.JOB_DESCRIPTION_LAST_SUBMITTED_TEXT_KEY: "Applied text",
        setup_ui.JOB_DESCRIPTION_APPLY_STATUS_KEY: "idle",
        setup_ui.JOB_DESCRIPTION_APPLY_MESSAGE_KEY: "",
    }
    monkeypatch.setattr(setup_ui.st, "session_state", session_state, raising=False)
    return session_state


@pytest.fixture
def flow_config() -> FlowConfig:
    return FlowConfig(
        label="Full Review",
        description="desc",
        deliverables=("ATS",),
        role_context_required=True,
        setup_note="note",
    )


def test_render_role_input_panel_keeps_both_inputs_mounted_for_paste_mode(
    monkeypatch: pytest.MonkeyPatch,
    flow_config: FlowConfig,
    job_description_session_state: dict[str, object],
) -> None:
    text_area_calls: list[dict[str, object]] = []
    uploader_calls: list[dict[str, object]] = []
    markdown_calls: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.markdown",
        lambda body, *args, **kwargs: markdown_calls.append(body),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.container", lambda *args, **kwargs: DummyContext()
    )
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.form", lambda *args, **kwargs: DummyContext())
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.radio", lambda *args, **kwargs: "paste")
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form_submit_button",
        lambda *args, **kwargs: False,
    )

    def fake_text_area(*args: object, **kwargs: object) -> str:
        text_area_calls.append(dict(kwargs))
        return "draft jd"

    def fake_file_uploader(*args: object, **kwargs: object) -> DummyUpload | None:
        uploader_calls.append(dict(kwargs))
        return DummyUpload()

    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.text_area", fake_text_area)
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.file_uploader", fake_file_uploader)

    mode, text, uploaded = setup_ui.render_role_input_panel(
        cast(DeltaGenerator, DummyContext()),
        flow_config,
    )

    assert mode == "paste"
    assert text == "Applied text"
    assert uploaded is None
    assert text_area_calls == [
        {
            "height": 148,
            "max_chars": setup_ui.MAX_PASTED_JOB_DESCRIPTION_CHARACTERS,
            "placeholder": ANY,
            "key": "job-description-text",
            "disabled": False,
        }
    ]
    assert uploader_calls == [
        {
            "type": ["pdf", "docx"],
            "accept_multiple_files": False,
            "help": "PDF or DOCX accepted.",
            "key": "job-description-upload",
            "disabled": True,
        }
    ]
    assert any("cc-role-input-feedback__hint-badge" in call for call in markdown_calls)
    assert any(
        'cc-role-input-feedback__hint-text">Save pasted text<' in call for call in markdown_calls
    )


def test_render_role_input_panel_keeps_both_inputs_mounted_for_upload_mode(
    monkeypatch: pytest.MonkeyPatch,
    flow_config: FlowConfig,
    job_description_session_state: dict[str, object],
) -> None:
    text_area_calls: list[dict[str, object]] = []
    uploader_calls: list[dict[str, object]] = []
    markdown_calls: list[str] = []
    uploaded_file = DummyUpload()

    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.markdown",
        lambda body, *args, **kwargs: markdown_calls.append(body),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.container", lambda *args, **kwargs: DummyContext()
    )
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.form", lambda *args, **kwargs: DummyContext())
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.radio", lambda *args, **kwargs: "upload")
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form_submit_button",
        lambda *args, **kwargs: False,
    )

    def fake_text_area(*args: object, **kwargs: object) -> str:
        text_area_calls.append(dict(kwargs))
        return "pasted jd"

    def fake_file_uploader(*args: object, **kwargs: object) -> DummyUpload | None:
        uploader_calls.append(dict(kwargs))
        return uploaded_file

    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.text_area", fake_text_area)
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.file_uploader", fake_file_uploader)

    mode, text, uploaded = setup_ui.render_role_input_panel(
        cast(DeltaGenerator, DummyContext()),
        flow_config,
    )

    assert mode == "upload"
    assert text == ""
    assert uploaded is uploaded_file
    assert text_area_calls == [
        {
            "height": 148,
            "max_chars": setup_ui.MAX_PASTED_JOB_DESCRIPTION_CHARACTERS,
            "placeholder": ANY,
            "key": "job-description-text",
            "disabled": True,
        }
    ]
    assert uploader_calls == [
        {
            "type": ["pdf", "docx"],
            "accept_multiple_files": False,
            "help": "PDF or DOCX accepted.",
            "key": "job-description-upload",
            "disabled": False,
        }
    ]
    assert not any("cc-role-input-feedback" in call for call in markdown_calls)


def test_render_cv_upload_panel_can_disable_uploader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    uploader_calls: list[dict[str, object]] = []

    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.file_uploader",
        lambda *args, **kwargs: uploader_calls.append(dict(kwargs)),
    )

    setup_ui.render_cv_upload_panel(cast(DeltaGenerator, DummyContext()), disabled=True)

    assert uploader_calls == [
        {
            "type": ["pdf", "docx"],
            "accept_multiple_files": False,
            "help": "Use PDF if possible. DOCX also works.",
            "key": "cv-upload",
            "disabled": True,
        }
    ]


def test_render_role_input_panel_disables_entire_setup_surface(
    monkeypatch: pytest.MonkeyPatch,
    flow_config: FlowConfig,
    job_description_session_state: dict[str, object],
) -> None:
    text_area_calls: list[dict[str, object]] = []
    uploader_calls: list[dict[str, object]] = []
    radio_calls: list[dict[str, object]] = []

    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.container", lambda *args, **kwargs: DummyContext()
    )
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.form", lambda *args, **kwargs: DummyContext())

    def fake_radio(*args: object, **kwargs: object) -> str:
        radio_calls.append(dict(kwargs))
        return "paste"

    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.radio", fake_radio)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form_submit_button",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.text_area",
        lambda *args, **kwargs: text_area_calls.append(dict(kwargs)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.file_uploader",
        lambda *args, **kwargs: uploader_calls.append(dict(kwargs)),
    )

    setup_ui.render_role_input_panel(
        cast(DeltaGenerator, DummyContext()),
        flow_config,
        lock_mode_switch=True,
        disabled=True,
    )

    assert radio_calls == [
        {
            "options": ["paste", "upload"],
            "format_func": ANY,
            "horizontal": True,
            "help": ANY,
            "key": "job-input-mode",
            "disabled": True,
        }
    ]
    assert text_area_calls[0]["disabled"] is True
    assert uploader_calls[0]["disabled"] is True


def test_render_role_input_panel_applies_only_on_form_submit(
    monkeypatch: pytest.MonkeyPatch,
    flow_config: FlowConfig,
    job_description_session_state: dict[str, object],
) -> None:
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.container", lambda *args, **kwargs: DummyContext()
    )
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.form", lambda *args, **kwargs: DummyContext())
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.radio", lambda *args, **kwargs: "paste")
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.text_area", lambda *args, **kwargs: "ignored")
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.file_uploader",
        lambda *args, **kwargs: None,
    )

    apply_calls: list[str] = []
    monkeypatch.setattr(
        setup_ui,
        "_apply_pasted_job_description",
        lambda: apply_calls.append("applied"),
    )

    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form_submit_button",
        lambda *args, **kwargs: False,
    )
    setup_ui.render_role_input_panel(cast(DeltaGenerator, DummyContext()), flow_config)
    assert apply_calls == []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form_submit_button",
        lambda *args, **kwargs: True,
    )
    setup_ui.render_role_input_panel(cast(DeltaGenerator, DummyContext()), flow_config)
    assert apply_calls == ["applied"]


def test_apply_pasted_job_description_sets_success_message(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Backend data analyst role"

    setup_ui._apply_pasted_job_description()

    assert (
        job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_MESSAGE_KEY]
        == "Role description saved."
    )
    assert job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_STATUS_KEY] == "success"
    assert (
        job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY]
        == "Backend data analyst role"
    )


def test_render_job_description_feedback_success_uses_compact_saved_badge(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    markdown_calls: list[str] = []
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_STATUS_KEY] = "success"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_MESSAGE_KEY] = (
        "Role description saved."
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.markdown",
        lambda body, *args, **kwargs: markdown_calls.append(body),
    )

    setup_ui._render_job_description_feedback()

    assert len(markdown_calls) == 1
    assert 'role="status"' in markdown_calls[0]
    assert "cc-role-input-feedback__success-badge" in markdown_calls[0]
    assert 'cc-role-input-feedback__eyebrow">Saved<' in markdown_calls[0]
    assert 'cc-role-input-feedback__text">Role description saved.<' in markdown_calls[0]


def test_render_job_description_feedback_idle_uses_compact_shortcut_hint(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    markdown_calls: list[str] = []
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_STATUS_KEY] = "idle"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_MESSAGE_KEY] = ""
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.markdown",
        lambda body, *args, **kwargs: markdown_calls.append(body),
    )

    setup_ui._render_job_description_feedback()

    assert len(markdown_calls) == 1
    assert "cc-role-input-feedback__hint-badge" in markdown_calls[0]
    assert 'cc-role-input-feedback__hint-key">Ctrl<' in markdown_calls[0]
    assert 'cc-role-input-feedback__hint-key">Enter<' in markdown_calls[0]
    assert 'cc-role-input-feedback__hint-text">Save pasted text<' in markdown_calls[0]


def test_apply_pasted_job_description_rejects_blank_input(
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "   "

    setup_ui._apply_pasted_job_description()

    assert job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_STATUS_KEY] == "error"
    assert (
        job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_MESSAGE_KEY]
        == "Role description not saved: it's empty."
    )
    assert job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] == ""
    assert (
        job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_SIGNATURE_KEY] == "00000000"
    )


def test_apply_pasted_job_description_rejects_over_limit(
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "A" * 5001

    setup_ui._apply_pasted_job_description()

    assert job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_STATUS_KEY] == "error"
    assert (
        job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_MESSAGE_KEY]
        == "Role description not saved: it's over the 5000 character limit."
    )


def test_apply_pasted_job_description_reports_runtime_error(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Role"
    monkeypatch.setattr(
        setup_ui,
        "_validate_pasted_job_description",
        lambda raw_text: (_ for _ in ()).throw(RuntimeError("service offline")),
    )

    setup_ui._apply_pasted_job_description()

    assert job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_STATUS_KEY] == "error"
    assert (
        job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLY_MESSAGE_KEY]
        == "Role description not saved: service offline."
    )


def test_run_button_action_band_hook_does_not_trigger_scroll_script(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rendered_scripts: list[str] = []

    monkeypatch.setattr(
        setup_ui,
        "component_html",
        lambda body, **kwargs: rendered_scripts.append(str(body)),
    )

    setup_ui._inject_action_band_hooks()

    assert len(rendered_scripts) == 1
    assert "button.blur()" in rendered_scripts[0]
    assert ".st-key-cc-progress-region" in rendered_scripts[0]
    assert "requestAnimationFrame" in rendered_scripts[0]
    assert "scrollIntoView" in rendered_scripts[0]
    assert "setInterval" not in rendered_scripts[0]
    assert "MutationObserver" in rendered_scripts[0]
    assert "getAnimations" in rendered_scripts[0]


def test_is_pasted_job_description_dirty_returns_false_when_unchanged(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Same text"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] = "Same text"

    result = setup_ui._is_pasted_job_description_dirty()

    assert result is False


def test_is_pasted_job_description_dirty_returns_true_when_edited(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Edited text"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] = "Original text"

    result = setup_ui._is_pasted_job_description_dirty()

    assert result is True


def test_is_pasted_job_description_dirty_handles_non_string_values(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = 123
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] = "Original"

    result = setup_ui._is_pasted_job_description_dirty()

    assert result is True


def test_get_pasted_job_description_status_returns_text_and_dirty_flag(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Current textarea"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] = "Saved text"

    text, is_dirty = setup_ui.get_pasted_job_description_status()

    assert text == "Current textarea"
    assert is_dirty is True


def test_get_pasted_job_description_status_returns_not_dirty_when_matching(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Saved text"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] = "Saved text"

    text, is_dirty = setup_ui.get_pasted_job_description_status()

    assert text == "Saved text"
    assert is_dirty is False


def test_resolve_role_input_values_ignores_dirty_text_uses_applied(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Unsaved edits"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] = "Saved JD"

    text, uploaded = setup_ui._resolve_role_input_values(
        job_description_mode="paste",
        job_description_uploaded=None,
    )

    assert text == "Saved JD"
    assert uploaded is None


def test_resolve_role_input_values_upload_mode_ignores_paste(
    monkeypatch: pytest.MonkeyPatch,
    job_description_session_state: dict[str, object],
) -> None:
    job_description_session_state[setup_ui.JOB_DESCRIPTION_TEXT_KEY] = "Ignored text"
    job_description_session_state[setup_ui.JOB_DESCRIPTION_APPLIED_TEXT_KEY] = "Also ignored"

    uploaded_file = DummyUpload()
    text, uploaded = setup_ui._resolve_role_input_values(
        job_description_mode="upload",
        job_description_uploaded=uploaded_file,
    )

    assert text == ""
    assert uploaded is uploaded_file
