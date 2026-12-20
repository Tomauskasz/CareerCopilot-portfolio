"""CV rewrite service backed by an LLM draft plus grounding review."""

from __future__ import annotations

import difflib
import json
import logging
import re
import unicodedata
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewriteExample
from ai_cv_assistant.services.errors import CVRewritePromptError, CVRewriteServiceError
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


class RewriteGeneratorProtocol(Protocol):
    """Generate structured CV rewrite outputs from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CVRewriteResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CVRewriteResult:
        """Return a structured CV rewrite result for the supplied prompt."""
        ...


class GroundingReviewProtocol(Protocol):
    """Review generated CV rewrites for grounding defects."""

    def review_cv_rewrite(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        cv_rewrite_result: CVRewriteResult,
        job_description: ParsedDocument | None = None,
    ) -> GroundingReviewResult:
        """Return a grounding review for the generated CV rewrite."""
        ...


class CVRewriteService:
    """Generate concrete CV rewrites from parsed CV, ATS, and match-analysis context."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "cv_rewrite.md"
    RETRY_NOTE_UNCHANGED_OUTPUT = (
        "The previous retry returned materially unchanged rewrite content. Materially revise "
        "the implicated wording instead of repeating it or making only superficial edits."
    )

    def __init__(
        self,
        rewrite_generator: RewriteGeneratorProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        grounding_review_service: GroundingReviewProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        """Initialize the rewrite service and its backing dependencies."""

        self._settings = settings or AppSettings()
        self._rewrite_generator = rewrite_generator or OpenAIAdapter(settings=self._settings)
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._grounding_review_service = grounding_review_service
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )
        self._grounding_attempt_limit = self._settings.retries + 1

    def rewrite_cv(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CVRewriteResult, GroundingReviewResult]:
        """Generate and persist concrete CV rewrites for the given session."""

        logger.info("Session %s: starting CV rewrite generation", session_id)
        existing_rewrite_path = self._get_existing_path(
            session_id,
            "cv_rewrite_path",
            run_id=run_id,
        )
        existing_review_path = self._get_existing_path(
            session_id,
            "cv_rewrite_grounding_review_path",
            run_id=run_id,
        )
        prompt_text = self._load_prompt()
        instructions = self._build_generation_instructions(
            prompt_text,
            parsed_document,
            job_description,
        )
        input_text = self._build_input_text(
            candidate_profile,
            parsed_document,
            ats_audit,
            match_result,
            job_description,
        )
        rewrite_path: Path | None = None
        review_path: Path | None = None

        try:
            rewrite_result, review_result = self._generate_reviewed_rewrite_result(
                input_text=input_text,
                instructions=instructions,
                initial_revision_feedback=revision_feedback,
                parsed_document=parsed_document,
                candidate_profile=candidate_profile,
                ats_audit=ats_audit,
                match_result=match_result,
                job_description=job_description,
                session_id=session_id,
            )
            logger.info(
                "Session %s: CV rewrite grounding review finished with verdict %s",
                session_id,
                review_result.verdict,
            )

            review_path = self._artifact_store.save_json_artifact(
                session_id,
                "cv_rewrite_grounding_review",
                review_result,
                run_id=run_id,
            )

            rewrite_path = self._artifact_store.save_json_artifact(
                session_id,
                "cv_rewrite",
                rewrite_result,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {
                    "cv_rewrite_path": str(rewrite_path),
                    "cv_rewrite_grounding_review_path": str(review_path),
                },
                expected_active_run_id=run_id,
            )
            logger.info("Session %s: CV rewrite artifact ready", session_id)
            return rewrite_result, review_result
        except CVRewriteServiceError:
            if rewrite_path is not None and str(rewrite_path) != existing_rewrite_path:
                self._cleanup_file(rewrite_path)
            raise
        except (OpenAIAdapterError, ArtifactStoreError, SessionStoreError, ValidationError) as exc:
            if rewrite_path is not None and str(rewrite_path) != existing_rewrite_path:
                self._cleanup_file(rewrite_path)
            if review_path is not None and str(review_path) != existing_review_path:
                self._cleanup_file(review_path)
            raise CVRewriteServiceError(
                f"Failed to generate CV rewrites for session '{session_id}': {exc}"
            ) from exc

    def _generate_reviewed_rewrite_result(
        self,
        *,
        input_text: str,
        instructions: str,
        initial_revision_feedback: str | None,
        parsed_document: ParsedDocument,
        candidate_profile: CandidateProfile,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        session_id: str,
    ) -> tuple[CVRewriteResult, GroundingReviewResult]:
        revision_feedback = initial_revision_feedback
        previous_draft_fingerprint: str | None = None

        for attempt in range(1, self._grounding_attempt_limit + 1):
            logger.info(
                "Session %s: CV rewrite draft attempt %s of %s",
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
                raw_result = self._rewrite_generator.generate_structured(
                    input_text=input_text,
                    text_format=CVRewriteResult,
                    instructions=attempt_instructions,
                )
                rewrite_result = self._coerce_rewrite_result(raw_result)
            except (OpenAIResponseFormatError, ValidationError) as exc:
                if attempt >= self._grounding_attempt_limit:
                    raise CVRewriteServiceError(
                        f"Failed to generate CV rewrites for session '{session_id}' after "
                        f"{self._grounding_attempt_limit} generation attempts: {exc}"
                    ) from exc
                revision_feedback = self._build_schema_revision_feedback(
                    str(exc),
                )
                logger.info(
                    "Retrying CV rewrite generation for session %s after schema/parsing "
                    "failure: %s",
                    session_id,
                    exc,
                )
                continue
            draft_fingerprint = rewrite_result.model_dump_json(exclude_none=True)
            logger.info("Session %s: CV rewrite draft generated", session_id)

            try:
                self._validate_rewrite_mechanics(rewrite_result, parsed_document)
            except CVRewriteServiceError as exc:
                if attempt >= self._grounding_attempt_limit:
                    raise CVRewriteServiceError(
                        f"Failed to generate CV rewrites for session '{session_id}' after "
                        f"{self._grounding_attempt_limit} grounding review attempts: {exc}"
                    ) from exc
                revision_feedback = self._build_mechanical_revision_feedback(
                    str(exc),
                    draft_unchanged=(draft_fingerprint == previous_draft_fingerprint),
                )
                logger.info(
                    "Retrying CV rewrite generation for session %s after mechanical check "
                    "failure: %s",
                    session_id,
                    exc,
                )
                previous_draft_fingerprint = draft_fingerprint
                continue

            review_result = self._get_grounding_review_service().review_cv_rewrite(
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                ats_audit=ats_audit,
                match_result=match_result,
                cv_rewrite_result=rewrite_result,
                job_description=job_description,
            )
            if review_result.verdict == "pass":
                return rewrite_result, review_result

            if attempt >= self._grounding_attempt_limit:
                return rewrite_result, review_result

            revision_feedback = self._build_grounding_revision_feedback(
                review_result,
                draft_unchanged=(draft_fingerprint == previous_draft_fingerprint),
            )
            logger.info(
                "Session %s: CV rewrite requires revision after grounding verdict %s",
                session_id,
                review_result.verdict,
            )
            previous_draft_fingerprint = draft_fingerprint

        raise CVRewriteServiceError(f"Failed to generate CV rewrites for session '{session_id}'.")

    def _get_grounding_review_service(self) -> GroundingReviewProtocol:
        if self._grounding_review_service is None:
            self._grounding_review_service = GroundingReviewService(settings=self._settings)
        return self._grounding_review_service

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise CVRewritePromptError(
                f"CV rewrite prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise CVRewritePromptError(f"CV rewrite prompt at '{self._prompt_path}' is empty.")
        return prompt_text

    @staticmethod
    def _build_revision_instructions(base_instructions: str, feedback: str) -> str:
        return (
            f"{base_instructions}\n\n"
            "Revision pass: the previous draft did not satisfy the latest review feedback. "
            "Regenerate the entire CVRewriteResult using the full context again, but correct "
            "the issues below.\n"
            "Keep the generated output in the parsed CV language during retry.\n"
            "If a statement cannot be grounded, omit it, preserve the source ambiguity, or "
            "state it more conservatively. Materially revise any implicated text instead of "
            "repeating the same wording.\n"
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
            "Generate a complete dynamic `CVRewriteResult` plan with overview, sections, and "
            "rewrite/advisory/conditional items. Keep current_text verbatim in rewrite items."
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
                    "Keep rewritten factual content within explicit source evidence or "
                    "conservative compressions of that evidence."
                ),
                (
                    "Preserve ambiguity about role status, scope, and relationships unless "
                    "the source resolves it explicitly."
                ),
                "Prefer omission over unsupported escalation.",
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
    ) -> str:
        correction_principles = [
            (
                "Treat rewritten summary and experience text as assertive candidate-"
                "facing content that requires explicit evidence or conservative "
                "compression."
            ),
            (
                "Keep editorial or conditional guidance advisory instead of turning it "
                "into a candidate fact."
            ),
            "Prefer omission or preserved ambiguity over unsupported factual escalation.",
        ]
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
            "correction_principles": correction_principles,
            "additional_retry_notes": (
                [cls.RETRY_NOTE_UNCHANGED_OUTPUT] if draft_unchanged else []
            ),
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @staticmethod
    def _build_schema_revision_feedback(failure_message: str) -> str:
        correction_principles = [
            (
                "Return strictly valid JSON for CVRewriteResult with a non-empty overview and "
                "at least one section containing at least one item."
            ),
            (
                "Use rewrite items only when a grounded before/after change is justified, and keep "
                "advisory or conditional items in guidance-only form."
            ),
            "Do not emit extra keys outside the declared schema.",
        ]
        lower_failure_message = failure_message.lower()
        if "must meaningfully change the original text" in lower_failure_message:
            correction_principles.extend(
                [
                    (
                        "The previous draft returned a no-op rewrite whose rewritten_text was "
                        "effectively the same as current_text."
                    ),
                    (
                        "Do not repeat the same before/after text or make only punctuation, "
                        "capitalization, spacing, or other trivial edits."
                    ),
                    (
                        "If a grounded rewrite cannot be materially different, convert that item "
                        "into advisory or conditional guidance instead of forcing a rewrite item."
                    ),
                    (
                        "Downgrade borderline rewrite items immediately instead of trying to salvage them as another rewrite."
                    ),
                ]
            )
        if (
            "rewritten_text" in lower_failure_message
            and "at least 1 character" in lower_failure_message
        ):
            correction_principles.extend(
                [
                    "The previous draft left rewritten_text empty for a rewrite item.",
                    "Never emit blank, null, or whitespace-only rewritten_text values.",
                    (
                        "If a grounded rewritten_text cannot be produced, convert that item into "
                        "advisory or conditional guidance instead of forcing a rewrite item."
                    ),
                    (
                        "Downgrade borderline rewrite items immediately instead of retrying them as half-empty rewrites."
                    ),
                ]
            )
        if "rewrite items must include a rewrite example" in lower_failure_message:
            correction_principles.extend(
                [
                    "Any item with kind='rewrite' must include a complete rewrite object.",
                    (
                        "If the content is only guidance, change kind to advisory or conditional "
                        "and place the text in guidance instead of leaving rewrite empty."
                    ),
                ]
            )
        if (
            "advisory and conditional items must not include rewrite examples"
            in lower_failure_message
        ):
            correction_principles.extend(
                [
                    "Advisory and conditional items must keep rewrite null and place their text in guidance.",
                    (
                        "Do not attach rewrite objects to advisory or conditional items; either "
                        "move the text into guidance or change the item to kind='rewrite'."
                    ),
                ]
            )
        payload = {
            "failure_type": "schema_or_parsing",
            "failure_message": failure_message,
            "correction_principles": correction_principles,
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @staticmethod
    def _build_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> str:
        return (
            "Generate concrete CV rewrite suggestions from the following analysis context.\n\n"
            f"{build_analysis_context_block(candidate_profile, parsed_document, job_description)}\n\n"
            f"ATSAuditResult JSON:\n{ats_audit.model_dump_json(indent=2)}\n\n"
            "MatchAnalysisResult JSON:\n"
            f"{dump_generation_match_analysis_prompt_json(match_result)}"
        )

    @staticmethod
    def _coerce_rewrite_result(result: object) -> CVRewriteResult:
        if isinstance(result, CVRewriteResult):
            return result
        if isinstance(result, BaseModel):
            return CVRewriteResult.model_validate(result.model_dump(mode="python"))
        return CVRewriteResult.model_validate(result)

    @classmethod
    def _validate_rewrite_mechanics(
        cls,
        rewrite_result: CVRewriteResult,
        parsed_document: ParsedDocument,
    ) -> None:
        source_text = cls._normalize_text(parsed_document.raw_text)
        source_segments = cls._candidate_source_segments(parsed_document.raw_text)
        source_numbers = set(cls._extract_numeric_tokens(parsed_document.raw_text))
        rewrite_examples = cls._iter_rewrite_examples(rewrite_result)

        for rewrite_example in rewrite_examples:
            normalized_current = cls._normalize_text(rewrite_example.current_text)
            if normalized_current not in source_text:
                aligned_current = cls._align_current_text(
                    rewrite_example.current_text,
                    source_segments,
                )
                if aligned_current is None:
                    raise CVRewriteServiceError(
                        "CV rewrite current_text must be copied from the provided parsed CV "
                        "content."
                    )
                rewrite_example.current_text = aligned_current

            rewrite_example.current_text = cls._align_current_text_for_temporal_support(
                rewrite_example.current_text,
                rewrite_example.rewritten_text,
                source_segments,
            )

            rewritten_numbers = set(cls._extract_numeric_tokens(rewrite_example.rewritten_text))
            if not rewritten_numbers.issubset(source_numbers):
                raise CVRewriteServiceError(
                    "CV rewrite output introduced unsupported numeric claims."
                )

            cls._validate_role_specific_temporal_claims(
                rewrite_example.current_text,
                rewrite_example.rewritten_text,
            )

    @staticmethod
    def _iter_rewrite_examples(rewrite_result: CVRewriteResult) -> list[RewriteExample]:
        return [
            item.rewrite
            for section in rewrite_result.sections
            for item in section.items
            if item.kind == "rewrite" and item.rewrite is not None
        ]

    @classmethod
    def _validate_role_specific_temporal_claims(
        cls,
        current_text: str,
        rewritten_text: str,
    ) -> None:
        current_temporal_tokens = cls._extract_temporal_tokens(current_text)
        rewritten_temporal_tokens = cls._extract_temporal_tokens(rewritten_text)
        if not rewritten_temporal_tokens.issubset(current_temporal_tokens):
            raise CVRewriteServiceError(
                "CV rewrite output introduced unsupported role-specific dates or durations."
            )

    @classmethod
    def _align_current_text_for_temporal_support(
        cls,
        current_text: str,
        rewritten_text: str,
        source_segments: tuple[str, ...],
    ) -> str:
        rewritten_temporal_tokens = cls._extract_temporal_tokens(rewritten_text)
        if not rewritten_temporal_tokens:
            return current_text

        current_temporal_tokens = cls._extract_temporal_tokens(current_text)
        if rewritten_temporal_tokens.issubset(current_temporal_tokens):
            return current_text

        aligned_current = cls._align_current_text(current_text, source_segments)
        if aligned_current is None:
            return current_text

        aligned_temporal_tokens = cls._extract_temporal_tokens(aligned_current)
        if rewritten_temporal_tokens.issubset(aligned_temporal_tokens):
            return aligned_current
        return current_text

    @classmethod
    def _candidate_source_segments(cls, text: str) -> tuple[str, ...]:
        segments: list[str] = []
        seen: set[str] = set()
        for raw_line in text.splitlines():
            line = raw_line.strip().strip("-*• ")
            if len(line) < 8:
                continue
            for candidate in cls._split_source_line(line):
                normalized_candidate = cls._normalize_text(candidate)
                if normalized_candidate in seen:
                    continue
                seen.add(normalized_candidate)
                segments.append(candidate)
        return tuple(segments)

    @staticmethod
    def _split_source_line(line: str) -> tuple[str, ...]:
        sentence_parts = [
            part.strip() for part in re.split(r"(?<=[.!?])\s+|\s+[•·-]\s+", line) if part.strip()
        ]
        if len(sentence_parts) <= 1:
            return (line,)
        return (line, *sentence_parts)

    @classmethod
    def _align_current_text(
        cls,
        current_text: str,
        source_segments: tuple[str, ...],
    ) -> str | None:
        normalized_current = cls._normalize_text(current_text)
        current_tokens = cls._meaningful_tokens(current_text)

        for source_segment in source_segments:
            normalized_segment = cls._normalize_text(source_segment)
            if normalized_current in normalized_segment or normalized_segment in normalized_current:
                return source_segment

        best_match = cls._best_aligned_segment(
            normalized_current,
            current_tokens,
            source_segments,
        )
        if best_match is None:
            return None
        best_segment, best_overlap, best_ratio = best_match
        return best_segment if cls._acceptable_alignment(best_overlap, best_ratio) else None

    @classmethod
    def _best_aligned_segment(
        cls,
        normalized_current: str,
        current_tokens: set[str],
        source_segments: tuple[str, ...],
    ) -> tuple[str, float, float] | None:
        """Return the best fuzzy-aligned source segment and its metrics."""

        best_segment: str | None = None
        best_score = 0.0
        best_overlap = 0.0
        best_ratio = 0.0
        for source_segment in source_segments:
            overlap, ratio = cls._alignment_metrics(
                normalized_current,
                current_tokens,
                source_segment,
            )
            if overlap == 0.0 and ratio == 0.0:
                continue
            score = (overlap * 0.7) + (ratio * 0.3)
            if score > best_score:
                best_score = score
                best_overlap = overlap
                best_ratio = ratio
                best_segment = source_segment
        if best_segment is None:
            return None
        return best_segment, best_overlap, best_ratio

    @classmethod
    def _alignment_metrics(
        cls,
        normalized_current: str,
        current_tokens: set[str],
        source_segment: str,
    ) -> tuple[float, float]:
        """Return token overlap and sequence ratio for one source segment."""

        segment_tokens = cls._meaningful_tokens(source_segment)
        shared_tokens = current_tokens & segment_tokens
        if not shared_tokens:
            return 0.0, 0.0
        overlap = len(shared_tokens) / max(len(current_tokens), 1)
        ratio = difflib.SequenceMatcher(
            None,
            normalized_current,
            cls._normalize_text(source_segment),
        ).ratio()
        return overlap, ratio

    @staticmethod
    def _acceptable_alignment(best_overlap: float, best_ratio: float) -> bool:
        """Return whether fuzzy alignment metrics are strong enough to accept."""

        return (
            best_overlap >= 0.72
            or (best_overlap >= 0.55 and best_ratio >= 0.72)
            or (best_overlap >= 0.4 and best_ratio >= 0.82)
        )

    @staticmethod
    def _extract_numeric_tokens(text: str) -> list[str]:
        return re.findall(r"\d+(?:[.,]\d+)?%?", text)

    @staticmethod
    def _extract_temporal_tokens(text: str) -> set[str]:
        normalized_text = CVRewriteService._normalize_text(text)
        tokens = {
            token
            for token in re.findall(
                r"(?<!\w)\d{4}(?:[-/.]\d{1,2})?(?!\w)",
                normalized_text,
            )
        }
        tokens.update(
            re.findall(
                r"(?<!\w)\d+(?:[.,]\d+)?\s*[–-]\s*\d+(?:[.,]\d+)?(?!\w)",
                normalized_text,
            )
        )
        tokens.update(
            re.findall(
                r"(?<!\w)\d+(?:[.,]\d+)?\s+"
                r"(?:day|days|week|weeks|month|months|year|years|yr|yrs|mo|mos)(?!\w)",
                normalized_text,
                flags=re.UNICODE,
            )
        )
        return tokens

    @staticmethod
    def _normalize_text(text: str) -> str:
        return " ".join(
            unicodedata.normalize("NFC", unicodedata.normalize("NFKC", text)).casefold().split()
        )

    @classmethod
    def _normalize_tokens(cls, text: str) -> set[str]:
        normalized = cls._normalize_text(text)
        return {
            token
            for token in re.findall(r"[^\W\d_][\w+/#.-]*", normalized, flags=re.UNICODE)
            if len(token) >= 2
        }

    @classmethod
    def _meaningful_tokens(cls, text: str) -> set[str]:
        return cls._normalize_tokens(text)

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
            raise CVRewriteServiceError(
                f"Session '{session_id}' does not exist for CV rewrite generation."
            ) from exc
        except SessionStoreError as exc:
            raise CVRewriteServiceError(
                f"Session state could not be read for CV rewrite generation '{session_id}'."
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
            logger.warning("Failed to clean up partial CV rewrite artifact: %s", path)


__all__ = ["CVRewriteService"]
