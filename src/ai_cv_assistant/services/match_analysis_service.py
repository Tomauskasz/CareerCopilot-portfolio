"""Match analysis service combining embeddings and structured LLM explanations."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np
from pydantic import BaseModel, Field, ValidationError

from ai_cv_assistant.adapters.embedding_adapter import EmbeddingAdapter
from ai_cv_assistant.adapters.errors import EmbeddingAdapterError, OpenAIAdapterError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.base import ContractModel
from ai_cv_assistant.schemas.candidate import (
    CandidateProfile,
)
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.services.errors import MatchAnalysisPromptError, MatchAnalysisServiceError
from ai_cv_assistant.services.language_policy import (
    build_cv_language_instruction,
    normalize_unicode_text,
)
from ai_cv_assistant.services.persistence_protocols import (
    ArtifactPersistenceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.services.prompt_payloads import (
    build_analysis_context_block,
    dump_generation_parsed_document_prompt_json,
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


class RequirementExtractionResult(ContractModel):
    """Internal wrapper for structured requirement extraction."""

    requirements: list[RequirementItem] = Field(min_length=1)


class RequirementExplanation(ContractModel):
    """Internal explanation keyed by requirement identity."""

    requirement: RequirementItem
    explanation: str = Field(min_length=1)


class MatchExplanationResponse(ContractModel):
    """Internal structured explanation payload for deterministic matches."""

    matched_requirements: list[RequirementExplanation] = Field(default_factory=list)
    partial_matches: list[RequirementExplanation] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strongest_cv_evidence: list[str] = Field(default_factory=list)
    key_fit_points: list[str] = Field(default_factory=list)
    fit_summary: str = Field(min_length=1)


class SemanticMatchSnapshot(ContractModel):
    """Internal persisted snapshot of deterministic semantic scoring."""

    overall_match_score: int = Field(ge=0, le=100)
    matched_requirements: list[RequirementMatch] = Field(default_factory=list)
    partial_matches: list[RequirementMatch] = Field(default_factory=list)
    unmatched_requirements: list[RequirementItem] = Field(default_factory=list)
    strongest_cv_evidence: list[str] = Field(default_factory=list)


class StructuredGeneratorProtocol(Protocol):
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[BaseModel],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> BaseModel: ...


class EmbeddingServiceProtocol(Protocol):
    def embed_texts(self, texts: list[str]) -> np.ndarray: ...

    def cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float: ...


class MatchAnalysisService:
    """Compare the shared parsed CV and candidate profile against a target job description."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "match_explainer.md"
    MATCH_THRESHOLD = 70
    PARTIAL_THRESHOLD = 45
    IMPORTANCE_WEIGHTS = {"required": 1.0, "preferred": 0.75, "optional": 0.5}

    def __init__(
        self,
        llm_generator: StructuredGeneratorProtocol | None = None,
        embedding_adapter: EmbeddingServiceProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._llm_generator = llm_generator or OpenAIAdapter(settings=self._settings)
        self._embedding_adapter = embedding_adapter or EmbeddingAdapter(settings=self._settings)
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )

    def extract_requirements(
        self,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
    ) -> list[RequirementItem]:
        """Extract typed job requirements from a parsed job description."""

        prompt_text = self._load_prompt()
        input_text = self._build_requirement_input(job_description)
        instructions = self._build_requirement_instructions(
            prompt_text,
            parsed_document,
            job_description,
        )
        try:
            log_prompt_telemetry(
                logger=logger,
                settings=self._settings,
                operation="match_analysis.extract_requirements",
                input_text=input_text,
                instructions=instructions,
                schema_name=RequirementExtractionResult.__name__,
            )
            raw_result = self._llm_generator.generate_structured(
                input_text=input_text,
                text_format=RequirementExtractionResult,
                instructions=instructions,
            )
            extracted = self._coerce_requirement_result(raw_result)
            return extracted.requirements
        except (OpenAIAdapterError, ValidationError) as exc:
            raise MatchAnalysisServiceError("Failed to extract job requirements.") from exc

    def compute_semantic_matches(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        requirements: Sequence[RequirementItem],
    ) -> tuple[
        list[RequirementMatch], list[RequirementMatch], list[RequirementItem], list[str], int
    ]:
        """Compute deterministic semantic match scores from embeddings."""

        evidence_texts = self._build_candidate_evidence(candidate_profile, parsed_document)
        if not evidence_texts:
            raise MatchAnalysisServiceError(
                "Candidate profile does not contain enough evidence for match analysis."
            )
        if not requirements:
            raise MatchAnalysisServiceError(
                "Match analysis requires at least one extracted requirement."
            )

        requirement_embeddings, evidence_embeddings = self._match_embeddings(
            requirements,
            evidence_texts,
        )
        similarity_matrix = self._cosine_similarity_matrix(
            requirement_embeddings=requirement_embeddings,
            evidence_embeddings=evidence_embeddings,
        )

        matched, partial, unmatched, strongest_evidence_candidates, weighted_scores = (
            self._classify_semantic_requirement_matches(
                requirements, evidence_texts, similarity_matrix
            )
        )
        strongest_cv_evidence = self._top_unique_evidence(strongest_evidence_candidates)
        overall_match_score = self._compute_overall_score(weighted_scores)
        return matched, partial, unmatched, strongest_cv_evidence, overall_match_score

    def _match_embeddings(
        self,
        requirements: Sequence[RequirementItem],
        evidence_texts: Sequence[str],
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return requirement and evidence embedding matrices for match scoring."""

        try:
            requirement_texts = [requirement.requirement for requirement in requirements]
            all_embeddings = self._embedding_adapter.embed_texts(
                [*requirement_texts, *evidence_texts]
            )
        except EmbeddingAdapterError as exc:
            raise MatchAnalysisServiceError("Failed to compute semantic match embeddings.") from exc

        requirement_count = len(requirements)
        if all_embeddings.shape[0] != requirement_count + len(evidence_texts):
            raise MatchAnalysisServiceError(
                "Embedding adapter returned an unexpected number of embedding rows."
            )
        return all_embeddings[:requirement_count], all_embeddings[requirement_count:]

    def _classify_semantic_requirement_matches(
        self,
        requirements: Sequence[RequirementItem],
        evidence_texts: Sequence[str],
        similarity_matrix: np.ndarray,
    ) -> tuple[
        list[RequirementMatch],
        list[RequirementMatch],
        list[RequirementItem],
        list[tuple[int, str]],
        list[tuple[int, float]],
    ]:
        """Classify requirement matches and collect scoring evidence."""

        matched: list[RequirementMatch] = []
        partial: list[RequirementMatch] = []
        unmatched: list[RequirementItem] = []
        strongest_evidence_candidates: list[tuple[int, str]] = []
        weighted_scores: list[tuple[int, float]] = []

        for index, requirement in enumerate(requirements):
            score, evidence_text = self._best_evidence_for_requirement(
                index,
                evidence_texts,
                similarity_matrix,
            )
            requirement_match = RequirementMatch(
                requirement=requirement,
                match_score=score,
                matched=score >= self.MATCH_THRESHOLD,
                evidence=[evidence_text] if evidence_text else [],
            )
            weighted_scores.append((score, self.IMPORTANCE_WEIGHTS[requirement.importance]))
            self._bucket_requirement_match(
                requirement,
                requirement_match,
                evidence_text,
                matched=matched,
                partial=partial,
                unmatched=unmatched,
                strongest_evidence_candidates=strongest_evidence_candidates,
            )

        return matched, partial, unmatched, strongest_evidence_candidates, weighted_scores

    def _bucket_requirement_match(
        self,
        requirement: RequirementItem,
        requirement_match: RequirementMatch,
        evidence_text: str | None,
        *,
        matched: list[RequirementMatch],
        partial: list[RequirementMatch],
        unmatched: list[RequirementItem],
        strongest_evidence_candidates: list[tuple[int, str]],
    ) -> None:
        """Append one requirement match to the appropriate match bucket."""

        score = requirement_match.match_score
        if score >= self.MATCH_THRESHOLD:
            matched.append(requirement_match)
            if evidence_text:
                strongest_evidence_candidates.append((score, evidence_text))
            return
        if score >= self.PARTIAL_THRESHOLD:
            partial.append(requirement_match)
            if evidence_text:
                strongest_evidence_candidates.append((score, evidence_text))
            return
        unmatched.append(requirement)

    def build_match_result(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        matched_requirements: list[RequirementMatch],
        partial_matches: list[RequirementMatch],
        unmatched_requirements: list[RequirementItem],
        strongest_cv_evidence: list[str],
        overall_match_score: int,
    ) -> MatchAnalysisResult:
        """Use the LLM to explain deterministic semantic match results."""

        prompt_text = self._load_prompt()
        input_text = self._build_explanation_input(
            candidate_profile=candidate_profile,
            parsed_document=parsed_document,
            job_description=job_description,
            matched_requirements=matched_requirements,
            partial_matches=partial_matches,
            unmatched_requirements=unmatched_requirements,
            strongest_cv_evidence=strongest_cv_evidence,
            overall_match_score=overall_match_score,
        )
        instructions = self._build_explanation_instructions(
            prompt_text,
            parsed_document,
            job_description,
        )
        try:
            log_prompt_telemetry(
                logger=logger,
                settings=self._settings,
                operation="match_analysis.build_match_result",
                input_text=input_text,
                instructions=instructions,
                schema_name=MatchExplanationResponse.__name__,
            )
            raw_response = self._llm_generator.generate_structured(
                input_text=input_text,
                text_format=MatchExplanationResponse,
                instructions=instructions,
            )
            explanation_response = self._coerce_explanation_response(raw_response)
        except (OpenAIAdapterError, ValidationError) as exc:
            raise MatchAnalysisServiceError(
                "Failed to build the match analysis explanation."
            ) from exc

        explained_matched = self._apply_explanations(
            matched_requirements,
            explanation_response.matched_requirements,
        )
        explained_partial = self._apply_explanations(
            partial_matches,
            explanation_response.partial_matches,
        )

        missing_skills = (
            self._filter_supported_missing_skills(
                unmatched_requirements,
                explanation_response.missing_skills,
            )
            if explanation_response.missing_skills
            else [requirement.requirement for requirement in unmatched_requirements]
        )
        strongest_evidence = (
            self._filter_supported_evidence(
                strongest_cv_evidence,
                explanation_response.strongest_cv_evidence,
            )
            if explanation_response.strongest_cv_evidence
            else strongest_cv_evidence
        )

        return MatchAnalysisResult(
            overall_match_score=overall_match_score,
            matched_requirements=explained_matched,
            partial_matches=explained_partial,
            missing_skills=missing_skills,
            strongest_cv_evidence=strongest_evidence,
            key_fit_points=explanation_response.key_fit_points,
            fit_summary=explanation_response.fit_summary,
        )

    def run_match_analysis(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        session_id: str,
        run_id: str | None = None,
    ) -> MatchAnalysisResult:
        """Run the full requirement extraction, semantic matching, and persistence flow."""

        logger.info("Session %s: running match analysis", session_id)
        existing_match_path = self._get_existing_match_path(session_id, run_id=run_id)
        artifact_path: Path | None = None

        try:
            logger.info("Session %s: extracting role requirements", session_id)
            requirements = self.extract_requirements(parsed_document, job_description)
            logger.info(
                "Session %s: computing semantic matches across %s requirements",
                session_id,
                len(requirements),
            )
            matched, partial, unmatched, strongest_evidence, overall_score = (
                self.compute_semantic_matches(
                    candidate_profile,
                    parsed_document,
                    requirements,
                )
            )
            self._artifact_store.save_json_artifact(
                session_id,
                "match_requirements",
                RequirementExtractionResult(requirements=list(requirements)),
                run_id=run_id,
            )
            self._artifact_store.save_json_artifact(
                session_id,
                "match_semantic_snapshot",
                SemanticMatchSnapshot(
                    overall_match_score=overall_score,
                    matched_requirements=matched,
                    partial_matches=partial,
                    unmatched_requirements=unmatched,
                    strongest_cv_evidence=strongest_evidence,
                ),
                run_id=run_id,
            )
            logger.info("Session %s: generating match explanations", session_id)
            result = self.build_match_result(
                candidate_profile,
                parsed_document,
                job_description,
                matched,
                partial,
                unmatched,
                strongest_evidence,
                overall_score,
            )
            artifact_path = self._artifact_store.save_json_artifact(
                session_id,
                "match_analysis",
                result,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {"match_analysis_path": str(artifact_path)},
                expected_active_run_id=run_id,
            )
            logger.info(
                "Session %s: match analysis ready with overall score %s",
                session_id,
                result.overall_match_score,
            )
            return result
        except (ArtifactStoreError, SessionStoreError) as exc:
            if artifact_path is not None and str(artifact_path) != existing_match_path:
                self._cleanup_file(artifact_path)
            raise MatchAnalysisServiceError(
                f"Failed to generate match analysis for session '{session_id}'."
            ) from exc

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise MatchAnalysisPromptError(
                f"Match analysis prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise MatchAnalysisPromptError(
                f"Match analysis prompt at '{self._prompt_path}' is empty."
            )
        return prompt_text

    @staticmethod
    def _build_requirement_instructions(
        prompt_text: str,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
    ) -> str:
        return (
            f"{prompt_text}\n\n"
            "Current task: extract job requirements from the provided parsed job description. "
            f"{build_cv_language_instruction(parsed_cv=parsed_document, job_description=job_description)} "
            "Normalize requirement wording for that output language while keeping quoted evidence "
            "terms verbatim when needed. "
            "Return only a RequirementExtractionResult."
        )

    @staticmethod
    def _build_explanation_instructions(
        prompt_text: str,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
    ) -> str:
        return (
            f"{prompt_text}\n\n"
            "Current task: explain precomputed semantic matches without changing the "
            "provided scores, requirement groupings, or evidence. "
            "Treat the CandidateProfile as summary context only. When it conflicts with the "
            "parsed CV or provided evidence strings, the parsed CV wins. "
            f"{build_cv_language_instruction(parsed_cv=parsed_document, job_description=job_description)} "
            "Return only "
            "a MatchExplanationResponse."
        )

    @staticmethod
    def _build_requirement_input(job_description: ParsedDocument) -> str:
        return (
            "Extract normalized job requirements from the following parsed job description.\n\n"
            "Parsed job description JSON:\n"
            f"{dump_generation_parsed_document_prompt_json(job_description)}"
        )

    @staticmethod
    def _build_explanation_input(
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        matched_requirements: list[RequirementMatch],
        partial_matches: list[RequirementMatch],
        unmatched_requirements: list[RequirementItem],
        strongest_cv_evidence: list[str],
        overall_match_score: int,
    ) -> str:
        payload = {
            "overall_match_score": overall_match_score,
            "matched_requirements": [
                requirement.model_dump(mode="json") for requirement in matched_requirements
            ],
            "partial_matches": [
                requirement.model_dump(mode="json") for requirement in partial_matches
            ],
            "unmatched_requirements": [
                requirement.model_dump(mode="json") for requirement in unmatched_requirements
            ],
            "strongest_cv_evidence": strongest_cv_evidence,
        }
        payload_json = MatchAnalysisService._to_pretty_json(payload)
        source_backed_evidence = MatchAnalysisService._to_pretty_json(
            MatchAnalysisService._build_candidate_evidence(candidate_profile, parsed_document)
        )
        return (
            "Explain the following precomputed semantic match analysis.\n\n"
            f"{build_analysis_context_block(candidate_profile, parsed_document, job_description)}\n\n"
            f"Source-backed candidate evidence JSON:\n{source_backed_evidence}\n\n"
            f"Precomputed semantic match payload JSON:\n{payload_json}"
        )

    @staticmethod
    def _to_pretty_json(payload: object) -> str:
        return json.dumps(payload, indent=2, ensure_ascii=False)

    @staticmethod
    def _coerce_requirement_result(result: object) -> RequirementExtractionResult:
        if isinstance(result, RequirementExtractionResult):
            return result
        if isinstance(result, BaseModel):
            return RequirementExtractionResult.model_validate(result.model_dump(mode="python"))
        if isinstance(result, Sequence) and not isinstance(result, str | bytes | bytearray):
            return RequirementExtractionResult(
                requirements=[RequirementItem.model_validate(item) for item in result]
            )
        return RequirementExtractionResult.model_validate(result)

    @staticmethod
    def _coerce_explanation_response(result: object) -> MatchExplanationResponse:
        if isinstance(result, MatchExplanationResponse):
            return result
        if isinstance(result, BaseModel):
            return MatchExplanationResponse.model_validate(result.model_dump(mode="python"))
        return MatchExplanationResponse.model_validate(result)

    def _get_existing_match_path(self, session_id: str, *, run_id: str | None) -> str | None:
        try:
            session = self._session_store.get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionNotFoundError as exc:
            raise MatchAnalysisServiceError(
                f"Session '{session_id}' does not exist for match analysis generation."
            ) from exc
        except SessionStoreError as exc:
            raise MatchAnalysisServiceError(
                f"Session state could not be read for match analysis generation '{session_id}'."
            ) from exc

        session_dump = getattr(session, "model_dump", None)
        if callable(session_dump):
            data = session_dump(mode="python")
            if isinstance(data, dict):
                path = data.get("match_analysis_path")
                return path if isinstance(path, str) else None

        path = getattr(session, "match_analysis_path", None)
        return path if isinstance(path, str) else None

    def _best_evidence_for_requirement(
        self,
        requirement_index: int,
        evidence_texts: Sequence[str],
        similarity_matrix: np.ndarray,
    ) -> tuple[int, str | None]:
        if not evidence_texts:
            return 0, None

        similarities = similarity_matrix[requirement_index]
        best_index = int(np.argmax(similarities))
        score = self._similarity_to_score(float(similarities[best_index]))
        return score, evidence_texts[best_index]

    @staticmethod
    def _cosine_similarity_matrix(
        *,
        requirement_embeddings: np.ndarray,
        evidence_embeddings: np.ndarray,
    ) -> np.ndarray:
        if requirement_embeddings.ndim != 2 or evidence_embeddings.ndim != 2:
            raise MatchAnalysisServiceError("Failed to score semantic similarity.")
        if requirement_embeddings.shape[1] != evidence_embeddings.shape[1]:
            raise MatchAnalysisServiceError("Failed to score semantic similarity.")
        if requirement_embeddings.shape[0] == 0 or evidence_embeddings.shape[0] == 0:
            raise MatchAnalysisServiceError("Failed to score semantic similarity.")

        requirement_norms = np.linalg.norm(requirement_embeddings, axis=1, keepdims=True)
        evidence_norms = np.linalg.norm(evidence_embeddings, axis=1, keepdims=True)
        if np.any(requirement_norms == 0.0) or np.any(evidence_norms == 0.0):
            raise MatchAnalysisServiceError("Failed to score semantic similarity.")

        normalized_requirements = requirement_embeddings / requirement_norms
        normalized_evidence = evidence_embeddings / evidence_norms
        return normalized_requirements @ normalized_evidence.T

    @classmethod
    def _compute_overall_score(cls, weighted_scores: Sequence[tuple[int, float]]) -> int:
        total_weight = sum(weight for _, weight in weighted_scores)
        if total_weight == 0:
            raise MatchAnalysisServiceError("Match analysis requires at least one weighted score.")
        weighted_sum = sum(score * weight for score, weight in weighted_scores)
        return int(round(weighted_sum / total_weight))

    @staticmethod
    def _similarity_to_score(similarity: float) -> int:
        normalized = max(0.0, min(1.0, similarity))
        return int(round(normalized * 100))

    @staticmethod
    def _top_unique_evidence(evidence_candidates: Sequence[tuple[int, str]]) -> list[str]:
        unique: list[str] = []
        seen: set[str] = set()
        for _, evidence in sorted(evidence_candidates, key=lambda item: item[0], reverse=True):
            normalized_evidence = normalize_unicode_text(evidence)
            if normalized_evidence not in seen:
                unique.append(evidence)
                seen.add(normalized_evidence)
        return unique

    @staticmethod
    def _requirement_key(requirement: RequirementItem) -> str:
        return "::".join(
            [
                normalize_unicode_text(requirement.requirement),
                normalize_unicode_text(requirement.category or ""),
                requirement.importance,
            ]
        )

    def _apply_explanations(
        self,
        matches: Sequence[RequirementMatch],
        explanations: Sequence[RequirementExplanation],
    ) -> list[RequirementMatch]:
        explanation_map = {
            self._requirement_key(explanation.requirement): explanation.explanation
            for explanation in explanations
        }
        explained_matches: list[RequirementMatch] = []
        for match in matches:
            explanation = explanation_map.get(self._requirement_key(match.requirement))
            if explanation is None:
                raise MatchAnalysisServiceError(
                    "Match explanation output omitted one or more requirement explanations."
                )
            explained_matches.append(match.model_copy(update={"explanation": explanation}))
        return explained_matches

    @staticmethod
    def _build_candidate_evidence(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
    ) -> list[str]:
        # Parsed CV text is the authoritative semantic-evidence source. CandidateProfile is a
        # lossy summary and must not contribute profile-only facts that cannot be traced back to
        # source text.
        _ = candidate_profile
        return MatchAnalysisService._dedupe_evidence(
            MatchAnalysisService._parsed_document_evidence(parsed_document)
        )

    @staticmethod
    def _parsed_document_evidence(parsed_document: ParsedDocument) -> list[str]:
        evidence: list[str] = []
        for line in parsed_document.raw_text.splitlines():
            normalized = line.strip()
            if MatchAnalysisService._is_meaningful_evidence_line(normalized):
                evidence.append(normalized)
        return evidence

    @staticmethod
    def _is_meaningful_evidence_line(line: str) -> bool:
        if len(line) >= 20:
            return True
        tokens = [
            token for token in re.split(r"\s+", line) if any(char.isalnum() for char in token)
        ]
        return len(tokens) >= 2 and sum(char.isalnum() for char in line) >= 8

    @staticmethod
    def _dedupe_evidence(evidence: Sequence[str]) -> list[str]:
        unique: list[str] = []
        seen: set[str] = set()
        for item in evidence:
            normalized = item.strip()
            normalized_key = normalize_unicode_text(normalized)
            if normalized and normalized_key not in seen:
                unique.append(normalized)
                seen.add(normalized_key)
        return unique

    @staticmethod
    def _filter_supported_evidence(
        allowed_evidence: Sequence[str],
        proposed_evidence: Sequence[str],
    ) -> list[str]:
        allowed = {normalize_unicode_text(evidence): evidence for evidence in allowed_evidence}
        filtered: list[str] = []
        seen: set[str] = set()
        for evidence in proposed_evidence:
            normalized_evidence = normalize_unicode_text(evidence)
            allowed_match = allowed.get(normalized_evidence)
            if allowed_match is not None and normalized_evidence not in seen:
                filtered.append(allowed_match)
                seen.add(normalized_evidence)
        return filtered or list(allowed_evidence)

    @staticmethod
    def _filter_supported_missing_skills(
        unmatched_requirements: Sequence[RequirementItem],
        proposed_missing_skills: Sequence[str],
    ) -> list[str]:
        allowed = {
            normalize_unicode_text(requirement.requirement): requirement.requirement
            for requirement in unmatched_requirements
        }
        filtered: list[str] = []
        seen: set[str] = set()
        for skill in proposed_missing_skills:
            normalized_skill = normalize_unicode_text(skill)
            allowed_match = allowed.get(normalized_skill)
            if allowed_match is not None and normalized_skill not in seen:
                filtered.append(allowed_match)
                seen.add(normalized_skill)
        return filtered or [requirement.requirement for requirement in unmatched_requirements]

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial match analysis artifact: %s", path)


__all__ = ["MatchAnalysisService"]
