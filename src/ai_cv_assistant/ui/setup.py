"""Setup panel rendering functions for CareerCopilot UI."""

from __future__ import annotations

import html
from typing import TYPE_CHECKING, Any, Literal, cast

import streamlit as st
import streamlit.config as st_config
from streamlit.components.v1 import html as component_html
from streamlit.delta_generator import DeltaGenerator
from streamlit.elements.lib.form_utils import current_form_id

from ai_cv_assistant.schemas.cover_letter import COVER_LETTER_TONES, CoverLetterTone
from ai_cv_assistant.ui.markup import _setup_panel_markup
from ai_cv_assistant.ui.scoring import tone_label
from ai_cv_assistant.ui.styles.base import ACTION_BAND_KEY

if TYPE_CHECKING:
    from ai_cv_assistant.ui.io.files import UploadedFileProtocol
    from ai_cv_assistant.ui.state import (
        FlowConfig,
        JobDescriptionMode,
        SetupAssessment,
    )


JOB_DESCRIPTION_TEXT_KEY = "job-description-text"
JOB_DESCRIPTION_UPLOAD_KEY = "job-description-upload"
JOB_DESCRIPTION_APPLIED_TEXT_KEY = "job-description-applied-text"
JOB_DESCRIPTION_LAST_SUBMITTED_TEXT_KEY = "job-description-last-submitted-text"
JOB_DESCRIPTION_APPLY_STATUS_KEY = "job-description-apply-status"
JOB_DESCRIPTION_APPLY_MESSAGE_KEY = "job-description-apply-message"
JOB_DESCRIPTION_APPLIED_SIGNATURE_KEY = "job-description-applied-signature"
JOB_DESCRIPTION_LAST_SUBMITTED_SIGNATURE_KEY = "job-description-last-submitted-signature"
MAX_PASTED_JOB_DESCRIPTION_CHARACTERS = 5000

JobDescriptionApplyStatus = Literal["idle", "success", "error"]


def _initialize_job_description_feedback_state() -> None:
    """Seed paste-field apply state from the current session once per session."""

    current_text = st.session_state.get(JOB_DESCRIPTION_TEXT_KEY, "")
    seeded_text = current_text if isinstance(current_text, str) else ""
    st.session_state.setdefault(JOB_DESCRIPTION_APPLIED_TEXT_KEY, seeded_text)
    st.session_state.setdefault(JOB_DESCRIPTION_LAST_SUBMITTED_TEXT_KEY, seeded_text)
    seeded_signature = _job_description_signature(seeded_text)
    st.session_state.setdefault(JOB_DESCRIPTION_APPLIED_SIGNATURE_KEY, seeded_signature)
    st.session_state.setdefault(JOB_DESCRIPTION_LAST_SUBMITTED_SIGNATURE_KEY, seeded_signature)
    st.session_state.setdefault(JOB_DESCRIPTION_APPLY_STATUS_KEY, "idle")
    st.session_state.setdefault(JOB_DESCRIPTION_APPLY_MESSAGE_KEY, "")


def _job_description_signature(text: str) -> str:
    """Return a lightweight deterministic signature for pasted JD text."""

    fingerprint = 0
    for character in text:
        fingerprint = ((fingerprint * 31) + ord(character)) & 0xFFFFFFFF
    return f"{fingerprint:08x}"


def _is_pasted_job_description_dirty() -> bool:
    """Check if the pasted job description has been edited after last save.

    Returns True if the current textarea text differs from the last applied text.
    """
    current_text = st.session_state.get(JOB_DESCRIPTION_TEXT_KEY, "")
    applied_text = st.session_state.get(JOB_DESCRIPTION_APPLIED_TEXT_KEY, "")

    current_text_value = current_text if isinstance(current_text, str) else ""
    applied_text_value = applied_text if isinstance(applied_text, str) else ""

    return current_text_value != applied_text_value


def get_pasted_job_description_status(
    applied_text_override: str | None = None,
) -> tuple[str, bool]:
    """Return the effective pasted text and whether it has unsaved edits.

    In paste mode, returns the current textarea text (including unsaved edits)
    along with a dirty flag. In upload mode, returns empty string and False.

    Args:
        applied_text_override: Optional explicit applied text to compare against.
            If provided and not None, uses this instead of reading from session state.
            Use an empty string to explicitly indicate no applied text.
            Useful for testing or when the applied value is held elsewhere.

    Returns:
        Tuple of (effective_text, is_dirty)
    """
    current_text = st.session_state.get(JOB_DESCRIPTION_TEXT_KEY, "")
    if applied_text_override is not None:
        applied_text_value = applied_text_override
    else:
        applied_text = st.session_state.get(JOB_DESCRIPTION_APPLIED_TEXT_KEY, "")
        applied_text_value = applied_text if isinstance(applied_text, str) else ""

    current_text_value = current_text if isinstance(current_text, str) else ""

    is_dirty = current_text_value != applied_text_value

    return current_text_value, is_dirty


def _validate_pasted_job_description(raw_text: object) -> str:
    """Validate the pasted job description accepted by Ctrl+Enter."""

    if not isinstance(raw_text, str):
        raise TypeError("the pasted text could not be read")
    if not raw_text.strip():
        raise ValueError("Role description not saved: it's empty.")
    if len(raw_text) > MAX_PASTED_JOB_DESCRIPTION_CHARACTERS:
        raise ValueError("Role description not saved: it's over the 5000 character limit.")
    return raw_text


def _format_job_description_runtime_error(error: Exception) -> str:
    """Return a user-facing runtime error for pasted job description acceptance."""

    reason = str(error).strip().rstrip(".") or error.__class__.__name__
    return f"Role description not saved: {reason}."


def _apply_pasted_job_description() -> None:
    """Validate and persist the pasted job description when Ctrl+Enter applies it."""

    raw_text = st.session_state.get(JOB_DESCRIPTION_TEXT_KEY, "")
    submitted_text = raw_text if isinstance(raw_text, str) else ""
    st.session_state[JOB_DESCRIPTION_LAST_SUBMITTED_TEXT_KEY] = submitted_text
    st.session_state[JOB_DESCRIPTION_LAST_SUBMITTED_SIGNATURE_KEY] = _job_description_signature(
        submitted_text
    )
    try:
        accepted_text = _validate_pasted_job_description(raw_text)
    except ValueError as error:
        if isinstance(raw_text, str) and not raw_text.strip():
            st.session_state[JOB_DESCRIPTION_APPLIED_TEXT_KEY] = ""
            st.session_state[JOB_DESCRIPTION_APPLIED_SIGNATURE_KEY] = _job_description_signature("")
        st.session_state[JOB_DESCRIPTION_APPLY_STATUS_KEY] = "error"
        st.session_state[JOB_DESCRIPTION_APPLY_MESSAGE_KEY] = str(error)
        return
    except Exception as error:
        st.session_state[JOB_DESCRIPTION_APPLY_STATUS_KEY] = "error"
        st.session_state[JOB_DESCRIPTION_APPLY_MESSAGE_KEY] = _format_job_description_runtime_error(
            error
        )
        return

    st.session_state[JOB_DESCRIPTION_APPLIED_TEXT_KEY] = accepted_text
    st.session_state[JOB_DESCRIPTION_APPLIED_SIGNATURE_KEY] = _job_description_signature(
        accepted_text
    )
    st.session_state[JOB_DESCRIPTION_APPLY_STATUS_KEY] = "success"
    st.session_state[JOB_DESCRIPTION_APPLY_MESSAGE_KEY] = "Role description saved."


def _render_job_description_feedback() -> None:
    """Render the role-description feedback slot below the textarea."""

    status = cast(
        JobDescriptionApplyStatus,
        st.session_state.get(JOB_DESCRIPTION_APPLY_STATUS_KEY, "idle"),
    )
    message = str(st.session_state.get(JOB_DESCRIPTION_APPLY_MESSAGE_KEY, ""))
    if status not in {"success", "error"} or not message:
        st.markdown(
            (
                '<div class="cc-role-input-feedback" role="status" aria-live="polite" '
                'aria-atomic="true">'
                '<p class="cc-role-input-feedback__message '
                'cc-role-input-feedback__message--hint cc-role-input-feedback__message--visible">'
                '<span class="cc-role-input-feedback__hint-badge" aria-hidden="true">'
                '<span class="cc-role-input-feedback__hint-key">Ctrl</span>'
                '<span class="cc-role-input-feedback__hint-plus">+</span>'
                '<span class="cc-role-input-feedback__hint-key">Enter</span>'
                "</span>"
                '<span class="cc-role-input-feedback__hint-text">Save pasted text</span>'
                "</p>"
                "</div>"
            ),
            unsafe_allow_html=True,
        )
        return

    message_class = (
        "cc-role-input-feedback__message--success"
        if status == "success"
        else "cc-role-input-feedback__message--error"
    )
    escaped_message = html.escape(message)
    if status == "success":
        message_markup = (
            f'<p class="cc-role-input-feedback__message {message_class} '
            'cc-role-input-feedback__message--visible">'
            '<span class="cc-role-input-feedback__success-badge" aria-hidden="true">'
            '<svg viewBox="0 0 16 16" focusable="false" aria-hidden="true">'
            '<path d="M3.5 8.2 6.6 11.3 12.6 5.3" />'
            "</svg>"
            "</span>"
            '<span class="cc-role-input-feedback__content">'
            '<span class="cc-role-input-feedback__eyebrow">Saved</span>'
            f'<span class="cc-role-input-feedback__text">{escaped_message}</span>'
            "</span>"
            "</p>"
        )
    else:
        message_markup = (
            f'<p class="cc-role-input-feedback__message {message_class} '
            f'cc-role-input-feedback__message--visible">{escaped_message}</p>'
        )
    st.markdown(
        (
            '<div class="cc-role-input-feedback" role="status" aria-live="polite" '
            'aria-atomic="true">'
            f"{message_markup}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def _is_in_form_context(container: object) -> bool:
    try:
        return bool(current_form_id(cast(DeltaGenerator, container)))
    except Exception:
        return False


def _can_render_job_description_form(container: object) -> bool:
    if st_config.get_option("global.appTest"):
        return False
    return not _is_in_form_context(container)


def render_cv_upload_panel(col: DeltaGenerator, *, disabled: bool = False) -> Any:
    """Render the CV upload panel in the given column."""
    with col:
        st.markdown(
            _setup_panel_markup(
                stage_label="Step 01",
                title="CV",
                body="Upload the CV you want checked.",
            ),
            unsafe_allow_html=True,
        )
        with st.container(key="cv-upload-stack"):
            cv_uploaded = st.file_uploader(
                "Upload CV",
                type=["pdf", "docx"],
                accept_multiple_files=False,
                help="Use PDF if possible. DOCX also works.",
                key="cv-upload",
                disabled=disabled,
            )
    return cv_uploaded


def render_role_input_panel(
    col: DeltaGenerator,
    flow_config: FlowConfig,
    *,
    lock_mode_switch: bool = False,
    disabled: bool = False,
) -> tuple[JobDescriptionMode, str, UploadedFileProtocol | None]:
    """Render the role/job description input panel in the given column.

    Args:
        col: Target column that owns the rendered controls.
        flow_config: Review-flow settings that shape the copy and requirements.
        lock_mode_switch: Whether the paste/upload mode switch should be locked.
        disabled: Whether all controls in the panel should be disabled.

    Returns:
        Tuple of (job_description_mode, job_description_text, job_description_uploaded)
    """
    from ai_cv_assistant.ui.markup import _flow_role_requirement_copy

    role_copy = _flow_role_requirement_copy(flow_config)
    _initialize_job_description_feedback_state()

    with col:
        st.markdown(
            _setup_panel_markup(
                stage_label="Step 02",
                title="Job",
                body=role_copy,
            ),
            unsafe_allow_html=True,
        )
        with st.container(key="role-input-stack"):
            helper = _job_description_mode_help(flow_config)
            job_description_mode: JobDescriptionMode = st.radio(  # type: ignore[assignment]
                "Job Description Input",
                options=["paste", "upload"],
                format_func=lambda value: "Paste" if value == "paste" else "Upload",
                horizontal=True,
                help=helper,
                key="job-input-mode",
                disabled=lock_mode_switch or disabled,
            )
            can_render_form = _can_render_job_description_form(col)
            apply_attempted = _render_job_description_paste_panel(
                can_render_form=can_render_form,
                job_description_mode=job_description_mode,
                disabled=disabled,
            )
            _handle_job_description_paste_actions(
                job_description_mode=job_description_mode,
                apply_attempted=apply_attempted,
            )
            job_description_uploaded = _render_job_description_upload_panel(
                job_description_mode=job_description_mode,
                disabled=disabled,
            )

    job_description_text, job_description_uploaded = _resolve_role_input_values(
        job_description_mode=job_description_mode,
        job_description_uploaded=job_description_uploaded,
    )

    return job_description_mode, job_description_text, job_description_uploaded


def _job_description_mode_help(flow_config: FlowConfig) -> str:
    """Return the mode selector helper copy for the current review flow."""

    if not flow_config.role_context_required:
        return "Optional for ATS Audit. Add it for job-specific feedback."
    return "Paste the job description here, or upload it instead."


def _job_description_placeholder() -> str:
    """Return the shared placeholder text for pasted job descriptions."""

    return (
        "Paste the job description: responsibilities, required skills, "
        "and the key priorities for the role..."
    )


def _render_job_description_paste_panel(
    *,
    can_render_form: bool,
    job_description_mode: JobDescriptionMode,
    disabled: bool,
) -> bool:
    """Render the pasted job-description panel and return submit intent."""

    with st.container(key="job-description-paste-panel"):
        if can_render_form:
            with st.form(
                key="job-description-paste-form",
                clear_on_submit=False,
                border=False,
                enter_to_submit=True,
            ):
                st.text_area(
                    "Job Description",
                    height=148,
                    max_chars=MAX_PASTED_JOB_DESCRIPTION_CHARACTERS,
                    placeholder=_job_description_placeholder(),
                    key=JOB_DESCRIPTION_TEXT_KEY,
                    disabled=disabled or job_description_mode != "paste",
                )
                return st.form_submit_button(
                    "Save job description",
                    key="job-description-apply-button",
                    disabled=disabled or job_description_mode != "paste",
                )

        st.text_area(
            "Job Description",
            height=148,
            max_chars=MAX_PASTED_JOB_DESCRIPTION_CHARACTERS,
            placeholder=_job_description_placeholder(),
            key=JOB_DESCRIPTION_TEXT_KEY,
            disabled=disabled or job_description_mode != "paste",
        )
    return False


def _handle_job_description_paste_actions(
    *,
    job_description_mode: JobDescriptionMode,
    apply_attempted: bool,
) -> None:
    """Apply pasted job-description state and feedback for paste mode only."""

    if job_description_mode == "paste" and apply_attempted:
        _apply_pasted_job_description()
    if job_description_mode == "paste":
        _render_job_description_feedback()


def _render_job_description_upload_panel(
    *,
    job_description_mode: JobDescriptionMode,
    disabled: bool,
) -> UploadedFileProtocol | None:
    """Render the uploaded job-description panel."""

    with st.container(key="job-description-upload-panel"):
        return st.file_uploader(
            "Upload job description",
            type=["pdf", "docx"],
            accept_multiple_files=False,
            help="PDF or DOCX accepted.",
            key=JOB_DESCRIPTION_UPLOAD_KEY,
            disabled=disabled or job_description_mode != "upload",
        )


def _resolve_role_input_values(
    *,
    job_description_mode: JobDescriptionMode,
    job_description_uploaded: UploadedFileProtocol | None,
) -> tuple[str, UploadedFileProtocol | None]:
    """Return the effective pasted text or uploaded file for the selected mode."""

    if job_description_mode == "paste":
        return str(st.session_state.get(JOB_DESCRIPTION_APPLIED_TEXT_KEY, "")), None
    return "", job_description_uploaded


def render_tone_panel(
    col: DeltaGenerator,
    *,
    lock_dropdown: bool = False,
    disabled: bool = False,
) -> tuple[CoverLetterTone, ...]:
    """Render the cover letter tone/variant selector panel in the given column."""
    with col:
        st.markdown(
            _setup_panel_markup(
                stage_label="Step 03",
                title="Cover Letter Tone",
                body="Pick 1-3 tones. You will get one draft per tone.",
            ),
            unsafe_allow_html=True,
        )
        with st.container(key="tone-selector-stack"):
            if lock_dropdown:
                st.markdown(
                    '<div class="cc-tone-selector-lock-state" aria-hidden="true"></div>',
                    unsafe_allow_html=True,
                )
            if "tone-selector" not in st.session_state:
                st.session_state["tone-selector"] = ["formal"]
            selected_tones = tuple(st.session_state.get("tone-selector", ["formal"]))
            with st.popover(
                _tone_selector_summary(selected_tones),
                key="tone-selector-popover",
                width="stretch",
            ):
                requested_tones = st.pills(
                    "Draft Tones",
                    options=COVER_LETTER_TONES,
                    selection_mode="multi",
                    format_func=tone_label,
                    help="Pick 1-3 tones. One draft per tone.",
                    width="stretch",
                    label_visibility="collapsed",
                    key="tone-selector",
                )
            if not requested_tones:
                with st.container(key="tone-selector-empty-note"):
                    st.caption("Pick at least one tone.")
    return tuple(requested_tones)


def _tone_selector_summary(tones: tuple[CoverLetterTone, ...]) -> str:
    labels = [tone_label(tone) for tone in tones]
    if not labels:
        return "Draft Tones"
    if len(labels) <= 2:
        return f"Draft Tones - {', '.join(labels)}"
    return f"Draft Tones - {labels[0]}, {labels[1]} +{len(labels) - 2}"


def render_full_flow_columns() -> list[DeltaGenerator]:
    """Render the 3-column layout for full flow."""
    return st.columns((0.94, 1.14, 0.92), gap="large")


def render_narrow_flow_columns() -> list[DeltaGenerator]:
    """Render the 2-column layout for narrow/ATS-only flows."""
    return st.columns((0.96, 1.04), gap="large")


def render_action_band(
    flow_config: FlowConfig,
    assessment: SetupAssessment,
    *,
    run_in_progress: bool,
) -> bool:
    """Render the action band with readiness card and run button.

    Args:
        flow_config: Review-flow settings that drive the readiness copy.
        assessment: Current setup readiness assessment.
        run_in_progress: Whether a review run is already active.

    Returns:
        True if the run button was clicked.
    """
    from ai_cv_assistant.ui.markup import _readiness_card_markup

    with st.container(key=ACTION_BAND_KEY):
        with st.form(key="run-review-form", clear_on_submit=False, border=False):
            st.markdown(
                _readiness_card_markup(flow_config, assessment),
                unsafe_allow_html=True,
            )
            run_clicked = st.form_submit_button(
                "Start Review",
                type="primary",
                use_container_width=True,
                disabled=(not assessment.is_ready) or run_in_progress,
            )
        _inject_action_band_hooks()
    return run_clicked


def _inject_action_band_hooks() -> None:
    component_html(
        """
        <script>
        (() => {
          const doc = parent.document;
          const root = doc.querySelector('.st-key-cc-action-band');
          if (!root) return;

          // 1. Progress region scroll binding
          const button = root.querySelector('.st-key-run-review button');
          if (button && button.dataset.ccProgressScrollBound !== 'true') {
            button.dataset.ccProgressScrollBound = 'true';
            button.addEventListener('click', () => {
              button.blur();
              parent.requestAnimationFrame(() => {
                parent.requestAnimationFrame(() => {
                  const progressRegion = doc.querySelector('.st-key-cc-progress-region');
                  if (!(progressRegion instanceof HTMLElement)) {
                    return;
                  }

                  const header = doc.querySelector('#root > div:nth-child(1) > div.withScreencast > div > div > div > header > div') || doc.querySelector('header');
                  let scrollMarginTop = 20;
                  if (header instanceof HTMLElement) {
                    scrollMarginTop += header.getBoundingClientRect().height;
                  }
                  progressRegion.style.scrollMarginTop = scrollMarginTop + 'px';
                  progressRegion.scrollIntoView({ behavior: 'smooth', block: 'start' });
                });
              });
            });
          }

          // 2. CSS Animation Synchronization via Web Animations API
          if (root.dataset.ccAnimationSyncBound === 'true') return;
          root.dataset.ccAnimationSyncBound = 'true';

          const syncAnimations = () => {
            const animations = root.getAnimations({ subtree: true });
            if (animations.length === 0) return;

            // By giving all animations the exact same startTime, their infinite
            // keyframe loops are perfectly locked together, immune to element remounting.
            // Using a static 0 ms maps their timeline exactly to the document timeline origin.
            const commonTime = 0;
            animations.forEach(anim => {
              if (anim.playState !== 'idle' && anim.startTime !== commonTime) {
                try {
                  anim.startTime = commonTime;
                } catch (e) {}
              }
            });
          };

          syncAnimations(); // Initial sync

          // Observe internal DOM mutations, mostly to catch when Streamlit
          // reconstructs the <button> during a re-render.
          const observer = new MutationObserver((mutations) => {
            let shouldSync = false;
            for (const m of mutations) {
              if (m.addedNodes.length > 0 || m.type === 'attributes') {
                shouldSync = true;
                break;
              }
            }
            if (shouldSync) {
              doc.defaultView.requestAnimationFrame(syncAnimations);
            }
          });

          observer.observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'disabled'] });

        })();
        </script>
        """,
        height=0,
        width=0,
    )
