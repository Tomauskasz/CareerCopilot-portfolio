"""ATS audit service backed by a structured LLM prompt."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.services.errors import ATSAuditPromptError, ATSAuditServiceError
from ai_cv_assistant.services.language_policy import build_cv_language_instruction
from ai_cv_assistant.services.persistence_protocols import (
    ArtifactPersistenceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.services.prompt_payloads import (
    build_analysis_context_block,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import (
    ArtifactStoreError,
    SessionNotFoundError,
    SessionStoreError,
)
from ai_cv_assistant.storage.session_store import SessionStore

logger = logging.getLogger(__name__)


class AuditGeneratorProtocol(Protocol):
    """Generate structured ATS audit outputs from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ATSAuditResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ATSAuditResult:
        """Return a structured ATS audit result for the supplied prompt."""
        ...


class ATSAuditService:
    """Generate a rubric-based ATS audit from parsed CV context."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "ats_audit.md"

    def __init__(
        self,
        audit_generator: AuditGeneratorProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        """Initialize the ATS audit service and its storage dependencies."""

        self._settings = settings or AppSettings()
        self._audit_generator = audit_generator or OpenAIAdapter(settings=self._settings)
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )

    def run_ats_audit(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        run_id: str | None = None,
    ) -> ATSAuditResult:
        """Generate and persist an ATS audit result for the given session."""

        logger.info("Session %s: running ATS audit", session_id)
        existing_audit_path = self._get_existing_audit_path(session_id, run_id=run_id)
        instructions = self._build_instructions(
            self._load_prompt(), parsed_document, job_description
        )
        input_text = self._build_input_text(candidate_profile, parsed_document, job_description)
        artifact_path: Path | None = None

        try:
            logger.info("Session %s: generating ATS audit with LLM", session_id)
            raw_result = self._audit_generator.generate_structured(
                input_text=input_text,
                text_format=ATSAuditResult,
                instructions=instructions,
            )
            audit_result = self._apply_overall_score_cap(self._coerce_audit_result(raw_result))

            logger.info("Session %s: saving ATS audit artifact", session_id)
            artifact_path = self._artifact_store.save_json_artifact(
                session_id,
                "ats_audit",
                audit_result,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {"ats_audit_path": str(artifact_path)},
                expected_active_run_id=run_id,
            )
            logger.info("Session %s: ATS audit ready", session_id)
            return audit_result
        except (OpenAIAdapterError, ArtifactStoreError, SessionStoreError, ValidationError) as exc:
            if artifact_path is not None and str(artifact_path) != existing_audit_path:
                self._cleanup_file(artifact_path)
            raise ATSAuditServiceError(
                f"Failed to generate an ATS audit for session '{session_id}'."
            ) from exc

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ATSAuditPromptError(
                f"ATS audit prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise ATSAuditPromptError(f"ATS audit prompt at '{self._prompt_path}' is empty.")
        return prompt_text

    @staticmethod
    def _build_instructions(
        prompt_text: str,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
    ) -> str:
        return (
            f"{prompt_text}\n\n"
            f"{build_cv_language_instruction(parsed_cv=parsed_document, job_description=job_description)} "
            "Generate an `ATSAuditResult`. Keep quoted source terms verbatim when needed and "
            "return only the target schema."
        )

    @staticmethod
    def _coerce_audit_result(result: object) -> ATSAuditResult:
        if isinstance(result, ATSAuditResult):
            return result
        if isinstance(result, BaseModel):
            return ATSAuditResult.model_validate(result.model_dump(mode="python"))
        return ATSAuditResult.model_validate(result)

    @staticmethod
    def _apply_overall_score_cap(result: ATSAuditResult) -> ATSAuditResult:
        high_issues, medium_issues, low_issues = ATSAuditService._issue_severity_counts(result)
        missing_keyword_count = len(result.missing_keywords)

        cap = min(
            ATSAuditService._issue_based_cap(high_issues, medium_issues),
            ATSAuditService._component_score_cap(result.section_clarity_score, 60, 70, 80),
            ATSAuditService._component_score_cap(result.parseability_score, 60, 70, 80),
            ATSAuditService._component_score_cap(result.experience_specificity_score, 55, 65, 75),
            ATSAuditService._keyword_score_cap(
                result.keyword_coverage_score, missing_keyword_count
            ),
            ATSAuditService._format_risk_cap(result.format_risk_score),
        )

        if ATSAuditService._blocks_90_plus(
            result,
            medium_issues=medium_issues,
            low_issues=low_issues,
            missing_keyword_count=missing_keyword_count,
        ):
            cap = min(cap, 89)

        if ATSAuditService._blocks_95_plus(
            result,
            low_issues=low_issues,
            missing_keyword_count=missing_keyword_count,
        ):
            cap = min(cap, 94)

        if result.overall_ats_score <= cap:
            return result
        return result.model_copy(update={"overall_ats_score": cap})

    @staticmethod
    def _issue_severity_counts(result: ATSAuditResult) -> tuple[int, int, int]:
        """Return counts of high, medium, and low ATS issues."""

        return (
            sum(1 for issue in result.issues if issue.severity == "high"),
            sum(1 for issue in result.issues if issue.severity == "medium"),
            sum(1 for issue in result.issues if issue.severity == "low"),
        )

    @staticmethod
    def _issue_based_cap(high_issues: int, medium_issues: int) -> int:
        """Return the issue-driven upper score cap before component caps apply."""

        if high_issues >= 2:
            return 59
        if high_issues == 1:
            return 79
        if medium_issues >= 3:
            return 69
        if medium_issues >= 2:
            return 79
        return 100

    @staticmethod
    def _blocks_90_plus(
        result: ATSAuditResult,
        *,
        medium_issues: int,
        low_issues: int,
        missing_keyword_count: int,
    ) -> bool:
        """Return whether the audit should be capped below 90."""

        return any(
            [
                result.section_clarity_score < 86,
                result.keyword_coverage_score < 85,
                result.parseability_score < 88,
                result.experience_specificity_score < 82,
                result.format_risk_score > 24,
                medium_issues > 0,
                low_issues > 1,
                missing_keyword_count >= 2,
            ]
        )

    @staticmethod
    def _blocks_95_plus(
        result: ATSAuditResult,
        *,
        low_issues: int,
        missing_keyword_count: int,
    ) -> bool:
        """Return whether the audit should be capped below 95."""

        return any(
            [
                result.section_clarity_score < 92,
                result.keyword_coverage_score < 88,
                result.parseability_score < 92,
                result.experience_specificity_score < 88,
                result.format_risk_score > 15,
                low_issues > 0,
                missing_keyword_count >= 1,
            ]
        )

    @staticmethod
    def _component_score_cap(
        score: int, low_cutoff: int, mid_cutoff: int, upper_cutoff: int
    ) -> int:
        if score < low_cutoff:
            return 59
        if score < mid_cutoff:
            return 69
        if score < upper_cutoff:
            return 79
        return 100

    @staticmethod
    def _keyword_score_cap(score: int, missing_keyword_count: int) -> int:
        if score < 55 or missing_keyword_count >= 10:
            return 59
        if score < 65 or missing_keyword_count >= 7:
            return 69
        if score < 75 or missing_keyword_count >= 5:
            return 79
        return 100

    @staticmethod
    def _format_risk_cap(score: int) -> int:
        if score >= 70:
            return 59
        if score >= 55:
            return 69
        if score >= 40:
            return 79
        return 100

    @staticmethod
    def _build_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
    ) -> str:
        return (
            "Generate an ATS audit result from the following structured analysis context.\n\n"
            f"{build_analysis_context_block(candidate_profile, parsed_document, job_description)}"
        )

    def _get_existing_audit_path(self, session_id: str, *, run_id: str | None) -> str | None:
        try:
            session = self._session_store.get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionNotFoundError as exc:
            raise ATSAuditServiceError(
                f"Session '{session_id}' does not exist for ATS audit generation."
            ) from exc
        except SessionStoreError as exc:
            raise ATSAuditServiceError(
                f"Session state could not be read for ATS audit generation '{session_id}'."
            ) from exc

        session_dump = getattr(session, "model_dump", None)
        if callable(session_dump):
            data = session_dump(mode="python")
            if isinstance(data, dict):
                path = data.get("ats_audit_path")
                return path if isinstance(path, str) else None

        path = getattr(session, "ats_audit_path", None)
        return path if isinstance(path, str) else None

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial ATS audit artifact: %s", path)


__all__ = ["ATSAuditService"]
