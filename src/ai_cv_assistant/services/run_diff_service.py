"""Deterministic run-diff service for workspace snapshots."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
)
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.run_diff import (
    AnalysisDiffResult,
    ArtifactDiffSummary,
    DiffDirection,
    DiffMagnitude,
    FindingDelta,
    ListDelta,
    MetricDelta,
)
from ai_cv_assistant.schemas.workspace import ReviewWorkspaceSnapshot

_ARTIFACT_LABELS = {
    "ats_audit": "ATS audit",
    "match_analysis": "Match analysis",
    "keyword_placement_plan": "Keyword placement plan",
    "story_bank": "Story bank",
    "cv_rewrite": "CV rewrite",
    "tailored_cv_draft": "Tailored CV draft",
    "cover_letter": "Cover letters",
    "claim_validation": "Claim validation",
    "interview_prep": "Interview prep",
}
_LOWER_IS_BETTER_METRICS = {"unsupported_claim_count", "warning_count"}
_LIST_LABELS = {
    "ats_missing_keywords": "ATS missing keywords",
    "match_missing_skills": "Match missing skills",
}


@dataclass(frozen=True)
class _ArtifactSections:
    label: str
    sections: dict[str, Any]


class RunDiffService:
    """Compare two workspace snapshots into a deterministic structured diff."""

    _ARTIFACT_KEYS = (
        "ats_audit",
        "match_analysis",
        "keyword_placement_plan",
        "story_bank",
        "cv_rewrite",
        "tailored_cv_draft",
        "cover_letter",
        "claim_validation",
        "interview_prep",
    )

    def diff_runs(
        self,
        base_snapshot: ReviewWorkspaceSnapshot,
        compare_snapshot: ReviewWorkspaceSnapshot,
    ) -> AnalysisDiffResult:
        """Return a stable run diff between two hydrated workspace snapshots."""

        metric_deltas = self._build_metric_deltas(base_snapshot, compare_snapshot)
        list_deltas = self._build_list_deltas(base_snapshot, compare_snapshot)
        artifact_deltas = self._build_artifact_deltas(base_snapshot, compare_snapshot)
        trust_check_deltas = self._build_trust_check_deltas(base_snapshot, compare_snapshot)
        material_change = self._has_material_change(
            metric_deltas,
            list_deltas,
            artifact_deltas,
            trust_check_deltas,
        )
        summary = self._build_summary(
            base_snapshot,
            compare_snapshot,
            metric_deltas,
            list_deltas,
            artifact_deltas,
            trust_check_deltas,
            material_change,
        )
        return AnalysisDiffResult(
            base_run_id=base_snapshot.run.run_id,
            compare_run_id=compare_snapshot.run.run_id,
            metric_deltas=metric_deltas,
            list_deltas=list_deltas,
            artifact_deltas=artifact_deltas,
            trust_check_deltas=trust_check_deltas,
            summary=summary,
            material_change=material_change,
        )

    @classmethod
    def _build_metric_deltas(
        cls,
        base_snapshot: ReviewWorkspaceSnapshot,
        compare_snapshot: ReviewWorkspaceSnapshot,
    ) -> list[MetricDelta]:
        base_metrics = cls._snapshot_metrics(base_snapshot)
        compare_metrics = cls._snapshot_metrics(compare_snapshot)
        metric_deltas: list[MetricDelta] = []
        for key in sorted(base_metrics.keys() & compare_metrics.keys()):
            base_value = base_metrics[key]
            compare_value = compare_metrics[key]
            delta = compare_value - base_value
            direction = cls._metric_direction(key, base_value, compare_value)
            metric_deltas.append(
                MetricDelta(
                    label=key.replace("_", " "),
                    base_value=base_value,
                    compare_value=compare_value,
                    delta=delta,
                    direction=direction,
                )
            )
        return metric_deltas

    @classmethod
    def _snapshot_metrics(cls, snapshot: ReviewWorkspaceSnapshot) -> dict[str, float]:
        metrics: dict[str, float] = {}
        for source in (snapshot.manifest.latest_result_metrics, snapshot.run.latest_result_metrics):
            for key, value in source.items():
                if isinstance(value, bool) or not isinstance(value, int | float):
                    continue
                metrics[key] = float(value)
        metrics["warning_count"] = float(snapshot.run.warning_count)
        return metrics

    @classmethod
    def _metric_direction(cls, key: str, base_value: float, compare_value: float) -> DiffDirection:
        if compare_value == base_value:
            return "unchanged"
        if key in _LOWER_IS_BETTER_METRICS:
            return "improved" if compare_value < base_value else "regressed"
        return "improved" if compare_value > base_value else "regressed"

    @classmethod
    def _build_list_deltas(
        cls,
        base_snapshot: ReviewWorkspaceSnapshot,
        compare_snapshot: ReviewWorkspaceSnapshot,
    ) -> list[ListDelta]:
        base_lists = cls._structured_lists(base_snapshot)
        compare_lists = cls._structured_lists(compare_snapshot)
        deltas: list[ListDelta] = []
        for key in sorted(base_lists.keys() | compare_lists.keys()):
            base_items = base_lists.get(key, ())
            compare_items = compare_lists.get(key, ())
            deltas.append(
                ListDelta(
                    label=_LIST_LABELS.get(key, key.replace("_", " ")),
                    added=[item for item in compare_items if item not in base_items],
                    removed=[item for item in base_items if item not in compare_items],
                )
            )
        return deltas

    @staticmethod
    def _structured_lists(snapshot: ReviewWorkspaceSnapshot) -> dict[str, tuple[str, ...]]:
        lists: dict[str, tuple[str, ...]] = {}
        if snapshot.ats_audit is not None:
            lists["ats_missing_keywords"] = tuple(snapshot.ats_audit.missing_keywords)
        if snapshot.match_analysis is not None:
            lists["match_missing_skills"] = tuple(snapshot.match_analysis.missing_skills)
        return lists

    @classmethod
    def _build_artifact_deltas(
        cls,
        base_snapshot: ReviewWorkspaceSnapshot,
        compare_snapshot: ReviewWorkspaceSnapshot,
    ) -> list[ArtifactDiffSummary]:
        deltas: list[ArtifactDiffSummary] = []
        for artifact_key in cls._ARTIFACT_KEYS:
            base_sections = cls._artifact_sections(base_snapshot, artifact_key)
            compare_sections = cls._artifact_sections(compare_snapshot, artifact_key)
            deltas.append(cls._artifact_delta(artifact_key, base_sections, compare_sections))
        return deltas

    @classmethod
    def _artifact_sections(
        cls,
        snapshot: ReviewWorkspaceSnapshot,
        artifact_key: str,
    ) -> _ArtifactSections | None:
        artifact = getattr(snapshot, artifact_key)
        if artifact is None:
            return None
        sections = getattr(cls, f"_sections_for_{artifact_key}")(artifact)
        return _ArtifactSections(label=_ARTIFACT_LABELS[artifact_key], sections=sections)

    @classmethod
    def _artifact_delta(
        cls,
        artifact_key: str,
        base_sections: _ArtifactSections | None,
        compare_sections: _ArtifactSections | None,
    ) -> ArtifactDiffSummary:
        if base_sections is None and compare_sections is None:
            return ArtifactDiffSummary(
                artifact_key=artifact_key,
                summary="No artifact is available in either run.",
                change_level="none",
            )
        if base_sections is None:
            assert compare_sections is not None
            return ArtifactDiffSummary(
                artifact_key=artifact_key,
                summary=f"{compare_sections.label} was added in the comparison run.",
                added_sections=sorted(compare_sections.sections),
                change_level="material",
            )
        if compare_sections is None:
            assert base_sections is not None
            return ArtifactDiffSummary(
                artifact_key=artifact_key,
                summary=f"{base_sections.label} is missing from the comparison run.",
                removed_sections=sorted(base_sections.sections),
                change_level="material",
            )

        base_keys = set(base_sections.sections)
        compare_keys = set(compare_sections.sections)
        added_sections = sorted(compare_keys - base_keys)
        removed_sections = sorted(base_keys - compare_keys)
        changed_sections = sorted(
            key
            for key in base_keys & compare_keys
            if base_sections.sections[key] != compare_sections.sections[key]
        )
        change_level = cls._artifact_change_level(
            added_sections=added_sections,
            removed_sections=removed_sections,
            changed_sections=changed_sections,
        )
        summary = cls._artifact_summary(
            base_sections.label,
            added_sections=added_sections,
            removed_sections=removed_sections,
            changed_sections=changed_sections,
        )
        return ArtifactDiffSummary(
            artifact_key=artifact_key,
            summary=summary,
            added_sections=added_sections,
            removed_sections=removed_sections,
            changed_sections=changed_sections,
            change_level=change_level,
        )

    @staticmethod
    def _artifact_change_level(
        *,
        added_sections: list[str],
        removed_sections: list[str],
        changed_sections: list[str],
    ) -> DiffMagnitude:
        if not added_sections and not removed_sections and not changed_sections:
            return "none"
        if added_sections or removed_sections:
            return "material"
        if len(changed_sections) >= 3:
            return "material"
        if len(changed_sections) >= 1:
            return "moderate"
        return "cosmetic"

    @staticmethod
    def _artifact_summary(
        label: str,
        *,
        added_sections: list[str],
        removed_sections: list[str],
        changed_sections: list[str],
    ) -> str:
        if not added_sections and not removed_sections and not changed_sections:
            return f"{label} is unchanged across both runs."
        parts: list[str] = []
        if added_sections:
            parts.append(f"added sections: {', '.join(added_sections)}")
        if removed_sections:
            parts.append(f"removed sections: {', '.join(removed_sections)}")
        if changed_sections:
            parts.append(f"changed sections: {', '.join(changed_sections)}")
        return f"{label} changed with " + "; ".join(parts) + "."

    @staticmethod
    def _sections_for_ats_audit(artifact: Any) -> dict[str, Any]:
        return {
            "summary": artifact.summary,
            "strengths": tuple(artifact.strengths),
            "issues": tuple(
                (issue.title, issue.severity, issue.explanation) for issue in artifact.issues
            ),
            "rewrite_targets": tuple(
                (target.section, target.current_problem, target.suggested_fix)
                for target in artifact.rewrite_targets
            ),
        }

    @staticmethod
    def _sections_for_match_analysis(artifact: Any) -> dict[str, Any]:
        return {
            "fit_summary": artifact.fit_summary,
            "matched_requirements": tuple(
                (
                    match.requirement.requirement,
                    match.match_score,
                    tuple(match.evidence),
                    match.explanation,
                )
                for match in artifact.matched_requirements
            ),
            "partial_matches": tuple(
                (
                    match.requirement.requirement,
                    match.match_score,
                    tuple(match.evidence),
                    match.explanation,
                )
                for match in artifact.partial_matches
            ),
            "strongest_cv_evidence": tuple(artifact.strongest_cv_evidence),
            "key_fit_points": tuple(artifact.key_fit_points),
        }

    @staticmethod
    def _sections_for_keyword_placement_plan(artifact: Any) -> dict[str, Any]:
        return {
            "overview": artifact.overview,
            "items": tuple(
                (
                    item.keyword,
                    item.importance,
                    item.coverage_status,
                    item.why_it_matters,
                    tuple((target.section, target.reason) for target in item.recommended_sections),
                    tuple(item.grounded_evidence),
                    item.suggested_direction,
                    item.caution_note,
                )
                for item in artifact.items
            ),
        }

    @staticmethod
    def _sections_for_story_bank(artifact: Any) -> dict[str, Any]:
        return {
            "overview": artifact.overview,
            "cards": tuple(
                (
                    card.title,
                    card.theme,
                    card.summary,
                    tuple(card.skills_supported),
                    tuple(card.requirements_supported),
                    tuple(card.best_use_cases),
                    tuple(
                        (evidence.excerpt, evidence.source_type, evidence.source_label)
                        for evidence in card.source_evidence
                    ),
                    card.confidence_note,
                )
                for card in artifact.cards
            ),
        }

    @staticmethod
    def _sections_for_cv_rewrite(artifact: Any) -> dict[str, Any]:
        sections: dict[str, Any] = {"overview": artifact.overview}
        for section in artifact.sections:
            sections[section.title] = (
                section.purpose,
                tuple(
                    (
                        item.kind,
                        item.title,
                        item.guidance,
                        item.priority,
                        None
                        if item.rewrite is None
                        else (
                            item.rewrite.section,
                            item.rewrite.current_text,
                            item.rewrite.rewritten_text,
                            item.rewrite.rationale,
                        ),
                    )
                    for item in section.items
                ),
            )
        return sections

    @staticmethod
    def _sections_for_tailored_cv_draft(artifact: Any) -> dict[str, Any]:
        sections: dict[str, Any] = {
            "overview": artifact.overview,
            "headline": artifact.headline,
            "usage_notes": tuple(artifact.usage_notes),
        }
        for section in artifact.sections:
            sections[section.title] = (
                section.kind,
                tuple(
                    (block.kind, block.heading, block.content, tuple(block.bullets))
                    for block in section.blocks
                ),
            )
        return sections

    @staticmethod
    def _sections_for_cover_letter(artifact: Any) -> dict[str, Any]:
        return {letter.tone: letter.content for letter in artifact.letters}

    @classmethod
    def _sections_for_claim_validation(cls, artifact: Any) -> dict[str, Any]:
        sections: dict[str, Any] = {"validation_summary": artifact.validation_summary}
        for label, review in artifact.iter_reviews():
            sections[label.lower()] = cls._claim_review_signature(review)
        return sections

    @staticmethod
    def _claim_review_signature(review: ClaimValidationArtifactReview) -> Any:
        return (
            review.summary,
            tuple(
                (finding.location, finding.observed_text, finding.reason, finding.safer_rewrite)
                for finding in review.supported_findings
            ),
            tuple(
                (finding.location, finding.observed_text, finding.reason, finding.safer_rewrite)
                for finding in review.unsupported_findings
            ),
            tuple(review.advisory_notes),
        )

    @staticmethod
    def _sections_for_interview_prep(artifact: Any) -> dict[str, Any]:
        return {
            "prep_summary": artifact.prep_summary,
            "questions": tuple(
                (question.question, question.category, question.rationale)
                for question in artifact.questions
            ),
            "weak_areas": tuple(artifact.weak_areas),
            "star_hints": tuple(
                (hint.topic, hint.situation, hint.task, hint.action, hint.result)
                for hint in artifact.star_hints
            ),
        }

    @classmethod
    def _build_trust_check_deltas(
        cls,
        base_snapshot: ReviewWorkspaceSnapshot,
        compare_snapshot: ReviewWorkspaceSnapshot,
    ) -> list[FindingDelta]:
        deltas: list[FindingDelta] = []
        labels = (
            (
                "CV rewrite grounding",
                cls._grounding_issue_strings(base_snapshot.cv_rewrite_grounding_review),
                cls._grounding_issue_strings(compare_snapshot.cv_rewrite_grounding_review),
            ),
            (
                "Cover letter grounding",
                cls._grounding_issue_strings(base_snapshot.cover_letter_grounding_review),
                cls._grounding_issue_strings(compare_snapshot.cover_letter_grounding_review),
            ),
            (
                "Tailored CV grounding",
                cls._grounding_issue_strings(base_snapshot.tailored_cv_grounding_review),
                cls._grounding_issue_strings(compare_snapshot.tailored_cv_grounding_review),
            ),
        )
        for label, base_items, compare_items in labels:
            deltas.append(
                FindingDelta(
                    label=label,
                    added=[item for item in compare_items if item not in base_items],
                    removed=[item for item in base_items if item not in compare_items],
                )
            )

        base_claim_reviews = cls._unsupported_claims_by_review(base_snapshot)
        compare_claim_reviews = cls._unsupported_claims_by_review(compare_snapshot)
        for review_key in sorted(base_claim_reviews.keys() | compare_claim_reviews.keys()):
            base_items = base_claim_reviews.get(review_key, ())
            compare_items = compare_claim_reviews.get(review_key, ())
            deltas.append(
                FindingDelta(
                    label=f"{review_key} unsupported claims",
                    added=[item for item in compare_items if item not in base_items],
                    removed=[item for item in base_items if item not in compare_items],
                )
            )
        deltas.append(
            FindingDelta(
                label="Tailored CV unsupported claims",
                added=[
                    item
                    for item in cls._artifact_review_findings(
                        compare_snapshot.tailored_cv_claim_review
                    )
                    if item
                    not in cls._artifact_review_findings(base_snapshot.tailored_cv_claim_review)
                ],
                removed=[
                    item
                    for item in cls._artifact_review_findings(
                        base_snapshot.tailored_cv_claim_review
                    )
                    if item
                    not in cls._artifact_review_findings(compare_snapshot.tailored_cv_claim_review)
                ],
            )
        )
        return deltas

    @staticmethod
    def _grounding_issue_strings(review: GroundingReviewResult | None) -> tuple[str, ...]:
        if review is None or review.verdict == "pass":
            return ()
        return tuple(RunDiffService._format_grounding_issue(issue) for issue in review.issues)

    @staticmethod
    def _format_grounding_issue(issue: GroundingIssue) -> str:
        return f"{issue.field}: {issue.offending_text} ({issue.category})"

    @classmethod
    def _unsupported_claims_by_review(
        cls,
        snapshot: ReviewWorkspaceSnapshot,
    ) -> dict[str, tuple[str, ...]]:
        if snapshot.claim_validation is None:
            return {}
        reviews: dict[str, tuple[str, ...]] = {}
        for label, review in snapshot.claim_validation.iter_reviews():
            reviews[label] = tuple(
                cls._format_unsupported_finding(finding) for finding in review.unsupported_findings
            )
        return reviews

    @staticmethod
    def _format_unsupported_finding(finding: ClaimValidationFinding) -> str:
        return f"{finding.location}: {finding.observed_text}"

    @classmethod
    def _artifact_review_findings(
        cls,
        review: ClaimValidationArtifactReview | None,
    ) -> tuple[str, ...]:
        if review is None:
            return ()
        return tuple(
            cls._format_unsupported_finding(finding) for finding in review.unsupported_findings
        )

    @classmethod
    def _has_material_change(
        cls,
        metric_deltas: Iterable[MetricDelta],
        list_deltas: Iterable[ListDelta],
        artifact_deltas: Iterable[ArtifactDiffSummary],
        trust_check_deltas: Iterable[FindingDelta],
    ) -> bool:
        if any(delta.direction != "unchanged" for delta in metric_deltas):
            return True
        if any(delta.added or delta.removed for delta in list_deltas):
            return True
        if any(delta.change_level in {"moderate", "material"} for delta in artifact_deltas):
            return True
        return any(delta.added or delta.removed for delta in trust_check_deltas)

    @classmethod
    def _build_summary(
        cls,
        base_snapshot: ReviewWorkspaceSnapshot,
        compare_snapshot: ReviewWorkspaceSnapshot,
        metric_deltas: list[MetricDelta],
        list_deltas: list[ListDelta],
        artifact_deltas: list[ArtifactDiffSummary],
        trust_check_deltas: list[FindingDelta],
        material_change: bool,
    ) -> str:
        if not material_change:
            return (
                f"No material output change detected between run {base_snapshot.run.run_id} and "
                f"run {compare_snapshot.run.run_id}. Structured metrics, lists, authored artifacts, "
                "and Trust Check findings are unchanged."
            )

        changed_metrics = [delta.label for delta in metric_deltas if delta.direction != "unchanged"]
        changed_lists = [delta.label for delta in list_deltas if delta.added or delta.removed]
        changed_artifacts = [
            _ARTIFACT_LABELS[delta.artifact_key]
            for delta in artifact_deltas
            if delta.change_level in {"moderate", "material"}
        ]
        changed_trust = [
            delta.label for delta in trust_check_deltas if delta.added or delta.removed
        ]
        changed_parts = [
            *cls._labelled_phrase("metrics", changed_metrics),
            *cls._labelled_phrase("lists", changed_lists),
            *cls._labelled_phrase("artifacts", changed_artifacts),
            *cls._labelled_phrase("Trust Check", changed_trust),
        ]
        return (
            f"Run {compare_snapshot.run.run_id} differs from run {base_snapshot.run.run_id} across "
            + "; ".join(changed_parts)
            + "."
        )

    @staticmethod
    def _labelled_phrase(label: str, items: list[str]) -> list[str]:
        if not items:
            return []
        return [f"{label} ({', '.join(items)})"]


__all__ = ["RunDiffService"]
