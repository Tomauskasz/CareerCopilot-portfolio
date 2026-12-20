"""Tailored CV draft generation backed by local review passes."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
)
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftPackage, TailoredCVDraftResult
from ai_cv_assistant.services.errors import (
    TailoredCVDraftPromptError,
    TailoredCVDraftServiceError,
)
from ai_cv_assistant.services.language_policy import build_cv_language_instruction
from ai_cv_assistant.services.persistence_protocols import (
    ArtifactPersistenceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.services.prompt_payloads import (
    build_analysis_context_block,
    build_candidate_profile_summary_payload,
    build_generation_match_analysis_prompt_payload,
    build_parsed_document_prompt_payload,
    dump_generation_match_analysis_prompt_json,
)
from ai_cv_assistant.services.prompt_telemetry import log_prompt_telemetry
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import (
    ArtifactStoreError,
    SessionNotFoundError,
    SessionStoreError,
)
from ai_cv_assistant.storage.session_store import SessionStore

logger = logging.getLogger(__name__)


class TailoredCVDraftGeneratorProtocol(Protocol):
    """Generate structured tailored CV drafts from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[TailoredCVDraftResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> TailoredCVDraftResult:
        """Return a structured tailored CV draft for the supplied prompt."""
        ...


class TailoredCVGroundingReviewProtocol(Protocol):
    """Generate tailored CV grounding reviews from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[GroundingReviewResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> GroundingReviewResult:
        """Return a structured tailored CV grounding review."""
        ...


class TailoredCVClaimReviewProtocol(Protocol):
    """Generate tailored CV claim reviews from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationArtifactReview],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationArtifactReview:
        """Return a structured tailored CV claim review."""
        ...


class TailoredCVDraftService:
    """Generate a full tailored CV draft plus local safety reviews."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "tailored_cv.md"
    DEFAULT_GROUNDING_REVIEW_PROMPT_PATH = (
        Path(__file__).resolve().parents[1] / "prompts" / "tailored_cv_grounding_review.md"
    )
    DEFAULT_CLAIM_REVIEW_PROMPT_PATH = (
        Path(__file__).resolve().parents[1] / "prompts" / "tailored_cv_claim_review.md"
    )
    RETRY_NOTE_UNCHANGED_OUTPUT = (
        "The previous retry returned materially unchanged tailored CV content. Materially "
        "revise the implicated wording instead of repeating it or making only superficial edits."
    )

    def __init__(
        self,
        *,
        draft_generator: TailoredCVDraftGeneratorProtocol | None = None,
        grounding_review_generator: TailoredCVGroundingReviewProtocol | None = None,
        claim_review_generator: TailoredCVClaimReviewProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
        grounding_review_prompt_path: str | Path | None = None,
        claim_review_prompt_path: str | Path | None = None,
    ) -> None:
        """Initialize tailored CV generation and local review dependencies."""

        self._settings = settings or AppSettings()
        self._draft_generator = draft_generator or OpenAIAdapter(settings=self._settings)
        self._grounding_review_generator = grounding_review_generator or OpenAIAdapter(
            settings=self._settings
        )
        self._claim_review_generator = claim_review_generator or OpenAIAdapter(
            settings=self._settings
        )
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )
        self._grounding_review_prompt_path = (
            Path(grounding_review_prompt_path)
            if grounding_review_prompt_path is not None
            else self.DEFAULT_GROUNDING_REVIEW_PROMPT_PATH
        )
        self._claim_review_prompt_path = (
            Path(claim_review_prompt_path)
            if claim_review_prompt_path is not None
            else self.DEFAULT_CLAIM_REVIEW_PROMPT_PATH
        )
        self._attempt_limit = self._settings.retries + 1
        self._review_model = self._settings.grounding_review_model or self._settings.openai_model

    def generate_tailored_cv_draft(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        *,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> TailoredCVDraftPackage:
        """Generate and persist a tailored CV draft plus local safety reviews."""

        logger.info("Session %s: starting tailored CV draft generation", session_id)
        self._assert_session_exists(session_id, run_id=run_id)
        prompt_text = self._load_prompt(self._prompt_path, label="Tailored CV")
        grounding_prompt = self._load_prompt(
            self._grounding_review_prompt_path,
            label="Tailored CV grounding review",
        )
        claim_prompt = self._load_prompt(
            self._claim_review_prompt_path,
            label="Tailored CV claim review",
        )
        instructions = self._build_generation_instructions(
            prompt_text,
            parsed_document,
            job_description,
        )
        input_text = self._build_generation_input_text(
            candidate_profile,
            parsed_document,
            match_result,
            job_description,
        )
        draft_path: Path | None = None
        grounding_review_path: Path | None = None
        claim_review_path: Path | None = None

        try:
            draft, grounding_review = self._generate_reviewed_draft(
                input_text=input_text,
                instructions=instructions,
                grounding_prompt=grounding_prompt,
                initial_revision_feedback=revision_feedback,
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                match_result=match_result,
                job_description=job_description,
                session_id=session_id,
            )
            try:
                claim_review = self._run_claim_review(
                    draft=draft,
                    candidate_profile=candidate_profile,
                    parsed_document=parsed_document,
                    match_result=match_result,
                    job_description=job_description,
                    prompt_text=claim_prompt,
                )
            except (
                OpenAIAdapterError,
                OpenAIResponseFormatError,
                TailoredCVDraftServiceError,
                ValidationError,
            ) as exc:
                logger.warning(
                    "Session %s: claim review fell back to a warning-bearing summary: %s",
                    session_id,
                    exc,
                )
                claim_review = self._build_claim_review_fallback(str(exc))

            grounding_review_path = self._artifact_store.save_json_artifact(
                session_id,
                "tailored_cv_grounding_review",
                grounding_review,
                run_id=run_id,
            )
            claim_review_path = self._artifact_store.save_json_artifact(
                session_id,
                "tailored_cv_claim_review",
                claim_review,
                run_id=run_id,
            )
            draft_path = self._artifact_store.save_json_artifact(
                session_id,
                "tailored_cv_draft",
                draft,
                run_id=run_id,
            )
            return TailoredCVDraftPackage(
                draft=draft,
                grounding_review=grounding_review,
                claim_review=claim_review,
                draft_path=str(draft_path),
                grounding_review_path=str(grounding_review_path),
                claim_review_path=str(claim_review_path),
            )
        except TailoredCVDraftServiceError:
            self._cleanup_file(draft_path)
            self._cleanup_file(grounding_review_path)
            self._cleanup_file(claim_review_path)
            raise
        except (
            ArtifactStoreError,
            OpenAIAdapterError,
            ValidationError,
            SessionStoreError,
        ) as exc:
            self._cleanup_file(draft_path)
            self._cleanup_file(grounding_review_path)
            self._cleanup_file(claim_review_path)
            raise TailoredCVDraftServiceError(
                f"Failed to generate a tailored CV draft for session '{session_id}': {exc}"
            ) from exc

    def _generate_reviewed_draft(
        self,
        *,
        input_text: str,
        instructions: str,
        grounding_prompt: str,
        initial_revision_feedback: str | None,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        session_id: str,
    ) -> tuple[TailoredCVDraftResult, GroundingReviewResult]:
        revision_feedback = initial_revision_feedback
        previous_fingerprint: str | None = None

        for attempt in range(1, self._attempt_limit + 1):
            attempt_instructions = instructions
            if revision_feedback is not None:
                attempt_instructions = self._build_revision_instructions(
                    instructions,
                    revision_feedback,
                )
            try:
                draft = self._run_draft_generation(
                    input_text=input_text,
                    instructions=attempt_instructions,
                )
            except (OpenAIResponseFormatError, ValidationError) as exc:
                if attempt >= self._attempt_limit:
                    raise TailoredCVDraftServiceError(
                        f"Failed to generate a tailored CV draft for session '{session_id}' after "
                        f"{self._attempt_limit} generation attempts: {exc}"
                    ) from exc
                revision_feedback = self._build_schema_revision_feedback(str(exc))
                continue

            draft_fingerprint = draft.model_dump_json(exclude_none=True)
            try:
                self._validate_draft_mechanics(draft, parsed_document)
            except TailoredCVDraftServiceError as exc:
                if attempt >= self._attempt_limit:
                    raise TailoredCVDraftServiceError(
                        f"Failed to generate a tailored CV draft for session '{session_id}' after "
                        f"{self._attempt_limit} grounding attempts: {exc}"
                    ) from exc
                revision_feedback = self._build_mechanical_revision_feedback(
                    str(exc),
                    draft_unchanged=(draft_fingerprint == previous_fingerprint),
                )
                previous_fingerprint = draft_fingerprint
                continue

            grounding_review = self._run_grounding_review(
                draft=draft,
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                match_result=match_result,
                job_description=job_description,
                prompt_text=grounding_prompt,
            )
            if grounding_review.verdict == "pass":
                return draft, grounding_review
            if attempt >= self._attempt_limit:
                return draft, grounding_review
            revision_feedback = self._build_grounding_revision_feedback(
                grounding_review,
                draft_unchanged=(draft_fingerprint == previous_fingerprint),
            )
            previous_fingerprint = draft_fingerprint

        raise TailoredCVDraftServiceError(
            f"Failed to generate a tailored CV draft for session '{session_id}'."
        )

    @staticmethod
    def _build_claim_review_fallback(failure_message: str) -> ClaimValidationArtifactReview:
        return ClaimValidationArtifactReview(
            summary=f"Claim review could not be fully validated: {failure_message}",
            advisory_notes=["Claim review failed validation; review the draft before export."],
        )

    def _run_draft_generation(self, *, input_text: str, instructions: str) -> TailoredCVDraftResult:
        log_prompt_telemetry(
            logger=logger,
            settings=self._settings,
            operation="tailored_cv.generate",
            input_text=input_text,
            instructions=instructions,
            schema_name=TailoredCVDraftResult.__name__,
        )
        raw_result = self._draft_generator.generate_structured(
            input_text=input_text,
            text_format=TailoredCVDraftResult,
            instructions=instructions,
        )
        return self._coerce_draft_result(raw_result)

    def _run_grounding_review(
        self,
        *,
        draft: TailoredCVDraftResult,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        prompt_text: str,
    ) -> GroundingReviewResult:
        input_text = self._build_grounding_review_input_text(
            candidate_profile,
            parsed_document,
            match_result,
            job_description,
            draft,
        )
        instructions = self._build_review_instructions(
            prompt_text,
            parsed_document,
            job_description,
            schema_name="GroundingReviewResult",
        )
        log_prompt_telemetry(
            logger=logger,
            settings=self._settings,
            operation="tailored_cv.grounding_review",
            input_text=input_text,
            instructions=instructions,
            model=self._review_model,
            schema_name=GroundingReviewResult.__name__,
        )
        raw_result = self._grounding_review_generator.generate_structured(
            input_text=input_text,
            text_format=GroundingReviewResult,
            instructions=instructions,
            model=self._review_model,
        )
        return self._coerce_grounding_review(raw_result)

    def _run_claim_review(
        self,
        *,
        draft: TailoredCVDraftResult,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        prompt_text: str,
    ) -> ClaimValidationArtifactReview:
        input_text = self._build_claim_review_input_text(
            candidate_profile,
            parsed_document,
            match_result,
            job_description,
            draft,
        )
        instructions = self._build_review_instructions(
            prompt_text,
            parsed_document,
            job_description,
            schema_name="ClaimValidationArtifactReview",
        )
        log_prompt_telemetry(
            logger=logger,
            settings=self._settings,
            operation="tailored_cv.claim_review",
            input_text=input_text,
            instructions=instructions,
            model=self._review_model,
            schema_name=ClaimValidationArtifactReview.__name__,
        )
        raw_result = self._claim_review_generator.generate_structured(
            input_text=input_text,
            text_format=ClaimValidationArtifactReview,
            instructions=instructions,
            model=self._review_model,
        )
        review = self._coerce_claim_review(raw_result)
        self._validate_claim_review_anchors(review, draft)
        return review

    @staticmethod
    def _build_generation_instructions(
        prompt_text: str,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
    ) -> str:
        return (
            f"{prompt_text}\n\n"
            f"{build_cv_language_instruction(parsed_cv=parsed_document, job_description=job_description)} "
            "Generate a complete `TailoredCVDraftResult`. Preserve copied source snippets "
            "verbatim when explicitly quoted."
        )

    @staticmethod
    def _build_revision_instructions(base_instructions: str, feedback: str) -> str:
        return (
            f"{base_instructions}\n\n"
            "Revision pass: the previous draft did not satisfy the latest review feedback. "
            "Regenerate the entire TailoredCVDraftResult using the full context again, but "
            "correct the issues below. If a statement cannot be grounded, omit it, preserve "
            "the ambiguity, or state it more conservatively. Materially revise implicated "
            "wording instead of repeating it.\n"
            f"Review feedback:\n{feedback}"
        )

    @staticmethod
    def _build_review_instructions(
        prompt_text: str,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        *,
        schema_name: str,
    ) -> str:
        return (
            f"{prompt_text}\n\n"
            f"{build_cv_language_instruction(parsed_cv=parsed_document, job_description=job_description)} "
            f"Return a schema-compliant `{schema_name}`. Keep quoted generated text and evidence verbatim."
        )

    @staticmethod
    def _build_generation_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> str:
        return (
            "Generate a grounded full tailored CV draft from the following analysis context.\n\n"
            f"{build_analysis_context_block(candidate_profile, parsed_document, job_description)}\n\n"
            "MatchAnalysisResult JSON:\n"
            f"{dump_generation_match_analysis_prompt_json(match_result)}"
        )

    @staticmethod
    def _build_grounding_review_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        draft: TailoredCVDraftResult,
    ) -> str:
        context = {
            "candidate_profile": build_candidate_profile_summary_payload(candidate_profile),
            "parsed_cv": build_parsed_document_prompt_payload(parsed_document),
            "parsed_job_description": (
                build_parsed_document_prompt_payload(job_description)
                if job_description is not None
                else None
            ),
            "match_analysis_result": build_generation_match_analysis_prompt_payload(match_result),
        }
        return (
            "Review the following generated tailored CV draft for grounding and factual safety.\n\n"
            f"Review context JSON:\n{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
            "Generated TailoredCVDraftResult JSON:\n"
            f"{draft.model_dump_json(exclude_none=True)}"
        )

    @staticmethod
    def _build_claim_review_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        draft: TailoredCVDraftResult,
    ) -> str:
        payload = {
            "candidate_evidence": {
                "candidate_profile": build_candidate_profile_summary_payload(candidate_profile),
                "candidate_profile_note": "summary context only; parsed CV is authoritative evidence",
                "parsed_cv": build_parsed_document_prompt_payload(parsed_document),
            },
            "target_role_context": {
                "parsed_job_description": (
                    build_parsed_document_prompt_payload(job_description)
                    if job_description is not None
                    else None
                ),
                "match_analysis_result": build_generation_match_analysis_prompt_payload(
                    match_result
                ),
            },
            "generated_tailored_cv": {
                "content_intent": "assertive candidate-facing full CV draft",
                "tailored_cv_draft": draft.model_dump(mode="json", exclude_none=True),
            },
        }
        return (
            "Validate the following tailored CV draft against candidate evidence. Every "
            "unsupported finding must be anchored to generated text present in the draft.\n\n"
            f"Validation payload JSON:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
        )

    @classmethod
    def _build_schema_revision_feedback(cls, failure_message: str) -> str:
        payload = {
            "failure_type": "schema_validation",
            "failure_message": failure_message,
            "correction_principles": [
                "Return the exact TailoredCVDraftResult schema.",
                "Keep every section populated with at least one valid block.",
                "Do not move evidence into unsupported candidate claims.",
            ],
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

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
                "Keep candidate-facing factual content within explicit source evidence.",
                "Preserve ambiguity where the source does not resolve scope, depth, or timing.",
                "Prefer omission over unsupported escalation.",
            ],
            "additional_retry_notes": [cls.RETRY_NOTE_UNCHANGED_OUTPUT] if draft_unchanged else [],
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @classmethod
    def _build_grounding_revision_feedback(
        cls,
        review_result: GroundingReviewResult,
        *,
        draft_unchanged: bool,
    ) -> str:
        payload = {
            "failure_type": "grounding_review",
            "verdict": review_result.verdict,
            "summary": review_result.summary,
            "issues": [
                issue.model_dump(mode="json", exclude_none=True) for issue in review_result.issues
            ],
            "correction_principles": [
                "Treat every tailored CV line as assertive candidate-facing content unless it is clearly advisory.",
                "If support is weak, rewrite conservatively or omit the statement.",
                "Keep copied evidence and quoted snippets verbatim.",
            ],
            "additional_retry_notes": [cls.RETRY_NOTE_UNCHANGED_OUTPUT] if draft_unchanged else [],
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @staticmethod
    def _coerce_draft_result(result: object) -> TailoredCVDraftResult:
        if isinstance(result, TailoredCVDraftResult):
            return result
        if isinstance(result, BaseModel):
            return TailoredCVDraftResult.model_validate(result.model_dump(mode="python"))
        return TailoredCVDraftResult.model_validate(result)

    @staticmethod
    def _coerce_grounding_review(result: object) -> GroundingReviewResult:
        if isinstance(result, GroundingReviewResult):
            return result
        if isinstance(result, BaseModel):
            return GroundingReviewResult.model_validate(result.model_dump(mode="python"))
        return GroundingReviewResult.model_validate(result)

    @staticmethod
    def _coerce_claim_review(result: object) -> ClaimValidationArtifactReview:
        if isinstance(result, ClaimValidationArtifactReview):
            return result
        if isinstance(result, BaseModel):
            return ClaimValidationArtifactReview.model_validate(result.model_dump(mode="python"))
        return ClaimValidationArtifactReview.model_validate(result)

    @classmethod
    def _validate_draft_mechanics(
        cls,
        draft: TailoredCVDraftResult,
        parsed_document: ParsedDocument,
    ) -> None:
        source_numbers = set(cls._extract_numeric_tokens(parsed_document.raw_text))
        draft_numbers = set(cls._extract_numeric_tokens(cls._flatten_draft_text(draft)))
        if not draft_numbers.issubset(source_numbers):
            raise TailoredCVDraftServiceError(
                "Tailored CV draft introduced unsupported numeric claims."
            )

    @classmethod
    def _validate_claim_review_anchors(
        cls,
        review: ClaimValidationArtifactReview,
        draft: TailoredCVDraftResult,
    ) -> None:
        draft_text = cls._flatten_draft_text(draft)
        for finding in [*review.supported_findings, *review.unsupported_findings]:
            if finding.observed_text not in draft_text:
                raise TailoredCVDraftServiceError(
                    "Tailored CV claim review returned an unanchored finding."
                )

    @staticmethod
    def _flatten_draft_text(draft: TailoredCVDraftResult) -> str:
        parts = [draft.overview, draft.headline, *draft.usage_notes]
        for section in draft.sections:
            parts.append(section.title)
            for block in section.blocks:
                if block.heading:
                    parts.append(block.heading)
                if block.content:
                    parts.append(block.content)
                parts.extend(block.bullets)
        return "\n".join(part for part in parts if part)

    @staticmethod
    def _extract_numeric_tokens(text: str) -> list[str]:
        return re.findall(r"\b\d+(?:[.,]\d+)?%?\b", text)

    def _assert_session_exists(self, session_id: str, *, run_id: str | None) -> None:
        try:
            self._session_store.get_session(session_id, expected_active_run_id=run_id)
        except SessionNotFoundError as exc:
            raise TailoredCVDraftServiceError(
                f"Session '{session_id}' does not exist for tailored CV generation."
            ) from exc
        except SessionStoreError as exc:
            raise TailoredCVDraftServiceError(
                f"Session state could not be read for tailored CV generation '{session_id}'."
            ) from exc

    @staticmethod
    def _load_prompt(prompt_path: Path, *, label: str) -> str:
        try:
            prompt_text = prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise TailoredCVDraftPromptError(
                f"{label} prompt could not be loaded from '{prompt_path}'."
            ) from exc
        if not prompt_text:
            raise TailoredCVDraftPromptError(f"{label} prompt at '{prompt_path}' is empty.")
        return prompt_text

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial tailored CV artifact: %s", path)


__all__ = ["TailoredCVDraftService"]
