"""Claim validation service for generated cover letter outputs."""

from __future__ import annotations

import json
import logging
import unicodedata
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
)
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.interview import InterviewPrepResult, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewritePlanItem
from ai_cv_assistant.services.errors import (
    ClaimValidationArtifactReviewError,
    ClaimValidationPromptError,
    ClaimValidationServiceError,
)
from ai_cv_assistant.services.language_policy import build_cv_language_instruction
from ai_cv_assistant.services.persistence_protocols import (
    ArtifactPersistenceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.services.prompt_payloads import (
    build_ats_audit_prompt_payload,
    build_candidate_profile_summary_payload,
    build_match_analysis_prompt_payload,
    build_parsed_document_prompt_payload,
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


class ClaimValidationGeneratorProtocol(Protocol):
    """Generate structured claim-validation outputs from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationResult:
        """Return a structured claim-validation result for the supplied prompt."""
        ...


class ClaimValidationService:
    """Validate generated authoring outputs against known candidate facts."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "claim_validation.md"

    def __init__(
        self,
        claim_validator: ClaimValidationGeneratorProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        """Initialize the claim-validation service and its storage dependencies."""

        self._settings = settings or AppSettings()
        self._claim_validator = claim_validator or OpenAIAdapter(settings=self._settings)
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )

    def validate_claims(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        ats_audit_result: ATSAuditResult | None = None,
        match_analysis_result: MatchAnalysisResult | None = None,
        cover_letter_result: CoverLetterResult | None = None,
        cv_rewrite_result: CVRewriteResult | None = None,
        interview_prep_result: InterviewPrepResult | None = None,
        run_id: str | None = None,
    ) -> ClaimValidationResult:
        """Validate generated claims and persist the result."""

        logger.info("Session %s: running final claim validation", session_id)
        existing_validation_path = self._get_existing_validation_path(session_id, run_id=run_id)
        instructions = self._build_instructions(
            self._load_prompt(),
            parsed_document,
            job_description,
        )
        input_text = self._build_input_text(
            candidate_profile,
            parsed_document,
            job_description,
            ats_audit_result,
            match_analysis_result,
            cover_letter_result,
            cv_rewrite_result,
            interview_prep_result,
        )
        artifact_path: Path | None = None

        try:
            logger.info("Session %s: validating generated claims with LLM", session_id)
            log_prompt_telemetry(
                logger=logger,
                settings=self._settings,
                operation="claim_validation.validate_claims",
                input_text=input_text,
                instructions=instructions,
                schema_name=ClaimValidationResult.__name__,
            )
            raw_result = self._claim_validator.generate_structured(
                input_text=input_text,
                text_format=ClaimValidationResult,
                instructions=instructions,
            )
            validation_result = self._coerce_validation_result(raw_result)
            validation_result = self._sanitize_validation_result(
                validation_result,
                cover_letter_result=cover_letter_result,
                cv_rewrite_result=cv_rewrite_result,
                interview_prep_result=interview_prep_result,
            )
            self._ensure_review_completeness(
                validation_result,
                cover_letter_present=cover_letter_result is not None,
                cv_rewrite_present=cv_rewrite_result is not None,
                interview_prep_present=interview_prep_result is not None,
            )

            logger.info("Session %s: saving claim validation artifact", session_id)
            artifact_path = self._artifact_store.save_json_artifact(
                session_id,
                "claim_validation",
                validation_result,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {"claim_validation_path": str(artifact_path)},
                expected_active_run_id=run_id,
            )
            logger.info(
                "Session %s: claim validation complete (%s unsupported findings)",
                session_id,
                len(validation_result.unsupported_findings),
            )
            return validation_result
        except (OpenAIAdapterError, ArtifactStoreError, SessionStoreError, ValidationError) as exc:
            if artifact_path is not None and str(artifact_path) != existing_validation_path:
                self._cleanup_file(artifact_path)
            raise ClaimValidationServiceError(
                f"Failed to validate generated claims for session '{session_id}'."
            ) from exc

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ClaimValidationPromptError(
                f"Claim validation prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise ClaimValidationPromptError(
                f"Claim validation prompt at '{self._prompt_path}' is empty."
            )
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
            "Return a schema-compliant `ClaimValidationResult`. Keep observed_text and quoted "
            "evidence verbatim."
        )

    @staticmethod
    def _coerce_validation_result(result: object) -> ClaimValidationResult:
        if isinstance(result, ClaimValidationResult):
            return result
        if isinstance(result, BaseModel):
            return ClaimValidationResult.model_validate(result.model_dump(mode="python"))
        return ClaimValidationResult.model_validate(result)

    @staticmethod
    def _build_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        ats_audit_result: ATSAuditResult | None,
        match_analysis_result: MatchAnalysisResult | None,
        cover_letter_result: CoverLetterResult | None,
        cv_rewrite_result: CVRewriteResult | None,
        interview_prep_result: InterviewPrepResult | None,
    ) -> str:
        if (
            cover_letter_result is None
            and cv_rewrite_result is None
            and interview_prep_result is None
        ):
            raise ClaimValidationServiceError(
                "Claim validation requires at least one generated artifact to validate."
            )
        cover_letter_json = (
            ClaimValidationService._build_cover_letter_validation_payload(cover_letter_result)
            if cover_letter_result is not None
            else "null"
        )
        cv_rewrite_json = (
            ClaimValidationService._build_rewrite_validation_payload(cv_rewrite_result)
            if cv_rewrite_result is not None
            else "null"
        )
        interview_prep_json = (
            ClaimValidationService._build_interview_prep_validation_payload(interview_prep_result)
            if interview_prep_result is not None
            else "null"
        )
        target_role_context = {
            "parsed_job_description": (
                build_parsed_document_prompt_payload(job_description)
                if job_description is not None
                else None
            ),
            "ats_audit_result": (
                build_ats_audit_prompt_payload(ats_audit_result)
                if ats_audit_result is not None
                else None
            ),
            "match_analysis_result": (
                build_match_analysis_prompt_payload(match_analysis_result)
                if match_analysis_result is not None
                else None
            ),
        }
        candidate_evidence = {
            "candidate_profile_summary": build_candidate_profile_summary_payload(candidate_profile),
            "candidate_profile_note": "summary context only; parsed CV is authoritative evidence",
            "parsed_cv": build_parsed_document_prompt_payload(parsed_document),
        }
        return (
            "Validate the following generated content against the candidate profile and parsed "
            "CV. The generated artifacts are grouped by content intent so you can distinguish "
            "assertive candidate-facing claims from advisory or conditional guidance.\n\n"
            f"Candidate evidence JSON:\n{ClaimValidationService._dump_json(candidate_evidence)}\n\n"
            f"Target-role context JSON:\n{ClaimValidationService._dump_json(target_role_context)}\n\n"
            f"Cover letter validation payload JSON:\n{cover_letter_json}\n\n"
            f"CV rewrite validation payload JSON:\n{cv_rewrite_json}\n\n"
            f"Interview prep validation payload JSON:\n{interview_prep_json}"
        )

    @staticmethod
    def _dump_json(payload: dict[str, Any]) -> str:
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _build_cover_letter_validation_payload(cover_letter_result: CoverLetterResult) -> str:
        payload = {
            "assertive_candidate_facing_content": {
                "letters": [
                    {"tone": letter.tone, "content": letter.content}
                    for letter in cover_letter_result.letters
                ],
            }
        }
        return json.dumps(payload, indent=2, ensure_ascii=False)

    @classmethod
    def _build_rewrite_validation_payload(
        cls,
        cv_rewrite_result: CVRewriteResult,
    ) -> str:
        payload = {
            "assertive_candidate_facing_content": {
                "rewrite_items": cls._rewrite_validation_items(cv_rewrite_result),
            },
            "advisory_explanatory_content": {
                "overview": cv_rewrite_result.overview,
                "rewrite_rationales": cls._rewrite_rationales(cv_rewrite_result),
                "section_purposes": cls._rewrite_section_purposes(cv_rewrite_result),
            },
            "advisory_editorial_guidance": {
                "guidance": cls._rewrite_guidance_for_kind(cv_rewrite_result, "advisory"),
            },
            "conditional_guidance": {
                "guidance": cls._rewrite_guidance_for_kind(cv_rewrite_result, "conditional"),
            },
        }
        return json.dumps(payload, indent=2, ensure_ascii=False)

    @staticmethod
    def _rewrite_validation_items(
        cv_rewrite_result: CVRewriteResult,
    ) -> list[dict[str, str | None]]:
        """Return assertive rewrite entries for claim-validation review."""

        return [
            {
                "section_title": section.title,
                "item_title": item.title,
                "section": item.rewrite.section,
                "rewritten_text": item.rewrite.rewritten_text,
            }
            for section in cv_rewrite_result.sections
            for item in section.items
            if item.kind == "rewrite" and item.rewrite is not None
        ]

    @staticmethod
    def _rewrite_rationales(cv_rewrite_result: CVRewriteResult) -> list[str]:
        """Return non-empty rewrite rationales for claim-validation review."""

        return [
            item.rewrite.rationale
            for section in cv_rewrite_result.sections
            for item in section.items
            if item.kind == "rewrite"
            and item.rewrite is not None
            and item.rewrite.rationale is not None
        ]

    @staticmethod
    def _rewrite_section_purposes(cv_rewrite_result: CVRewriteResult) -> list[str]:
        """Return non-empty rewrite section purposes."""

        return [
            section.purpose for section in cv_rewrite_result.sections if section.purpose is not None
        ]

    @classmethod
    def _rewrite_guidance_for_kind(
        cls,
        cv_rewrite_result: CVRewriteResult,
        kind: str,
    ) -> list[str]:
        """Return formatted rewrite guidance lines for the requested item kind."""

        return [
            cls._format_plan_guidance(section.title, item)
            for section in cv_rewrite_result.sections
            for item in section.items
            if item.kind == kind and item.guidance is not None
        ]

    @classmethod
    def _format_plan_guidance(cls, section_title: str, item: RewritePlanItem) -> str:
        section_prefix = f"[{section_title}] " if section_title else ""
        guidance = item.guidance or ""
        if item.title is not None:
            return f"{section_prefix}{item.title}: {guidance}"
        return f"{section_prefix}{guidance}"

    @classmethod
    def _sanitize_validation_result(
        cls,
        validation_result: ClaimValidationResult,
        *,
        cover_letter_result: CoverLetterResult | None,
        cv_rewrite_result: CVRewriteResult | None,
        interview_prep_result: InterviewPrepResult | None,
    ) -> ClaimValidationResult:
        return ClaimValidationResult(
            validation_summary=validation_result.validation_summary,
            cover_letter_review=(
                cls._sanitize_artifact_review(
                    review=validation_result.cover_letter_review,
                    artifact_label="cover letter",
                    searchable_texts=cls._cover_letter_searchable_texts(cover_letter_result),
                )
                if cover_letter_result is not None
                and validation_result.cover_letter_review is not None
                else None
            ),
            cv_rewrite_review=(
                cls._sanitize_artifact_review(
                    review=validation_result.cv_rewrite_review,
                    artifact_label="cv rewrite",
                    searchable_texts=cls._cv_rewrite_searchable_texts(cv_rewrite_result),
                )
                if cv_rewrite_result is not None and validation_result.cv_rewrite_review is not None
                else None
            ),
            interview_prep_review=(
                cls._sanitize_artifact_review(
                    review=validation_result.interview_prep_review,
                    artifact_label="interview prep",
                    searchable_texts=cls._interview_prep_searchable_texts(interview_prep_result),
                )
                if interview_prep_result is not None
                and validation_result.interview_prep_review is not None
                else None
            ),
        )

    @classmethod
    def _sanitize_artifact_review(
        cls,
        *,
        review: ClaimValidationArtifactReview,
        artifact_label: str,
        searchable_texts: tuple[str, ...],
    ) -> ClaimValidationArtifactReview:
        supported_findings, removed_supported = cls._filter_findings(
            review.supported_findings,
            searchable_texts=searchable_texts,
            artifact_label=artifact_label,
            finding_label="supported",
        )
        unsupported_findings, removed_unsupported = cls._filter_findings(
            review.unsupported_findings,
            searchable_texts=searchable_texts,
            artifact_label=artifact_label,
            finding_label="unsupported",
        )
        if removed_supported or removed_unsupported:
            raise ClaimValidationArtifactReviewError(
                "Claim validation returned findings that could not be anchored to the provided "
                f"{artifact_label} artifact text.",
                artifact_keys=(cls._artifact_key(artifact_label),),
            )
        return ClaimValidationArtifactReview(
            summary=review.summary,
            supported_findings=supported_findings,
            unsupported_findings=unsupported_findings,
            advisory_notes=review.advisory_notes,
        )

    @classmethod
    def _filter_findings(
        cls,
        findings: list[ClaimValidationFinding],
        *,
        searchable_texts: tuple[str, ...],
        artifact_label: str,
        finding_label: str,
    ) -> tuple[list[ClaimValidationFinding], int]:
        filtered: list[ClaimValidationFinding] = []
        removed = 0
        for finding in findings:
            if cls._observed_text_present(finding.observed_text, searchable_texts):
                filtered.append(finding)
            else:
                removed += 1
        if removed:
            logger.info(
                "Filtered %s unanchored %s claim validation findings for %s",
                removed,
                finding_label,
                artifact_label,
            )
        return filtered, removed

    @classmethod
    def _ensure_review_completeness(
        cls,
        validation_result: ClaimValidationResult,
        *,
        cover_letter_present: bool,
        cv_rewrite_present: bool,
        interview_prep_present: bool,
    ) -> None:
        missing_reviews: list[str] = []
        if cover_letter_present and validation_result.cover_letter_review is None:
            missing_reviews.append("cover letter")
        if cv_rewrite_present and validation_result.cv_rewrite_review is None:
            missing_reviews.append("cv rewrite")
        if interview_prep_present and validation_result.interview_prep_review is None:
            missing_reviews.append("interview prep")
        if missing_reviews:
            raise ClaimValidationArtifactReviewError(
                "Claim validation response omitted review sections for provided artifacts: "
                + ", ".join(missing_reviews)
                + ".",
                artifact_keys=tuple(cls._artifact_key(label) for label in missing_reviews),
            )

    @staticmethod
    def _artifact_key(artifact_label: str) -> str:
        mapping = {
            "cover letter": "cover_letter",
            "cv rewrite": "cv_rewrite",
            "interview prep": "interview_prep",
        }
        return mapping.get(artifact_label, artifact_label.replace(" ", "_"))

    @staticmethod
    def _cover_letter_searchable_texts(
        cover_letter_result: CoverLetterResult | None,
    ) -> tuple[str, ...]:
        if cover_letter_result is None:
            return ()
        return tuple(letter.content for letter in cover_letter_result.letters)

    @staticmethod
    def _cv_rewrite_searchable_texts(cv_rewrite_result: CVRewriteResult | None) -> tuple[str, ...]:
        if cv_rewrite_result is None:
            return ()
        texts: list[str] = [cv_rewrite_result.overview]
        for section in cv_rewrite_result.sections:
            texts.append(section.title)
            if section.purpose is not None:
                texts.append(section.purpose)
            for item in section.items:
                if item.title is not None:
                    texts.append(item.title)
                if item.priority is not None:
                    texts.append(item.priority)
                if item.guidance is not None:
                    texts.append(item.guidance)
                if item.rewrite is not None:
                    texts.append(item.rewrite.current_text)
                    texts.append(item.rewrite.rewritten_text)
                    if item.rewrite.rationale is not None:
                        texts.append(item.rewrite.rationale)
        return tuple(texts)

    @staticmethod
    def _interview_prep_searchable_texts(
        interview_prep_result: InterviewPrepResult | None,
    ) -> tuple[str, ...]:
        if interview_prep_result is None:
            return ()
        texts: list[str] = [
            interview_prep_result.prep_summary,
            *interview_prep_result.weak_areas,
            *[q.question for q in interview_prep_result.questions],
            *[q.rationale for q in interview_prep_result.questions if q.rationale is not None],
        ]
        for star in interview_prep_result.star_hints:
            texts.extend(ClaimValidationService._star_hint_searchable_texts(star))
        return tuple(texts)

    @staticmethod
    def _star_hint_searchable_texts(star_hint: StarHint) -> list[str]:
        """Return all non-empty searchable text fragments from a STAR hint."""

        return [
            value
            for value in (
                star_hint.topic,
                star_hint.situation,
                star_hint.task,
                star_hint.action,
                star_hint.result,
            )
            if value
        ]

    @staticmethod
    def _build_interview_prep_validation_payload(
        interview_prep_result: InterviewPrepResult,
    ) -> str:
        payload = {
            "assertive_candidate_facing_content": {
                "prep_summary": interview_prep_result.prep_summary,
                "weak_areas": interview_prep_result.weak_areas,
                "questions": [
                    {
                        "question": q.question,
                        "category": q.category,
                    }
                    for q in interview_prep_result.questions
                ],
                "star_hints": [
                    {
                        "topic": star.topic,
                        "situation": star.situation,
                        "task": star.task,
                        "action": star.action,
                        "result": star.result,
                    }
                    for star in interview_prep_result.star_hints
                ],
            },
            "advisory_guidance": {
                "question_rationales": [
                    q.rationale for q in interview_prep_result.questions if q.rationale is not None
                ],
            },
        }
        return json.dumps(payload, indent=2, ensure_ascii=False)

    @classmethod
    def _observed_text_present(cls, observed_text: str, searchable_texts: tuple[str, ...]) -> bool:
        normalized_observed = cls._normalize_text(observed_text)
        if not normalized_observed:
            return False
        return any(normalized_observed in cls._normalize_text(text) for text in searchable_texts)

    @staticmethod
    def _normalize_text(text: str) -> str:
        return " ".join(
            unicodedata.normalize("NFC", unicodedata.normalize("NFKC", text)).casefold().split()
        )

    def _get_existing_validation_path(self, session_id: str, *, run_id: str | None) -> str | None:
        try:
            session = self._session_store.get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionNotFoundError as exc:
            raise ClaimValidationServiceError(
                f"Session '{session_id}' does not exist for claim validation."
            ) from exc
        except SessionStoreError as exc:
            raise ClaimValidationServiceError(
                f"Session state could not be read for claim validation '{session_id}'."
            ) from exc

        session_dump = getattr(session, "model_dump", None)
        if callable(session_dump):
            data = session_dump(mode="python")
            if isinstance(data, dict):
                path = data.get("claim_validation_path")
                return path if isinstance(path, str) else None

        path = getattr(session, "claim_validation_path", None)
        return path if isinstance(path, str) else None

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial claim validation artifact: %s", path)


__all__ = ["ClaimValidationService"]
