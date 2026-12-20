"""Story bank generation service backed by a structured LLM prompt."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem, ProjectItem
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.interview import InterviewPrepResult, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementMatch
from ai_cv_assistant.schemas.story_bank import (
    StoryBankGenerationPackage,
    StoryBankResult,
    StoryCard,
    StoryEvidenceReference,
    StoryStar,
)
from ai_cv_assistant.services.errors import StoryBankPromptError, StoryBankServiceError
from ai_cv_assistant.services.language_policy import build_cv_language_instruction
from ai_cv_assistant.services.prompt_payloads import build_analysis_context_block

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _EvidenceAnchor:
    excerpt: str
    source_type: str
    source_label: str | None
    candidate_facing: bool


@dataclass(frozen=True)
class _EvidenceCluster:
    label: str
    cluster_type: str
    theme_hint: str
    use_case_hints: tuple[str, ...]
    skills: tuple[str, ...]
    requirements: tuple[str, ...]
    star_hint: dict[str, str]
    evidence: tuple[_EvidenceAnchor, ...]


class StoryBankGeneratorProtocol(Protocol):
    """Generate structured story-bank outputs from prompt inputs."""

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[StoryBankResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> StoryBankResult:
        """Return a structured story-bank result for the supplied prompt."""
        ...


class StoryBankService:
    """Generate grounded reusable story cards from CV analysis context."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "story_bank.md"
    _MIN_PARSED_LINE_LENGTH = 32
    _MAX_PARSED_LINE_CLUSTERS = 8
    _WEAK_EVIDENCE_NOTE = (
        "Keep this story framed narrowly around the cited evidence. Broader ownership, scale, "
        "or outcome claims are not explicit in the source."
    )
    _TEXT_REPLACEMENTS: tuple[tuple[str, str], ...] = (
        (r"\bsql\b", "SQL"),
        (r"\bkpi\b", "KPI"),
        (r"\betl\b", "ETL"),
        (r"\bapi\b", "API"),
        (r"\bui\b", "UI"),
        (r"\bux\b", "UX"),
        (r"\bai\b", "AI"),
    )

    def __init__(
        self,
        story_bank_generator: StoryBankGeneratorProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        """Initialize the story-bank service and its backing dependencies."""

        self._settings = settings or AppSettings()
        self._story_bank_generator = story_bank_generator or OpenAIAdapter(settings=self._settings)
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )
        self._attempt_limit = self._settings.retries + 1

    def generate_story_bank(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        *,
        interview_prep_result: InterviewPrepResult | None = None,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
    ) -> StoryBankGenerationPackage:
        """Generate grounded story cards from shared analysis context."""

        prompt_text = self._load_prompt()
        evidence_clusters = self._build_evidence_clusters(
            candidate_profile,
            parsed_document,
            match_result,
            interview_prep_result,
            job_description,
        )
        input_text = self._build_input_text(
            candidate_profile,
            parsed_document,
            match_result,
            evidence_clusters,
            interview_prep_result=interview_prep_result,
            job_description=job_description,
        )

        current_revision_feedback = revision_feedback
        for attempt in range(1, self._attempt_limit + 1):
            instructions = self._build_generation_instructions(
                prompt_text,
                parsed_document,
                job_description,
                revision_feedback=current_revision_feedback,
            )
            try:
                raw_result = self._story_bank_generator.generate_structured(
                    input_text=input_text,
                    text_format=StoryBankResult,
                    instructions=instructions,
                )
                result = self._coerce_story_bank_result(raw_result)
            except (OpenAIResponseFormatError, ValidationError) as exc:
                raise StoryBankServiceError(
                    f"Failed to generate a valid story bank: {exc}"
                ) from exc
            except OpenAIAdapterError as exc:
                raise StoryBankServiceError(f"Failed to generate story bank: {exc}") from exc

            normalized_result, warnings = self._normalize_story_bank_result(
                result,
                evidence_clusters,
                parsed_document,
            )
            if not warnings or attempt >= self._attempt_limit:
                return StoryBankGenerationPackage(story_bank=normalized_result, warnings=warnings)
            current_revision_feedback = self._build_revision_feedback(
                current_revision_feedback, warnings
            )

        raise StoryBankServiceError("Failed to generate a story bank.")

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise StoryBankPromptError(
                f"Story bank prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise StoryBankPromptError(f"Story bank prompt at '{self._prompt_path}' is empty.")
        return prompt_text

    @staticmethod
    def _coerce_story_bank_result(result: object) -> StoryBankResult:
        if isinstance(result, StoryBankResult):
            return result
        if isinstance(result, BaseModel):
            return StoryBankResult.model_validate(result.model_dump(mode="python"))
        return StoryBankResult.model_validate(result)

    @staticmethod
    def _build_generation_instructions(
        prompt_text: str,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        *,
        revision_feedback: str | None,
    ) -> str:
        instructions = (
            f"{prompt_text}\n\n"
            f"{build_cv_language_instruction(parsed_cv=parsed_document, job_description=job_description)} "
            "Generate a grounded `StoryBankResult` while keeping copied source snippets "
            "verbatim when explicitly quoted."
        )
        if revision_feedback is None:
            return instructions
        return (
            f"{instructions}\n\n"
            "Revision pass: correct any unsupported or inflated framing. If the evidence is "
            "thin, narrow the framing, add a confidence note, or omit the card instead of "
            "guessing.\n"
            f"Revision feedback:\n{revision_feedback}"
        )

    @staticmethod
    def _build_input_text(
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        evidence_clusters: list[_EvidenceCluster],
        *,
        interview_prep_result: InterviewPrepResult | None,
        job_description: ParsedDocument | None,
    ) -> str:
        clusters_payload = [
            {
                "label": cluster.label,
                "cluster_type": cluster.cluster_type,
                "theme_hint": cluster.theme_hint,
                "use_case_hints": list(cluster.use_case_hints),
                "skills": list(cluster.skills),
                "requirements": list(cluster.requirements),
                "star_hint": cluster.star_hint,
                "evidence": [
                    {
                        "excerpt": anchor.excerpt,
                        "source_type": anchor.source_type,
                        "source_label": anchor.source_label,
                        "candidate_facing": anchor.candidate_facing,
                    }
                    for anchor in cluster.evidence
                ],
            }
            for cluster in evidence_clusters
        ]
        interview_payload = (
            interview_prep_result.model_dump(mode="python")
            if interview_prep_result is not None
            else None
        )
        return (
            "Generate a reusable story bank from the following grounded analysis context.\n\n"
            f"{build_analysis_context_block(candidate_profile, parsed_document, job_description)}\n\n"
            f"MatchAnalysisResult JSON:\n{match_result.model_dump_json(indent=2)}\n\n"
            "Optional InterviewPrepResult JSON:\n"
            f"{json.dumps(interview_payload, indent=2, ensure_ascii=False)}\n\n"
            "Evidence clusters JSON:\n"
            f"{json.dumps(clusters_payload, indent=2, ensure_ascii=False)}"
        )

    @classmethod
    def _normalize_story_bank_result(
        cls,
        result: StoryBankResult,
        evidence_clusters: list[_EvidenceCluster],
        parsed_document: ParsedDocument,
    ) -> tuple[StoryBankResult, list[str]]:
        anchor_catalog = cls._build_anchor_catalog(evidence_clusters)
        warnings: list[str] = []
        normalized_cards: list[StoryCard] = []
        for card in result.cards:
            normalized_card, card_warnings = cls._normalize_story_card(
                card,
                anchor_catalog,
                parsed_document,
            )
            normalized_cards.append(normalized_card)
            warnings.extend(card_warnings)
        return (
            result.model_copy(
                update={
                    "overview": cls._normalize_text(result.overview) or result.overview,
                    "cards": normalized_cards,
                }
            ),
            cls._dedupe_warnings(warnings),
        )

    @classmethod
    def _normalize_story_card(
        cls,
        card: StoryCard,
        anchor_catalog: dict[str, _EvidenceAnchor],
        parsed_document: ParsedDocument,
    ) -> tuple[StoryCard, list[str]]:
        normalized_evidence, warnings = cls._normalize_story_evidence(
            card.source_evidence,
            anchor_catalog,
            parsed_document,
        )

        confidence_note = cls._normalize_text(card.confidence_note)
        if cls._needs_conservative_confidence_note(normalized_evidence) and confidence_note is None:
            confidence_note = cls._WEAK_EVIDENCE_NOTE
        if not any(anchor.source_type != "job_description" for anchor in normalized_evidence):
            warnings.append(
                f"Story card '{card.title}' only retained job-description evidence after "
                "normalization."
            )

        return card.model_copy(
            update={
                "title": cls._normalize_text(card.title) or card.title,
                "theme": cls._normalize_text(card.theme) or card.theme,
                "summary": cls._normalize_text(card.summary) or card.summary,
                "star": cls._normalize_story_star(card.star),
                "skills_supported": cls._dedupe_normalized_strings(card.skills_supported),
                "requirements_supported": cls._dedupe_normalized_strings(
                    card.requirements_supported
                ),
                "best_use_cases": list(dict.fromkeys(card.best_use_cases)),
                "source_evidence": normalized_evidence,
                "confidence_note": confidence_note,
            }
        ), warnings

    @classmethod
    def _normalize_story_star(cls, star: StoryStar) -> StoryStar:
        return star.model_copy(
            update={
                "situation": cls._normalize_text(star.situation),
                "task": cls._normalize_text(star.task),
                "action": cls._normalize_text(star.action),
                "result": cls._normalize_text(star.result),
            }
        )

    @classmethod
    def _normalize_story_evidence(
        cls,
        evidence_refs: list[StoryEvidenceReference],
        anchor_catalog: dict[str, _EvidenceAnchor],
        parsed_document: ParsedDocument,
    ) -> tuple[list[StoryEvidenceReference], list[str]]:
        normalized_refs: list[StoryEvidenceReference] = []
        warnings: list[str] = []
        seen: set[tuple[str, str, str | None]] = set()
        for evidence_ref in evidence_refs:
            normalized_excerpt = cls._normalize_text(evidence_ref.excerpt)
            if normalized_excerpt is None:
                continue
            anchor = cls._resolve_anchor(normalized_excerpt, anchor_catalog, parsed_document)
            if anchor is None:
                warnings.append(
                    f"Story evidence excerpt is not grounded in the supplied source context: '{normalized_excerpt}'"
                )
                anchor = _EvidenceAnchor(
                    excerpt=normalized_excerpt,
                    source_type=evidence_ref.source_type,
                    source_label=evidence_ref.source_label,
                    candidate_facing=True,
                )
            resolved = StoryEvidenceReference(
                excerpt=anchor.excerpt,
                source_type=anchor.source_type,
                source_label=anchor.source_label,
            )
            key = (resolved.excerpt, resolved.source_type, resolved.source_label)
            if key in seen:
                continue
            seen.add(key)
            normalized_refs.append(resolved)

        if not normalized_refs:
            warnings.append("Story cards must include at least one evidence anchor.")
            return evidence_refs, cls._dedupe_warnings(warnings)
        return normalized_refs, cls._dedupe_warnings(warnings)

    @classmethod
    def _resolve_anchor(
        cls,
        excerpt: str,
        anchor_catalog: dict[str, _EvidenceAnchor],
        parsed_document: ParsedDocument,
    ) -> _EvidenceAnchor | None:
        normalized_excerpt = cls._normalize_lookup_key(excerpt)
        direct_match = anchor_catalog.get(normalized_excerpt)
        if direct_match is not None:
            return direct_match

        parsed_cv_line_match = cls._match_parsed_cv_line(parsed_document, excerpt)
        if parsed_cv_line_match is not None:
            return parsed_cv_line_match

        return None

    @staticmethod
    def _build_revision_feedback(previous_feedback: str | None, warnings: list[str]) -> str:
        payload = {
            "failure_type": "grounding_validation",
            "warnings": warnings,
            "correction_principles": [
                "Keep every cited excerpt grounded in the supplied CV or job description context.",
                "If an excerpt cannot be anchored, rewrite it conservatively or omit the card.",
                "Prefer narrower framing over unsupported escalation.",
            ],
        }
        if previous_feedback is not None:
            payload["prior_feedback"] = previous_feedback
        return "Corrective retry brief JSON:\n" + json.dumps(payload, indent=2, ensure_ascii=False)

    @classmethod
    def _match_parsed_cv_line(
        cls,
        parsed_document: ParsedDocument,
        excerpt: str,
    ) -> _EvidenceAnchor | None:
        excerpt_key = cls._normalize_lookup_key(excerpt)
        for line in parsed_document.raw_text.splitlines():
            normalized_line = cls._normalize_text(line)
            if normalized_line is None:
                continue
            if cls._normalize_lookup_key(normalized_line) != excerpt_key:
                continue
            return _EvidenceAnchor(
                excerpt=normalized_line,
                source_type="parsed_cv",
                source_label=parsed_document.document_metadata.source_name,
                candidate_facing=True,
            )
        return None

    @classmethod
    def _build_anchor_catalog(
        cls,
        evidence_clusters: list[_EvidenceCluster],
    ) -> dict[str, _EvidenceAnchor]:
        anchor_catalog: dict[str, _EvidenceAnchor] = {}
        for cluster in evidence_clusters:
            for anchor in cluster.evidence:
                key = cls._normalize_lookup_key(anchor.excerpt)
                anchor_catalog.setdefault(key, anchor)
        return anchor_catalog

    @classmethod
    def _needs_conservative_confidence_note(
        cls,
        evidence_refs: list[StoryEvidenceReference],
    ) -> bool:
        candidate_sources = [
            evidence for evidence in evidence_refs if evidence.source_type != "job_description"
        ]
        return len(candidate_sources) == 1

    @classmethod
    def _build_evidence_clusters(
        cls,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        interview_prep_result: InterviewPrepResult | None,
        job_description: ParsedDocument | None,
    ) -> list[_EvidenceCluster]:
        clusters: list[_EvidenceCluster] = []
        for experience in candidate_profile.experience:
            cluster = cls._build_experience_cluster(experience, match_result, job_description)
            if cluster is not None:
                clusters.append(cluster)
        for project in candidate_profile.projects:
            cluster = cls._build_project_cluster(project, match_result, job_description)
            if cluster is not None:
                clusters.append(cluster)
        if interview_prep_result is not None:
            for hint in interview_prep_result.star_hints:
                cluster = cls._build_star_hint_cluster(hint, match_result, job_description)
                if cluster is not None:
                    clusters.append(cluster)
        clusters.extend(cls._build_match_clusters(match_result, job_description))
        clusters.extend(cls._build_parsed_cv_clusters(parsed_document))
        return cls._dedupe_clusters(clusters)

    @classmethod
    def _build_experience_cluster(
        cls,
        experience: ExperienceItem,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> _EvidenceCluster | None:
        evidence = cls._build_anchors(
            [
                experience.source_excerpt,
                *experience.field_source_excerpts.values(),
                *experience.achievements,
            ],
            source_type="experience",
            source_label=f"{experience.role} at {experience.company}",
            candidate_facing=True,
        )
        if not evidence:
            return None
        requirements = cls._related_requirements(match_result, evidence)
        return _EvidenceCluster(
            label=f"{experience.role} at {experience.company}",
            cluster_type="experience",
            theme_hint=experience.role,
            use_case_hints=("behavioral_interview", "recruiter_screen", "cv_summary"),
            skills=tuple(cls._dedupe_normalized_strings(experience.skills)),
            requirements=requirements,
            star_hint={},
            evidence=evidence + cls._job_description_anchor(job_description),
        )

    @classmethod
    def _build_project_cluster(
        cls,
        project: ProjectItem,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> _EvidenceCluster | None:
        evidence = cls._build_anchors(
            [
                project.source_excerpt,
                *project.field_source_excerpts.values(),
                *project.technology_source_excerpts.values(),
                project.description,
            ],
            source_type="project",
            source_label=project.name,
            candidate_facing=True,
        )
        if not evidence:
            return None
        requirements = cls._related_requirements(match_result, evidence)
        return _EvidenceCluster(
            label=project.name,
            cluster_type="project",
            theme_hint=project.role or "Project delivery",
            use_case_hints=("behavioral_interview", "cover_letter", "cv_summary"),
            skills=tuple(cls._dedupe_normalized_strings(project.technologies)),
            requirements=requirements,
            star_hint={},
            evidence=evidence + cls._job_description_anchor(job_description),
        )

    @classmethod
    def _build_star_hint_cluster(
        cls,
        hint: StarHint,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> _EvidenceCluster | None:
        evidence = cls._build_anchors(
            [hint.situation, hint.task, hint.action, hint.result, hint.topic],
            source_type="star_hint",
            source_label=hint.topic,
            candidate_facing=True,
        )
        if not evidence:
            return None
        requirements = cls._related_requirements(match_result, evidence)
        return _EvidenceCluster(
            label=hint.topic,
            cluster_type="star_hint",
            theme_hint=hint.topic,
            use_case_hints=("behavioral_interview", "recruiter_screen"),
            skills=(),
            requirements=requirements,
            star_hint={
                key: value
                for key, value in {
                    "situation": cls._normalize_text(hint.situation),
                    "task": cls._normalize_text(hint.task),
                    "action": cls._normalize_text(hint.action),
                    "result": cls._normalize_text(hint.result),
                }.items()
                if value is not None
            },
            evidence=evidence + cls._job_description_anchor(job_description),
        )

    @classmethod
    def _build_match_clusters(
        cls,
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> list[_EvidenceCluster]:
        clusters: list[_EvidenceCluster] = []
        for requirement_match in [
            *match_result.matched_requirements,
            *match_result.partial_matches,
        ]:
            evidence = cls._build_anchors(
                requirement_match.evidence,
                source_type="match_evidence",
                source_label=requirement_match.requirement.requirement,
                candidate_facing=True,
            )
            if not evidence:
                continue
            star_hint: dict[str, str] = {}
            explanation = cls._normalize_text(requirement_match.explanation)
            if explanation is not None:
                star_hint["task"] = explanation
            clusters.append(
                _EvidenceCluster(
                    label=requirement_match.requirement.requirement,
                    cluster_type="match_requirement",
                    theme_hint=requirement_match.requirement.category or "Role fit",
                    use_case_hints=("recruiter_screen", "cover_letter", "cv_summary"),
                    skills=(),
                    requirements=(requirement_match.requirement.requirement,),
                    star_hint=star_hint,
                    evidence=evidence + cls._job_description_anchor(job_description),
                )
            )
        return clusters

    @classmethod
    def _build_parsed_cv_clusters(cls, parsed_document: ParsedDocument) -> list[_EvidenceCluster]:
        clusters: list[_EvidenceCluster] = []
        lines = [
            cls._normalize_text(line)
            for line in parsed_document.raw_text.splitlines()
            if cls._normalize_text(line)
        ]
        added = 0
        for line in lines:
            if line is None or len(line) < cls._MIN_PARSED_LINE_LENGTH:
                continue
            clusters.append(
                _EvidenceCluster(
                    label=line[:80],
                    cluster_type="parsed_cv",
                    theme_hint="Parsed CV evidence",
                    use_case_hints=("behavioral_interview", "recruiter_screen", "cv_summary"),
                    skills=(),
                    requirements=(),
                    star_hint={},
                    evidence=(
                        _EvidenceAnchor(
                            excerpt=line,
                            source_type="parsed_cv",
                            source_label=parsed_document.document_metadata.source_name,
                            candidate_facing=True,
                        ),
                    ),
                )
            )
            added += 1
            if added >= cls._MAX_PARSED_LINE_CLUSTERS:
                break
        return clusters

    @classmethod
    def _dedupe_clusters(cls, clusters: list[_EvidenceCluster]) -> list[_EvidenceCluster]:
        deduped: list[_EvidenceCluster] = []
        seen: set[tuple[str, tuple[str, ...]]] = set()
        for cluster in clusters:
            key = (
                cluster.label,
                tuple(cls._normalize_lookup_key(anchor.excerpt) for anchor in cluster.evidence),
            )
            if key in seen:
                continue
            seen.add(key)
            deduped.append(cluster)
        return deduped

    @classmethod
    def _related_requirements(
        cls,
        match_result: MatchAnalysisResult,
        evidence: tuple[_EvidenceAnchor, ...],
    ) -> tuple[str, ...]:
        requirement_names: list[str] = []
        for requirement_match in [
            *match_result.matched_requirements,
            *match_result.partial_matches,
        ]:
            if cls._anchors_overlap_requirement(requirement_match, evidence):
                requirement_names.append(requirement_match.requirement.requirement)
        return tuple(cls._dedupe_normalized_strings(requirement_names))

    @classmethod
    def _anchors_overlap_requirement(
        cls,
        requirement_match: RequirementMatch,
        evidence: tuple[_EvidenceAnchor, ...],
    ) -> bool:
        for anchor in evidence:
            for candidate_excerpt in requirement_match.evidence:
                if cls._contains_normalized_text(
                    candidate_excerpt, anchor.excerpt
                ) or cls._contains_normalized_text(anchor.excerpt, candidate_excerpt):
                    return True
        return False

    @classmethod
    def _job_description_anchor(
        cls,
        job_description: ParsedDocument | None,
    ) -> tuple[_EvidenceAnchor, ...]:
        if job_description is None:
            return ()
        first_line = next(
            (
                normalized
                for normalized in (
                    cls._normalize_text(line) for line in job_description.raw_text.splitlines()
                )
                if normalized is not None
            ),
            None,
        )
        if first_line is None:
            return ()
        return (
            _EvidenceAnchor(
                excerpt=first_line,
                source_type="job_description",
                source_label=job_description.document_metadata.source_name,
                candidate_facing=False,
            ),
        )

    @classmethod
    def _build_anchors(
        cls,
        excerpts: list[str | None] | tuple[str | None, ...] | tuple[str, ...] | list[str],
        *,
        source_type: str,
        source_label: str | None,
        candidate_facing: bool,
    ) -> tuple[_EvidenceAnchor, ...]:
        anchors: list[_EvidenceAnchor] = []
        seen: set[str] = set()
        for excerpt in excerpts:
            normalized_excerpt = cls._normalize_text(excerpt)
            if normalized_excerpt is None:
                continue
            lookup_key = cls._normalize_lookup_key(normalized_excerpt)
            if lookup_key in seen:
                continue
            seen.add(lookup_key)
            anchors.append(
                _EvidenceAnchor(
                    excerpt=normalized_excerpt,
                    source_type=source_type,
                    source_label=source_label,
                    candidate_facing=candidate_facing,
                )
            )
        return tuple(anchors)

    @classmethod
    def _dedupe_normalized_strings(cls, values: list[str] | tuple[str, ...]) -> list[str]:
        deduped: list[str] = []
        seen: set[str] = set()
        for value in values:
            normalized = cls._normalize_text(value)
            if normalized is None:
                continue
            key = cls._normalize_lookup_key(normalized)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(normalized)
        return deduped

    @staticmethod
    def _dedupe_warnings(warnings: list[str]) -> list[str]:
        deduped: list[str] = []
        seen: set[str] = set()
        for warning in warnings:
            cleaned_warning = warning.strip()
            if not cleaned_warning or cleaned_warning in seen:
                continue
            seen.add(cleaned_warning)
            deduped.append(cleaned_warning)
        return deduped

    @classmethod
    def _normalize_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = " ".join(value.split())
        if not normalized:
            return None
        for pattern, replacement in cls._TEXT_REPLACEMENTS:
            normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
        return normalized

    @classmethod
    def _normalize_lookup_key(cls, value: str) -> str:
        return re.sub(r"\s+", " ", value.casefold()).strip(" .,:;!?\t\n\r")

    @classmethod
    def _contains_normalized_text(cls, haystack: str, needle: str) -> bool:
        normalized_haystack = cls._normalize_lookup_key(haystack)
        normalized_needle = cls._normalize_lookup_key(needle)
        return bool(normalized_needle) and normalized_needle in normalized_haystack


__all__ = ["StoryBankService"]
