"""LLM-backed grounding review for generated artifacts."""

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
from ai_cv_assistant.schemas.cover_letter import CoverLetterResult
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult
from ai_cv_assistant.services.errors import (
    GroundingReviewPromptError,
    GroundingReviewServiceError,
)
from ai_cv_assistant.services.prompt_payloads import (
    build_review_context_block,
)
from ai_cv_assistant.services.prompt_telemetry import log_prompt_telemetry

logger = logging.getLogger(__name__)


class GroundingReviewGeneratorProtocol(Protocol):
    """Generate structured grounding-review outputs from prompt inputs."""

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
        """Return a structured grounding review for the supplied prompt."""
        ...


class GroundingReviewService:
    """Review generated outputs for grounding issues using an LLM."""

    DEFAULT_REWRITE_PROMPT_PATH = (
        Path(__file__).resolve().parents[1] / "prompts" / "rewrite_grounding_review.md"
    )
    DEFAULT_COVER_LETTER_PROMPT_PATH = (
        Path(__file__).resolve().parents[1] / "prompts" / "cover_letter_grounding_review.md"
    )

    def __init__(
        self,
        review_generator: GroundingReviewGeneratorProtocol | None = None,
        settings: AppSettings | None = None,
        rewrite_prompt_path: str | Path | None = None,
        cover_letter_prompt_path: str | Path | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._review_generator = review_generator or OpenAIAdapter(settings=self._settings)
        self._review_model = self._settings.grounding_review_model or self._settings.openai_model
        self._rewrite_prompt_path = (
            Path(rewrite_prompt_path)
            if rewrite_prompt_path is not None
            else self.DEFAULT_REWRITE_PROMPT_PATH
        )
        self._cover_letter_prompt_path = (
            Path(cover_letter_prompt_path)
            if cover_letter_prompt_path is not None
            else self.DEFAULT_COVER_LETTER_PROMPT_PATH
        )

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
        """Review a generated CV rewrite artifact for grounding defects."""

        logger.info("Running grounding review for CV rewrite output")
        input_text = (
            "Review the following generated CV rewrite for grounding and factual safety.\n\n"
            f"{build_review_context_block(candidate_profile, parsed_document, job_description, ats_audit, match_result)}\n\n"
            f"Generated CVRewriteResult JSON:\n{self._dump_model(cv_rewrite_result)}"
        )
        return self._run_review(
            prompt_path=self._rewrite_prompt_path,
            input_text=input_text,
            operation="grounding_review.cv_rewrite",
        )

    def review_cover_letters(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        cover_letter_result: CoverLetterResult,
        job_description: ParsedDocument | None = None,
    ) -> GroundingReviewResult:
        """Review generated cover letters for grounding defects."""

        logger.info("Running grounding review for cover letter output")
        input_text = (
            "Review the following generated cover letter output for grounding and factual "
            "safety.\n\n"
            f"{build_review_context_block(candidate_profile, parsed_document, job_description, None, match_result)}\n\n"
            f"Generated CoverLetterResult JSON:\n{self._dump_model(cover_letter_result)}"
        )
        return self._run_review(
            prompt_path=self._cover_letter_prompt_path,
            input_text=input_text,
            operation="grounding_review.cover_letter",
        )

    def _run_review(
        self,
        *,
        prompt_path: Path,
        input_text: str,
        operation: str,
    ) -> GroundingReviewResult:
        instructions = self._load_prompt(prompt_path)
        log_prompt_telemetry(
            logger=logger,
            settings=self._settings,
            operation=operation,
            input_text=input_text,
            instructions=instructions,
            model=self._review_model,
            schema_name=GroundingReviewResult.__name__,
        )
        try:
            raw_result = self._review_generator.generate_structured(
                input_text=input_text,
                text_format=GroundingReviewResult,
                instructions=instructions,
                model=self._review_model,
            )
        except (OpenAIAdapterError, ValidationError) as exc:
            raise GroundingReviewServiceError(f"Grounding review generation failed: {exc}") from exc

        try:
            result = self._coerce_review_result(raw_result)
        except ValidationError as exc:
            raise GroundingReviewServiceError(
                "Grounding review generation failed: review output did not satisfy the "
                "GroundingReviewResult schema."
            ) from exc
        logger.info("Grounding review complete with verdict %s", result.verdict)
        return result

    @classmethod
    def _coerce_review_result(cls, result: object) -> GroundingReviewResult:
        if isinstance(result, GroundingReviewResult):
            return result
        if isinstance(result, BaseModel):
            return GroundingReviewResult.model_validate(result.model_dump(mode="python"))
        return GroundingReviewResult.model_validate(result)

    @staticmethod
    def _dump_model(model: BaseModel) -> str:
        return model.model_dump_json(exclude_none=True)

    @staticmethod
    def _load_prompt(prompt_path: Path) -> str:
        try:
            prompt_text = prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise GroundingReviewPromptError(
                f"Grounding review prompt could not be loaded from '{prompt_path}'."
            ) from exc

        if not prompt_text:
            raise GroundingReviewPromptError(
                f"Grounding review prompt at '{prompt_path}' is empty."
            )
        return prompt_text


__all__ = ["GroundingReviewService"]
