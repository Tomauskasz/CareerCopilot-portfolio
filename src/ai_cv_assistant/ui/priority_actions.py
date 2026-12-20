"""Generic priority-action ranking for review results."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.cover_letter import ClaimValidationResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewritePlanItem

MAX_PRIORITY_ACTIONS = 5

SOURCE_PRECEDENCE = {
    "trust_check": 0,
    "ats_rewrite_target": 1,
    "rewrite_item": 2,
    "missing_skill": 3,
    "interview_weak_area": 4,
}


@dataclass(frozen=True)
class PriorityActionCandidate:
    """Compact candidate used by the generic priority-action ranker."""

    label: str
    group: str
    priority: int
    source: str


def derive_priority_actions(result: AnalysisRunResult) -> tuple[list[str], int]:
    """Return ranked priority actions and the hidden overflow count."""

    display_claim_validation = _display_claim_validation_result(result)
    candidates = collect_priority_action_candidates(result, display_claim_validation)
    if not candidates:
        return (["Check the generated sections, then export what you plan to use."], 0)

    ranked = rank_priority_action_candidates(candidates)
    visible = ranked[:MAX_PRIORITY_ACTIONS]
    overflow_count = max(0, len(ranked) - len(visible))
    return ([candidate.label for candidate in visible], overflow_count)


def collect_priority_action_candidates(
    result: AnalysisRunResult,
    display_claim_validation: ClaimValidationResult | None,
) -> list[PriorityActionCandidate]:
    """Collect normalized action candidates from all artifact-specific signals."""

    candidates: list[PriorityActionCandidate] = []
    candidates.extend(_trust_priority_action_candidates(display_claim_validation))
    candidates.extend(_missing_skill_priority_action_candidates(result))
    if result.cv_rewrite is not None:
        candidates.extend(_rewrite_priority_actions(result.cv_rewrite))
    candidates.extend(_ats_priority_action_candidates(result))
    candidates.extend(_weak_area_priority_action_candidates(result))
    return candidates


def rank_priority_action_candidates(
    candidates: Sequence[PriorityActionCandidate],
) -> list[PriorityActionCandidate]:
    """Sort and deduplicate action candidates into one deterministic list."""

    ranked: list[PriorityActionCandidate] = []
    seen_groups: set[str] = set()
    seen_labels: list[str] = []
    for candidate in sorted(
        candidates,
        key=lambda item: (item.priority, SOURCE_PRECEDENCE.get(item.source, 99)),
    ):
        normalized_label = normalize_action_key(candidate.label)
        if candidate.group in seen_groups or _has_similar_priority_action(
            normalized_label, seen_labels
        ):
            continue
        ranked.append(candidate)
        seen_groups.add(candidate.group)
        seen_labels.append(normalized_label)
    return ranked


def normalize_action_label(raw_action: str) -> str:
    """Trim surrounding punctuation while preserving the full source text."""

    return re.sub(r"\s+", " ", raw_action).strip(" .;:-")


def normalize_action_key(action: str) -> str:
    """Return a normalized key suitable for dedupe checks."""

    return re.sub(r"[\W_]+", " ", action.casefold()).strip()


def priority_from_label(
    priority_label: str | None,
    *,
    default_priority: int,
) -> int:
    """Map priority-like text onto the engine's deterministic integer scale."""

    if priority_label is None:
        return default_priority

    normalized_tokens = set(normalize_action_key(priority_label).split())
    if normalized_tokens & {"critical", "urgent", "highest", "p0", "p1"}:
        return 1
    if normalized_tokens & {"high", "soon", "important"}:
        return 2
    if normalized_tokens & {"low", "later", "minor", "p3", "p4"}:
        return 4
    if normalized_tokens & {"medium", "normal", "moderate", "p2"}:
        return 3
    return default_priority


def _display_claim_validation_result(
    result: AnalysisRunResult,
) -> ClaimValidationResult | None:
    claim_validation = result.claim_validation
    cover_letter_review = (
        claim_validation.cover_letter_review if claim_validation is not None else None
    )
    cv_rewrite_review = claim_validation.cv_rewrite_review if claim_validation is not None else None
    interview_prep_review = (
        claim_validation.interview_prep_review if claim_validation is not None else None
    )

    if result.cover_letter_grounding_review is not None and cover_letter_review is None:
        cover_letter_review = _grounding_review_to_artifact_review(
            result.cover_letter_grounding_review
        )
    if result.cv_rewrite_grounding_review is not None and cv_rewrite_review is None:
        cv_rewrite_review = _grounding_review_to_artifact_review(result.cv_rewrite_grounding_review)

    if cover_letter_review is None and cv_rewrite_review is None and interview_prep_review is None:
        return None

    validation_summary = (
        claim_validation.validation_summary
        if claim_validation is not None
        else "Trust Check findings were generated from the latest reviews."
    )
    return ClaimValidationResult(
        cover_letter_review=cover_letter_review,
        cv_rewrite_review=cv_rewrite_review,
        interview_prep_review=interview_prep_review,
        validation_summary=validation_summary,
    )


def _grounding_review_to_artifact_review(
    review: object,
):
    from ai_cv_assistant.schemas.cover_letter import (
        ClaimValidationArtifactReview,
        ClaimValidationFinding,
    )
    from ai_cv_assistant.schemas.grounding import GroundingReviewResult

    if not isinstance(review, GroundingReviewResult) or review.verdict == "pass":
        return None
    findings = [
        ClaimValidationFinding(
            location=issue.field,
            observed_text=issue.offending_text,
            reason=issue.reason,
            safer_rewrite=issue.revision_guidance,
        )
        for issue in review.issues
    ]
    if not findings:
        return None
    return ClaimValidationArtifactReview(
        unsupported_findings=findings,
        summary=review.summary,
    )


def _trust_priority_action_candidates(
    display_claim_validation: ClaimValidationResult | None,
) -> list[PriorityActionCandidate]:
    if display_claim_validation is None:
        return []
    return [
        _priority_action_candidate(
            finding.safer_rewrite or finding.observed_text,
            default_group=f"trust:{index}",
            default_priority=0,
            source="trust_check",
        )
        for index, finding in enumerate(display_claim_validation.unsupported_findings, start=1)
    ]


def _missing_skill_priority_action_candidates(
    result: AnalysisRunResult,
) -> list[PriorityActionCandidate]:
    if result.match_analysis is None:
        return []
    return [
        _priority_action_candidate(
            skill,
            default_group=f"fit-gap:{index}",
            default_priority=3,
            source="missing_skill",
        )
        for index, skill in enumerate(result.match_analysis.missing_skills, start=1)
    ]


def _ats_priority_action_candidates(result: AnalysisRunResult) -> list[PriorityActionCandidate]:
    if result.ats_audit is None:
        return []
    return [
        _priority_action_candidate(
            target.suggested_fix,
            default_group=f"ats:{index}",
            default_priority=2,
            source="ats_rewrite_target",
        )
        for index, target in enumerate(result.ats_audit.rewrite_targets, start=1)
    ]


def _weak_area_priority_action_candidates(
    result: AnalysisRunResult,
) -> list[PriorityActionCandidate]:
    if result.interview_prep is None:
        return []
    return [
        _priority_action_candidate(
            area,
            default_group=f"weak-area:{index}",
            default_priority=4,
            source="interview_weak_area",
        )
        for index, area in enumerate(result.interview_prep.weak_areas, start=1)
    ]


def _rewrite_priority_actions(rewrite_result: CVRewriteResult) -> list[PriorityActionCandidate]:
    actions: list[PriorityActionCandidate] = []
    for section in rewrite_result.sections:
        for index, item in enumerate(section.items, start=1):
            priority = _rewrite_item_priority(item)
            if item.kind == "rewrite":
                if item.title is not None:
                    actions.append(
                        _priority_action_candidate(
                            item.title,
                            default_group=f"rewrite:{section.title}:{index}",
                            default_priority=priority,
                            source="rewrite_item",
                        )
                    )
                elif item.rewrite is not None:
                    actions.append(
                        _priority_action_candidate(
                            f"Rewrite {item.rewrite.section}.",
                            default_group=f"rewrite:{section.title}:{index}",
                            default_priority=priority,
                            source="rewrite_item",
                        )
                    )
                continue
            if item.guidance is not None:
                actions.append(
                    _priority_action_candidate(
                        item.guidance,
                        default_group=f"rewrite:{section.title}:{index}",
                        default_priority=priority,
                        source="rewrite_item",
                    )
                )
    return actions


def _rewrite_item_priority(item: RewritePlanItem) -> int:
    return priority_from_label(item.priority, default_priority=3)


def _priority_action_candidate(
    raw_action: str,
    *,
    default_group: str,
    default_priority: int,
    source: str,
) -> PriorityActionCandidate:
    return PriorityActionCandidate(
        normalize_action_label(raw_action),
        default_group,
        default_priority,
        source,
    )


def _has_similar_priority_action(normalized_label: str, seen_labels: Sequence[str]) -> bool:
    return any(_priority_action_labels_similar(normalized_label, seen) for seen in seen_labels)


def _priority_action_labels_similar(left: str, right: str) -> bool:
    if left == right:
        return True

    left_parts = left.split()
    right_parts = right.split()
    if not left_parts or not right_parts:
        return False

    if len(left_parts) == 1 and right_parts[0] == left_parts[0]:
        return True
    if len(right_parts) == 1 and left_parts[0] == right_parts[0]:
        return True
    return False


__all__ = [
    "MAX_PRIORITY_ACTIONS",
    "PriorityActionCandidate",
    "collect_priority_action_candidates",
    "derive_priority_actions",
    "normalize_action_key",
    "normalize_action_label",
    "priority_from_label",
    "rank_priority_action_candidates",
]
