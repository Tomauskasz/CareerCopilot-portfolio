"""Interview preparation service backed by a structured LLM prompt."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.services.errors import InterviewPrepPromptError, InterviewPrepServiceError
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


class InterviewPrepGeneratorProtocol(Protocol):
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult: ...


class InterviewPrepService:
    """Generate grounded interview preparation artifacts from shared analysis context."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "interview_prep.md"
    RETRY_NOTE_UNCHANGED_OUTPUT = (
        "The previous retry returned materially unchanged interview prep content. Materially "
        "revise the implicated wording instead of repeating it or making only superficial edits."
    )

    def __init__(
        self,
        interview_prep_generator: InterviewPrepGeneratorProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._interview_prep_generator = interview_prep_generator or OpenAIAdapter(
            settings=self._settings
        )
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )
        self._attempt_limit = self._settings.retries + 1

    def generate_interview_prep(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> InterviewPrepResult:
        """Generate and persist interview preparation materials for the given session."""

        logger.info("Session %s: starting interview prep generation", session_id)
        existing_interview_prep_path = self._get_existing_interview_prep_path(
            session_id,
            run_id=run_id,
        )
        prompt_text = self._load_prompt()
        instructions = self._build_generation_instructions(
            prompt_text, parsed_document, job_description
        )
        input_text = self._build_input_text(
            candidate_profile,
            parsed_document,
            match_result,
            job_description,
        )
        artifact_path: Path | None = None

        try:
            logger.info("Session %s: generating interview prep draft", session_id)
            result = self._generate_validated_interview_prep_result(
                input_text=input_text,
                instructions=instructions,
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                match_result=match_result,
                job_description=job_description,
                session_id=session_id,
                revision_feedback=revision_feedback,
            )

            logger.info("Session %s: saving interview prep artifact", session_id)
            artifact_path = self._artifact_store.save_json_artifact(
                session_id,
                "interview_prep",
                result,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {"interview_prep_path": str(artifact_path)},
                expected_active_run_id=run_id,
            )
            logger.info("Session %s: interview prep ready", session_id)
            return result
        except (OpenAIAdapterError, ArtifactStoreError, SessionStoreError, ValidationError) as exc:
            if artifact_path is not None and str(artifact_path) != existing_interview_prep_path:
                self._cleanup_file(artifact_path)
            raise InterviewPrepServiceError(
                f"Failed to generate interview prep for session '{session_id}': {exc}"
            ) from exc

    def _generate_validated_interview_prep_result(
        self,
        *,
        input_text: str,
        instructions: str,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
        session_id: str,
        revision_feedback: str | None = None,
    ) -> InterviewPrepResult:
        feedback = revision_feedback
        previous_draft_fingerprint: str | None = None

        for attempt in range(1, self._attempt_limit + 1):
            logger.info(
                "Session %s: interview prep draft attempt %s of %s",
                session_id,
                attempt,
                self._attempt_limit,
            )
            attempt_instructions = instructions
            if feedback is not None:
                attempt_instructions = self._build_revision_instructions(instructions, feedback)

            raw_result = self._interview_prep_generator.generate_structured(
                input_text=input_text,
                text_format=InterviewPrepResult,
                instructions=attempt_instructions,
            )
            result = self._coerce_interview_prep_result(raw_result)
            result = self._normalize_interview_prep_result(result)
            draft_fingerprint = result.model_dump_json(exclude_none=True)

            try:
                self._validate_interview_prep_mechanics(result, match_result)
            except InterviewPrepServiceError as exc:
                if attempt >= self._attempt_limit:
                    raise InterviewPrepServiceError(
                        f"Failed to generate interview prep for session '{session_id}' after "
                        f"{self._attempt_limit} validation attempts: {exc}"
                    ) from exc
                feedback = self._build_mechanical_revision_feedback(
                    str(exc),
                    draft_unchanged=(draft_fingerprint == previous_draft_fingerprint),
                )
                previous_draft_fingerprint = draft_fingerprint
                logger.info(
                    "Session %s: retrying interview prep after mechanical validation failure: %s",
                    session_id,
                    exc,
                )
                continue

            return result

        raise InterviewPrepServiceError(
            f"Failed to generate interview prep for session '{session_id}'."
        )

    @staticmethod
    def _build_revision_instructions(base_instructions: str, revision_feedback: str) -> str:
        return (
            f"{base_instructions}\n\n"
            "Correction pass: Use the claim validation feedback to correct unsupported claims "
            "in the generated interview prep. Keep the generated output in the parsed CV language when that language is clear, or preserve the source language and do not translate source-derived content when it is uncertain.\n\n"
            f"Claim validation feedback:\n{revision_feedback}\n\n"
            "Return a fully corrected schema-compliant InterviewPrepResult."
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
            "Generate an `InterviewPrepResult` while keeping copied source snippets verbatim "
            "when explicitly quoted."
        )

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise InterviewPrepPromptError(
                f"Interview prep prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise InterviewPrepPromptError(
                f"Interview prep prompt at '{self._prompt_path}' is empty."
            )
        return prompt_text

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
                "Questions, weak areas, summary, and STAR hints must only use facts, tools, numbers, and responsibilities supported by the provided CV, candidate profile, match analysis, and optional job description.",
                "STAR hints must stay source-evidence-only: use real candidate experience from the CV/profile, not missing skills, job-description-only requirements, or invented metrics.",
                "Keep STAR hints conservative: leave optional fields empty instead of guessing.",
                "When gaps exist, include at least one skill-gap question that explicitly names the identified gap.",
            ],
            "additional_retry_notes": (
                [cls.RETRY_NOTE_UNCHANGED_OUTPUT] if draft_unchanged else []
            ),
        }
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @staticmethod
    def _coerce_interview_prep_result(result: object) -> InterviewPrepResult:
        if isinstance(result, InterviewPrepResult):
            return result
        if isinstance(result, BaseModel):
            return InterviewPrepResult.model_validate(result.model_dump(mode="python"))
        return InterviewPrepResult.model_validate(result)

    @classmethod
    def _normalize_interview_prep_result(cls, result: InterviewPrepResult) -> InterviewPrepResult:
        return result.model_copy(
            update={
                "questions": [
                    cls._normalize_interview_question(question) for question in result.questions
                ],
                "weak_areas": [cls._normalize_text(item) for item in result.weak_areas],
                "star_hints": [cls._normalize_star_hint(hint) for hint in result.star_hints],
                "prep_summary": cls._normalize_text(result.prep_summary),
            }
        )

    @classmethod
    def _normalize_interview_question(cls, question: InterviewQuestion) -> InterviewQuestion:
        normalized_question = cls._normalize_question_text(question.question)
        normalized_rationale = cls._normalize_text(question.rationale)
        return question.model_copy(
            update={"question": normalized_question, "rationale": normalized_rationale}
        )

    @classmethod
    def _normalize_star_hint(cls, hint: StarHint) -> StarHint:
        topic = cls._normalize_text(hint.topic)
        situation = cls._normalize_text(hint.situation)
        task = cls._normalize_text(hint.task)
        action = cls._normalize_text(hint.action)
        result_text = cls._normalize_text(hint.result)

        if situation is None:
            situation = f"Use the CV example: {topic}."
        if task is None:
            task = "Describe the specific challenge or goal you were handling."
        if action is None:
            action = "Explain the steps you took and the tools you used."
        if result_text is None:
            result_text = "State the outcome or what changed, but do not invent a metric."

        return hint.model_copy(
            update={
                "topic": topic,
                "situation": situation,
                "task": task,
                "action": action,
                "result": result_text,
            }
        )

    @classmethod
    def _normalize_question_text(cls, question_text: str) -> str:
        normalized = cls._normalize_text(question_text) or question_text.strip()
        if normalized.endswith((".", "!")):
            normalized = normalized[:-1]
        if not normalized.endswith("?"):
            normalized = f"{normalized}?"
        return normalized

    @classmethod
    def _normalize_text(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = " ".join(value.split())
        for pattern, replacement in cls._TEXT_REPLACEMENTS:
            normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
        return normalized

    _TEXT_REPLACEMENTS: tuple[tuple[str, str], ...] = (
        (r"\bsql\b", "SQL"),
        (r"\bkpi\b", "KPI"),
        (r"\bcsv\b", "CSV"),
        (r"\bapi\b", "API"),
        (r"\bui\b", "UI"),
        (r"\bux\b", "UX"),
        (r"\bml\b", "ML"),
        (r"\betl\b", "ETL"),
        (r"\bbi\b", "BI"),
        (r"\btableau\b", "Tableau"),
        (r"\bairflow\b", "Airflow"),
    )

    @staticmethod
    def _build_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> str:
        return (
            "Generate interview preparation materials from the following analysis context.\n\n"
            f"{build_analysis_context_block(candidate_profile, parsed_document, job_description)}\n\n"
            f"MatchAnalysisResult JSON:\n{match_result.model_dump_json(indent=2)}"
        )

    @classmethod
    def _validate_interview_prep_mechanics(
        cls,
        result: InterviewPrepResult,
        match_result: MatchAnalysisResult,
    ) -> None:
        if not result.questions:
            raise InterviewPrepServiceError(
                "Interview prep must include at least one interview question."
            )
        if not result.weak_areas:
            raise InterviewPrepServiceError(
                "Interview prep must include at least one explicit weak area."
            )
        if len(result.star_hints) != 3:
            raise InterviewPrepServiceError("Interview prep must include exactly 3 STAR hints.")

        if match_result.missing_skills or match_result.partial_matches:
            skill_gap_questions = [
                question for question in result.questions if question.category == "skill_gap"
            ]
            if not skill_gap_questions:
                raise InterviewPrepServiceError(
                    "Interview prep must include at least one skill-gap question when gaps exist."
                )

    def _get_existing_interview_prep_path(
        self,
        session_id: str,
        *,
        run_id: str | None,
    ) -> str | None:
        try:
            session = self._session_store.get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionNotFoundError as exc:
            raise InterviewPrepServiceError(
                f"Session '{session_id}' does not exist for interview prep generation."
            ) from exc
        except SessionStoreError as exc:
            raise InterviewPrepServiceError(
                f"Session state could not be read for interview prep generation '{session_id}'."
            ) from exc

        session_dump = getattr(session, "model_dump", None)
        if callable(session_dump):
            data = session_dump(mode="python")
            if isinstance(data, dict):
                path = data.get("interview_prep_path")
                return path if isinstance(path, str) else None

        path = getattr(session, "interview_prep_path", None)
        return path if isinstance(path, str) else None

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial interview prep artifact: %s", path)


__all__ = ["InterviewPrepService"]
