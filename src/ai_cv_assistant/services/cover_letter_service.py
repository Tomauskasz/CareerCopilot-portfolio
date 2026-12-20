"""Cover letter generation service backed by an LLM draft plus grounding review."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, cast

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import CoverLetterResult, CoverLetterTone
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.services.errors import CoverLetterPromptError, CoverLetterServiceError
from ai_cv_assistant.services.grounding_review_service import GroundingReviewService
from ai_cv_assistant.services.language_policy import build_cv_language_instruction
from ai_cv_assistant.services.persistence_protocols import (
    ArtifactPersistenceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.services.prompt_payloads import (
    build_analysis_context_block,
    dump_generation_match_analysis_prompt_json,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import (
    ArtifactStoreError,
    SessionNotFoundError,
    SessionStoreError,
)
from ai_cv_assistant.storage.session_store import SessionStore

logger = logging.getLogger(__name__)


class CoverLetterGeneratorProtocol(Protocol):
    """Generate structured cover-letter outputs from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CoverLetterResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
        """Return a structured cover-letter result for the supplied prompt."""
        ...


class GroundingReviewProtocol(Protocol):
    """Review generated cover letters for grounding defects."""

    def review_cover_letters(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        cover_letter_result: CoverLetterResult,
        job_description: ParsedDocument | None = None,
    ) -> GroundingReviewResult:
        """Return a grounding review for the generated cover letters."""
        ...


class CoverLetterService:
    """Generate grounded cover letter variants across supported tones."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "cover_letter.md"
    RETRY_NOTE_UNCHANGED_OUTPUT = (
        "The previous retry returned materially unchanged cover letter content. Materially "
        "revise the implicated wording instead of repeating it or making only superficial "
        "edits."
    )
    DEFAULT_TONES: tuple[CoverLetterTone, ...] = ("formal", "concise", "tech_focused")

    def __init__(
        self,
        cover_letter_generator: CoverLetterGeneratorProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        grounding_review_service: GroundingReviewProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        """Initialize the cover-letter service and its backing dependencies."""

        self._settings = settings or AppSettings()
        self._cover_letter_generator = cover_letter_generator or OpenAIAdapter(
            settings=self._settings,
        )
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._grounding_review_service = grounding_review_service
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )
        self._grounding_attempt_limit = self._settings.retries + 1

    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: Sequence[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        """Generate and persist 1-3 grounded cover letter variants."""

        logger.info("Session %s: starting cover letter generation", session_id)
        existing_cover_letter_path = self._get_existing_path(
            session_id,
            "cover_letter_path",
            run_id=run_id,
        )
        existing_review_path = self._get_existing_path(
            session_id,
            "cover_letter_grounding_review_path",
            run_id=run_id,
        )
        tones = self._normalize_requested_tones(requested_tones)
        prompt_text = self._load_prompt()
        instructions = self._build_generation_instructions(
            prompt_text,
            parsed_document,
            job_description,
        )
        input_text = self._build_input_text(
            candidate_profile,
            parsed_document,
            match_result,
            job_description,
            tones,
        )
        cover_letter_path: Path | None = None
        review_path: Path | None = None

        try:
            result, review_result = self._generate_reviewed_cover_letter_result(
                input_text=input_text,
                instructions=instructions,
                initial_revision_feedback=revision_feedback,
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                match_result=match_result,
                job_description=job_description,
                requested_tones=tones,
                session_id=session_id,
            )
            logger.info(
                "Session %s: cover letter grounding review finished with verdict %s",
                session_id,
                review_result.verdict,
            )

            review_path = self._artifact_store.save_json_artifact(
                session_id,
                "cover_letter_grounding_review",
                review_result,
                run_id=run_id,
            )

            cover_letter_path = self._artifact_store.save_json_artifact(
                session_id,
                "cover_letter",
                result,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {
                    "cover_letter_path": str(cover_letter_path),
                    "cover_letter_grounding_review_path": str(review_path),
                },
                expected_active_run_id=run_id,
            )
            logger.info("Session %s: cover letter artifact ready", session_id)
            return result, review_result
        except CoverLetterServiceError:
            if (
                cover_letter_path is not None
                and str(cover_letter_path) != existing_cover_letter_path
            ):
                self._cleanup_file(cover_letter_path)
            raise
        except (OpenAIAdapterError, ArtifactStoreError, SessionStoreError, ValidationError) as exc:
            if (
                cover_letter_path is not None
                and str(cover_letter_path) != existing_cover_letter_path
            ):
                self._cleanup_file(cover_letter_path)
            if review_path is not None and str(review_path) != existing_review_path:
                self._cleanup_file(review_path)
            raise CoverLetterServiceError(
                f"Failed to generate cover letters for session '{session_id}': {exc}"
            ) from exc

    def _generate_reviewed_cover_letter_result(
        self,
        *,
        input_text: str,
        instructions: str,
        initial_revision_feedback: str | None,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        requested_tones: Sequence[CoverLetterTone],
        session_id: str,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        revision_feedback = initial_revision_feedback
        previous_draft_fingerprint: str | None = None

        for attempt in range(1, self._grounding_attempt_limit + 1):
            logger.info(
                "Session %s: cover letter draft attempt %s of %s",
                session_id,
                attempt,
                self._grounding_attempt_limit,
            )
            attempt_instructions = instructions
            if revision_feedback is not None:
                attempt_instructions = self._build_revision_instructions(
                    instructions,
                    revision_feedback,
                )

            try:
                raw_result = self._cover_letter_generator.generate_structured(
                    input_text=input_text,
                    text_format=CoverLetterResult,
                    instructions=attempt_instructions,
                )
                result = self._coerce_cover_letter_result(raw_result)
            except (OpenAIResponseFormatError, ValidationError) as exc:
                if attempt >= self._grounding_attempt_limit:
                    raise CoverLetterServiceError(
                        f"Failed to generate cover letters for session '{session_id}' after "
                        f"{self._grounding_attempt_limit} generation attempts: {exc}"
                    ) from exc
                revision_feedback = self._build_schema_revision_feedback(str(exc))
                logger.info(
                    "Retrying cover letter generation for session %s after schema/parsing "
                    "failure: %s",
                    session_id,
                    exc,
                )
                continue
            draft_fingerprint = result.model_dump_json(exclude_none=True)
            logger.info("Session %s: cover letter draft generated", session_id)

            try:
                self._validate_cover_letter_mechanics(result, parsed_document, requested_tones)
            except CoverLetterServiceError as exc:
                if attempt >= self._grounding_attempt_limit:
                    raise CoverLetterServiceError(
                        f"Failed to generate cover letters for session '{session_id}' after "
                        f"{self._grounding_attempt_limit} grounding review attempts: {exc}"
                    ) from exc
                revision_feedback = self._build_mechanical_revision_feedback(
                    str(exc),
                    draft_unchanged=(draft_fingerprint == previous_draft_fingerprint),
                )
                logger.info(
                    "Retrying cover letter generation for session %s after mechanical check "
                    "failure: %s",
                    session_id,
                    exc,
                )
                previous_draft_fingerprint = draft_fingerprint
                continue

            review_result = self._get_grounding_review_service().review_cover_letters(
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                match_result=match_result,
                cover_letter_result=result,
                job_description=job_description,
            )
            if review_result.verdict == "pass":
                return result, review_result

            if attempt >= self._grounding_attempt_limit:
                return result, review_result

            revision_feedback = self._build_grounding_revision_feedback(
                review_result,
                draft_unchanged=(draft_fingerprint == previous_draft_fingerprint),
                match_result=match_result,
                repeated_failure=attempt > 1,
            )
            logger.info(
                "Session %s: cover letter requires revision after grounding verdict %s",
                session_id,
                review_result.verdict,
            )
            previous_draft_fingerprint = draft_fingerprint

        raise CoverLetterServiceError(
            f"Failed to generate cover letters for session '{session_id}'."
        )

    def _get_grounding_review_service(self) -> GroundingReviewProtocol:
        if self._grounding_review_service is None:
            self._grounding_review_service = GroundingReviewService(settings=self._settings)
        return self._grounding_review_service

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise CoverLetterPromptError(
                f"Cover letter prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise CoverLetterPromptError(f"Cover letter prompt at '{self._prompt_path}' is empty.")
        return prompt_text

    @classmethod
    def _normalize_requested_tones(
        cls,
        requested_tones: Sequence[CoverLetterTone] | None,
    ) -> tuple[CoverLetterTone, ...]:
        tones = tuple(requested_tones) if requested_tones is not None else cls.DEFAULT_TONES
        if not (1 <= len(tones) <= 3):
            raise CoverLetterServiceError("Cover letter generation requires 1-3 requested tones.")
        if len(set(tones)) != len(tones):
            raise CoverLetterServiceError("Requested cover letter tones must be unique.")
        invalid_tones = sorted({tone for tone in tones if tone not in cls.DEFAULT_TONES})
        if invalid_tones:
            raise CoverLetterServiceError(
                f"Requested cover letter tones must be supported: {', '.join(invalid_tones)}."
            )
        return cast(tuple[CoverLetterTone, ...], tones)

    @staticmethod
    def _build_revision_instructions(base_instructions: str, feedback: str) -> str:
        return (
            f"{base_instructions}\n\n"
            "Revision pass: the previous draft did not satisfy the latest review feedback. "
            "Regenerate the entire CoverLetterResult using the full context again, but correct "
            "the issues below. If a statement cannot be grounded, omit it or state it more "
            "conservatively. Preserve source ambiguity when evidence is incomplete, and "
            "keep the generated output in the parsed CV language. Materially revise any implicated wording "
            "instead of repeating it.\n"
            f"Review feedback:\n{feedback}"
        )

    @staticmethod
    def _build_generation_instructions(
        prompt_text: str,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
    ) -> str:
        return (
            f"{prompt_text}\n\n"
            f"{build_cv_language_instruction(parsed_cv=parsed_document, job_description=job_description)} "
            "Generate a grounded `CoverLetterResult` while keeping copied source snippets "
            "verbatim when explicitly quoted."
        )

    @classmethod
    def _build_mechanical_revision_feedback(
        cls,
        failure_message: str,
        *,
        draft_unchanged: bool,
    ) -> str:
        payload = {
            "failure_type": "mechanical_validation",
            "failure_message": failure_message,
            "correction_principles": [
                (
                    "Keep candidate-facing statements within explicit evidence or "
                    "conservative compressions of that evidence."
                ),
                (
                    "Preserve ambiguity about role status, scope, and readiness unless the "
                    "source resolves it explicitly."
                ),
                (
                    "Prefer omission or clearly future-oriented motivation over unsupported "
                    "escalation."
                ),
            ],
            "additional_retry_notes": (
                [cls.RETRY_NOTE_UNCHANGED_OUTPUT] if draft_unchanged else []
            ),
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @classmethod
    def _build_grounding_revision_feedback(
        cls,
        review_result: GroundingReviewResult,
        *,
        draft_unchanged: bool,
        match_result: MatchAnalysisResult,
        repeated_failure: bool,
    ) -> str:
        retry_targets = cls._build_grounding_retry_targets(
            review_result,
            repeated_failure=repeated_failure,
        )
        payload = {
            "failure_type": "grounding_review",
            "verdict": review_result.verdict,
            "summary": review_result.summary,
            "issues": [
                {
                    "field": issue.field,
                    "risk_dimension": issue.category,
                    "offending_text": issue.offending_text,
                    "correction_expectation": issue.revision_guidance
                    or "Restate the text more conservatively or omit it.",
                }
                for issue in review_result.issues
            ],
            "correction_principles": [
                (
                    "Treat key fit points and cover letter body text as assertive candidate-"
                    "facing content that requires explicit evidence or conservative "
                    "compression."
                ),
                "Keep future-oriented motivation clearly non-evidentiary.",
                "Prefer omission or preserved ambiguity over unsupported factual escalation.",
                *cls._grounding_issue_correction_principles(
                    review_result,
                    repeated_failure=repeated_failure,
                ),
            ],
            "retry_targets": retry_targets,
            "additional_retry_notes": (
                [
                    *([cls.RETRY_NOTE_UNCHANGED_OUTPUT] if draft_unchanged else []),
                    *(
                        [
                            "Repeated grounding failure: delete every flagged claim or clause instead of softening it. Only add narrower replacement wording when the parsed CV explicitly supports it."
                        ]
                        if repeated_failure
                        else []
                    ),
                ]
            ),
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @staticmethod
    def _build_schema_revision_feedback(failure_message: str) -> str:
        correction_principles = [
            (
                "Return strictly valid JSON for CoverLetterResult with exactly the requested tone "
                "set and non-empty content for every letter."
            ),
            "Do not emit extra keys outside the declared schema.",
        ]
        lower_failure_message = failure_message.lower()
        if "content" in lower_failure_message and "at least 1 character" in lower_failure_message:
            correction_principles.extend(
                [
                    "The previous draft returned an empty or whitespace-only cover letter body.",
                    (
                        "Every letter variant must contain non-empty cover letter content with "
                        "actual paragraph text."
                    ),
                ]
            )
        payload = {
            "failure_type": "schema_or_parsing",
            "failure_message": failure_message,
            "correction_principles": correction_principles,
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @classmethod
    def _grounding_issue_correction_principles(
        cls,
        review_result: GroundingReviewResult,
        *,
        repeated_failure: bool,
    ) -> list[str]:
        categories = {issue.category for issue in review_result.issues}
        has_negative_claim = cls._has_negative_claim_issue(review_result)
        has_workflow_issue = cls._has_workflow_issue(review_result)
        principles: list[str] = []
        if "unsupported_claim" in categories:
            principles.append(
                "Remove unsupported candidate-facing claims entirely unless the parsed CV states them explicitly."
            )
        if "tool_depth_inflation" in categories:
            principles.append(
                "If a tool is only briefly mentioned, restate it conservatively instead of implying deeper implementation history or ownership."
            )
        if "jd_only_workflow" in categories or "scope_inflation" in categories:
            principles.append(
                "Do not convert job-description workflows or scattered evidence into broader delivery, workflow, collaboration, or impact claims."
            )
        if has_negative_claim:
            principles.append(
                "Delete unsupported negative capability claims unless the source explicitly states that limitation; if needed, replace them with future-oriented motivation."
            )
        if has_workflow_issue:
            principles.append(
                "Delete invented workflow or process-improvement claims unless the parsed CV states them explicitly."
            )
        if repeated_failure:
            principles.append(
                "Do not soften or hedge the flagged claims on this retry. Delete them entirely unless the parsed CV explicitly supports a narrower replacement sentence."
            )
        return principles

    @classmethod
    def _has_negative_claim_issue(cls, review_result: GroundingReviewResult) -> bool:
        """Return whether any issue contains an unsupported negative capability claim."""

        return any(
            cls._is_unsupported_negative_claim(issue.offending_text)
            for issue in review_result.issues
        )

    @staticmethod
    def _has_workflow_issue(review_result: GroundingReviewResult) -> bool:
        """Return whether any issue introduces unsupported workflow language."""

        return any("workflow" in issue.offending_text.lower() for issue in review_result.issues)

    @classmethod
    def _build_grounding_retry_targets(
        cls,
        review_result: GroundingReviewResult,
        *,
        repeated_failure: bool,
    ) -> list[dict[str, str]]:
        targets: list[dict[str, str]] = []
        for issue in review_result.issues:
            targets.append(
                {
                    "field": issue.field,
                    "category": issue.category,
                    "offending_text": issue.offending_text,
                    "action": cls._retry_action_for_issue(
                        issue.category,
                        issue.offending_text,
                        repeated_failure=repeated_failure,
                    ),
                }
            )
        return targets

    @classmethod
    def _retry_action_for_issue(
        cls,
        category: str,
        offending_text: str,
        *,
        repeated_failure: bool,
    ) -> str:
        lowered_text = offending_text.lower()
        if repeated_failure:
            return (
                "Delete this flagged claim or clause entirely. Do not soften it or keep a hedged "
                "version unless the parsed CV explicitly supports a narrower replacement sentence."
            )
        if cls._is_unsupported_negative_claim(offending_text):
            return (
                "Delete this unsupported absence statement unless the source explicitly states it; "
                "if needed, replace it with future-oriented motivation instead of a factual self-assessment."
            )
        if category == "tool_depth_inflation":
            return (
                "Reduce this to the exact grounded tools and context present in the parsed CV; do "
                "not imply deeper implementation history, ownership, or broad stack depth."
            )
        if category in {"jd_only_workflow", "scope_inflation"}:
            return (
                "Remove the broader workflow, delivery, or collaboration scope and restate only the "
                "grounded adjacent evidence."
            )
        if category == "unsupported_claim" and "workflow" in lowered_text:
            return "Delete this invented workflow or process-improvement claim unless the parsed CV states it explicitly."
        if category == "unsupported_claim":
            return "Delete this unsupported claim or restate it as a clearly future-oriented motivation if the evidence is indirect."
        return "Restate this more conservatively or omit it unless the parsed CV explicitly supports it."

    @staticmethod
    def _is_unsupported_negative_claim(offending_text: str) -> bool:
        lowered_text = offending_text.lower()
        return (
            "i do not have experience" in lowered_text or "i don't have experience" in lowered_text
        )

    @staticmethod
    def _coerce_cover_letter_result(result: object) -> CoverLetterResult:
        if isinstance(result, CoverLetterResult):
            return result
        if isinstance(result, BaseModel):
            return CoverLetterResult.model_validate(result.model_dump(mode="python"))
        return CoverLetterResult.model_validate(result)

    @staticmethod
    def _build_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        requested_tones: Sequence[CoverLetterTone],
    ) -> str:
        return (
            "Generate grounded cover letter variants from the following analysis context.\n\n"
            f"{build_analysis_context_block(candidate_profile, parsed_document, job_description)}\n\n"
            "MatchAnalysisResult JSON:\n"
            f"{dump_generation_match_analysis_prompt_json(match_result)}\n\n"
            "Requested tones JSON:\n"
            f"{json.dumps(list(requested_tones), indent=2, ensure_ascii=False)}"
        )

    @classmethod
    def _validate_cover_letter_mechanics(
        cls,
        result: CoverLetterResult,
        parsed_document: ParsedDocument,
        requested_tones: Sequence[CoverLetterTone],
    ) -> None:
        result_tones = tuple(letter.tone for letter in result.letters)
        if set(result_tones) != set(requested_tones):
            raise CoverLetterServiceError(
                "Generated cover letter tones did not match the requested tone set."
            )

        source_numbers = set(cls._extract_numeric_tokens(parsed_document.raw_text))
        for letter in result.letters:
            numeric_tokens = set(cls._extract_numeric_tokens(letter.content))
            if not numeric_tokens.issubset(source_numbers):
                raise CoverLetterServiceError(
                    "Cover letter content introduced unsupported numeric claims."
                )

    @staticmethod
    def _extract_numeric_tokens(text: str) -> list[str]:
        return re.findall(r"\d+(?:[.,]\d+)?%?", text)

    def _get_existing_path(
        self,
        session_id: str,
        field_name: str,
        *,
        run_id: str | None,
    ) -> str | None:
        try:
            session = self._session_store.get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionNotFoundError as exc:
            raise CoverLetterServiceError(
                f"Session '{session_id}' does not exist for cover letter generation."
            ) from exc
        except SessionStoreError as exc:
            raise CoverLetterServiceError(
                f"Session state could not be read for cover letter generation '{session_id}'."
            ) from exc

        session_dump = getattr(session, "model_dump", None)
        if callable(session_dump):
            data = session_dump(mode="python")
            if isinstance(data, dict):
                path = data.get(field_name)
                return path if isinstance(path, str) else None

        path = getattr(session, field_name, None)
        return path if isinstance(path, str) else None

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial cover letter artifact: %s", path)


__all__ = ["CoverLetterService"]
