"""Deterministic evidence resolution helpers for Trust Check rendering."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Protocol

from ai_cv_assistant.schemas.candidate import (
    CandidateProfile,
    EducationItem,
    ExperienceItem,
    ProjectItem,
)
from ai_cv_assistant.schemas.cover_letter import ClaimValidationFinding
from ai_cv_assistant.schemas.document import ParsedDocument

if TYPE_CHECKING:
    from ai_cv_assistant.orchestrators import AnalysisRunResult

EvidenceSourceType = Literal["profile_provenance", "parsed_cv", "job_description"]

_TOKEN_PATTERN = re.compile(r"\w+", re.UNICODE)
SOURCE_TEXT_PANEL_ANCHOR_ID = "cc-source-text-panel"


@dataclass(frozen=True)
class ResolvedEvidence:
    """Best-effort source evidence resolved for one Trust Check finding."""

    excerpt: str
    source_type: EvidenceSourceType
    source_label: str | None = None
    match_reason: str | None = None


class EvidenceResolver(Protocol):
    """Interface for resolving best-available source evidence for a finding."""

    def resolve(
        self,
        finding: ClaimValidationFinding,
        *,
        artifact_key: str,
        analysis_result: AnalysisRunResult,
    ) -> tuple[ResolvedEvidence, ...]:
        """Return best-available source evidence for one finding."""
        ...


@dataclass(frozen=True)
class _EvidenceCandidate:
    excerpt: str
    source_type: EvidenceSourceType
    source_label: str | None
    match_reason: str | None


class DeterministicEvidenceResolver:
    """Resolve evidence from provenance first, then source-text windows."""

    MAX_EVIDENCE_ITEMS = 3

    def resolve(
        self,
        finding: ClaimValidationFinding,
        *,
        artifact_key: str,
        analysis_result: AnalysisRunResult,
    ) -> tuple[ResolvedEvidence, ...]:
        del artifact_key
        provenance_matches = self._resolve_from_profile_provenance(
            finding, analysis_result.candidate_profile
        )
        if provenance_matches:
            return provenance_matches

        parsed_cv_matches = self._resolve_from_document(
            finding,
            analysis_result.parsed_document,
            source_type="parsed_cv",
            source_label="CV text window",
            match_reason="Best matching parsed CV window.",
        )
        if parsed_cv_matches:
            return parsed_cv_matches

        return self._resolve_from_document(
            finding,
            analysis_result.job_description,
            source_type="job_description",
            source_label="Job description window",
            match_reason="Best matching job-description window.",
        )

    @classmethod
    def _resolve_from_profile_provenance(
        cls,
        finding: ClaimValidationFinding,
        candidate_profile: CandidateProfile | None,
    ) -> tuple[ResolvedEvidence, ...]:
        if candidate_profile is None:
            return ()

        observed_text = finding.observed_text.strip()
        query_tokens = cls._query_tokens(finding)
        if not observed_text and not query_tokens:
            return ()

        scored_candidates: list[tuple[int, int, _EvidenceCandidate]] = []
        for index, candidate in enumerate(cls._provenance_candidates(candidate_profile)):
            score = cls._score_candidate(candidate.excerpt, observed_text, query_tokens)
            if score <= 0:
                continue
            scored_candidates.append((score, -index, candidate))

        scored_candidates.sort(reverse=True)
        resolved: list[ResolvedEvidence] = []
        seen: set[tuple[str, str | None]] = set()
        for _, _, candidate in scored_candidates:
            key = (candidate.excerpt, candidate.source_label)
            if key in seen:
                continue
            seen.add(key)
            resolved.append(
                ResolvedEvidence(
                    excerpt=candidate.excerpt,
                    source_type=candidate.source_type,
                    source_label=candidate.source_label,
                    match_reason=candidate.match_reason,
                )
            )
            if len(resolved) >= cls.MAX_EVIDENCE_ITEMS:
                break
        return tuple(resolved)

    @classmethod
    def _resolve_from_document(
        cls,
        finding: ClaimValidationFinding,
        document: ParsedDocument | None,
        *,
        source_type: EvidenceSourceType,
        source_label: str,
        match_reason: str,
    ) -> tuple[ResolvedEvidence, ...]:
        if document is None or not document.raw_text.strip():
            return ()

        observed_text = finding.observed_text.strip()
        query_tokens = cls._query_tokens(finding)
        if not observed_text and not query_tokens:
            return ()

        chunks = cls._document_chunks(document.raw_text)
        scored_chunks: list[tuple[int, int, str]] = []
        for index, chunk in enumerate(chunks):
            score = cls._score_candidate(chunk, observed_text, query_tokens)
            if score <= 0:
                continue
            scored_chunks.append((score, -index, chunk))

        if not scored_chunks:
            return ()

        scored_chunks.sort(reverse=True)
        resolved: list[ResolvedEvidence] = []
        seen_chunks: set[str] = set()
        for _, _, chunk in scored_chunks:
            if chunk in seen_chunks:
                continue
            seen_chunks.add(chunk)
            resolved.append(
                ResolvedEvidence(
                    excerpt=chunk,
                    source_type=source_type,
                    source_label=source_label,
                    match_reason=match_reason,
                )
            )
            if len(resolved) >= cls.MAX_EVIDENCE_ITEMS:
                break
        return tuple(resolved)

    @classmethod
    def _query_tokens(cls, finding: ClaimValidationFinding) -> frozenset[str]:
        parts = [finding.observed_text]
        if finding.safer_rewrite is not None:
            parts.append(finding.safer_rewrite)
        return frozenset(cls._meaningful_tokens(" ".join(parts)))

    @classmethod
    def _score_candidate(
        cls,
        excerpt: str,
        observed_text: str,
        query_tokens: frozenset[str],
    ) -> int:
        normalized_excerpt = cls._normalize_text(excerpt)
        if not normalized_excerpt:
            return 0

        score = 0
        normalized_observed = cls._normalize_text(observed_text)
        if normalized_observed and normalized_observed in normalized_excerpt:
            score += 100

        if query_tokens:
            excerpt_tokens = set(cls._meaningful_tokens(excerpt))
            shared_tokens = query_tokens & excerpt_tokens
            overlap = len(shared_tokens)
            if overlap >= 2:
                score += overlap * 10
            elif overlap == 1 and max(len(token) for token in shared_tokens) >= 6:
                score += 10

        return score

    @classmethod
    def _provenance_candidates(
        cls,
        candidate_profile: CandidateProfile,
    ) -> Iterable[_EvidenceCandidate]:
        yield from cls._top_level_candidates(candidate_profile)
        for experience in candidate_profile.experience:
            yield from cls._experience_candidates(experience)
        for education in candidate_profile.education:
            yield from cls._education_candidates(education)
        for project in candidate_profile.projects:
            yield from cls._project_candidates(project)

    @staticmethod
    def _top_level_candidates(candidate_profile: CandidateProfile) -> Iterable[_EvidenceCandidate]:
        top_level_entries = (
            (candidate_profile.full_name_source_excerpt, "Candidate name"),
            (candidate_profile.headline_source_excerpt, "Profile headline"),
            (candidate_profile.summary_source_excerpt, "Profile summary"),
            (candidate_profile.location_source_excerpt, "Location"),
        )
        for excerpt, label in top_level_entries:
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=label,
                    match_reason="Resolved from stored profile provenance.",
                )

        for skill, excerpt in candidate_profile.skill_source_excerpts.items():
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=f"Skill: {skill}",
                    match_reason="Resolved from stored profile provenance.",
                )
        for certification, excerpt in candidate_profile.certification_source_excerpts.items():
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=f"Certification: {certification}",
                    match_reason="Resolved from stored profile provenance.",
                )
        for language, excerpt in candidate_profile.language_source_excerpts.items():
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=f"Language: {language}",
                    match_reason="Resolved from stored profile provenance.",
                )

    @staticmethod
    def _experience_candidates(experience: ExperienceItem) -> Iterable[_EvidenceCandidate]:
        label = f"Experience: {experience.role} at {experience.company}"
        if experience.source_excerpt:
            yield _EvidenceCandidate(
                excerpt=experience.source_excerpt,
                source_type="profile_provenance",
                source_label=label,
                match_reason="Resolved from stored profile provenance.",
            )
        for field_name, excerpt in experience.field_source_excerpts.items():
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=f"{label} / {field_name.replace('_', ' ')}",
                    match_reason="Resolved from stored profile provenance.",
                )

    @staticmethod
    def _education_candidates(education: EducationItem) -> Iterable[_EvidenceCandidate]:
        label = f"Education: {education.institution}"
        if education.source_excerpt:
            yield _EvidenceCandidate(
                excerpt=education.source_excerpt,
                source_type="profile_provenance",
                source_label=label,
                match_reason="Resolved from stored profile provenance.",
            )
        for field_name, excerpt in education.field_source_excerpts.items():
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=f"{label} / {field_name.replace('_', ' ')}",
                    match_reason="Resolved from stored profile provenance.",
                )

    @staticmethod
    def _project_candidates(project: ProjectItem) -> Iterable[_EvidenceCandidate]:
        label = f"Project: {project.name}"
        if project.source_excerpt:
            yield _EvidenceCandidate(
                excerpt=project.source_excerpt,
                source_type="profile_provenance",
                source_label=label,
                match_reason="Resolved from stored profile provenance.",
            )
        for field_name, excerpt in project.field_source_excerpts.items():
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=f"{label} / {field_name.replace('_', ' ')}",
                    match_reason="Resolved from stored profile provenance.",
                )
        for technology, excerpt in project.technology_source_excerpts.items():
            if excerpt:
                yield _EvidenceCandidate(
                    excerpt=excerpt,
                    source_type="profile_provenance",
                    source_label=f"{label} / Technology: {technology}",
                    match_reason="Resolved from stored profile provenance.",
                )

    @classmethod
    def _document_chunks(cls, text: str) -> tuple[str, ...]:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if len(lines) >= 2:
            windows: list[str] = []
            for index in range(len(lines)):
                start = max(0, index - 1)
                end = min(len(lines), index + 2)
                windows.append("\n".join(lines[start:end]).strip())
            return tuple(windows)

        sentence_candidates = [
            chunk.strip() for chunk in re.split(r"(?<=[.!?])\s+", text) if chunk.strip()
        ]
        if sentence_candidates:
            return tuple(sentence_candidates)
        stripped = text.strip()
        return (stripped,) if stripped else ()

    @staticmethod
    def _normalize_text(value: str) -> str:
        normalized = unicodedata.normalize("NFKC", value)
        normalized = re.sub(r"\s+", " ", normalized)
        return normalized.strip().casefold()

    @classmethod
    def _meaningful_tokens(cls, value: str) -> tuple[str, ...]:
        normalized = cls._normalize_text(value)
        return tuple(
            token
            for token in _TOKEN_PATTERN.findall(normalized)
            if len(token) > 1 or any(char.isdigit() for char in token)
        )


def artifact_section_anchor_id(artifact_key: str) -> str:
    """Return the stable anchor id for one artifact section."""

    return f"cc-generated-{artifact_key.replace('_', '-')}-section"


def finding_anchor_id(artifact_key: str, finding: ClaimValidationFinding) -> str:
    """Return the stable anchor id for one Trust Check finding."""

    payload = "|".join(
        [
            artifact_key,
            finding.location,
            finding.observed_text,
            finding.reason,
            finding.safer_rewrite or "",
        ]
    )
    digest = hashlib.blake2s(payload.encode("utf-8"), digest_size=6).hexdigest()
    return f"cc-trust-{artifact_key.replace('_', '-')}-{digest}"


__all__ = [
    "DeterministicEvidenceResolver",
    "EvidenceResolver",
    "ResolvedEvidence",
    "SOURCE_TEXT_PANEL_ANCHOR_ID",
    "artifact_section_anchor_id",
    "finding_anchor_id",
]
