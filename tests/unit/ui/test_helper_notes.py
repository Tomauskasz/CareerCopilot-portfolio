from __future__ import annotations

import pytest

from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterTone,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.ui.scoring import (
    claim_directional_note,
    cover_letter_directional_note,
    rewrite_directional_note,
)


def build_claim_finding(label: str) -> ClaimValidationFinding:
    return ClaimValidationFinding(location=label, observed_text=label, reason=f"{label} reason")


def build_claim_review(
    *,
    supported: int = 0,
    unsupported: int = 0,
    advisory_notes: list[str] | None = None,
) -> ClaimValidationArtifactReview:
    return ClaimValidationArtifactReview(
        summary="Review summary",
        supported_findings=[
            build_claim_finding(f"supported-{index + 1}") for index in range(supported)
        ],
        unsupported_findings=[
            build_claim_finding(f"unsupported-{index + 1}") for index in range(unsupported)
        ],
        advisory_notes=advisory_notes or [],
    )


def build_claim_result(
    *,
    cover_letter_review: ClaimValidationArtifactReview | None = None,
    cv_rewrite_review: ClaimValidationArtifactReview | None = None,
    interview_prep_review: ClaimValidationArtifactReview | None = None,
) -> ClaimValidationResult:
    return ClaimValidationResult(
        validation_summary="Validation summary",
        cover_letter_review=cover_letter_review,
        cv_rewrite_review=cv_rewrite_review,
        interview_prep_review=interview_prep_review,
    )


def build_cover_letter_result(letter_count: int) -> CoverLetterResult:
    tones: tuple[CoverLetterTone, ...] = (
        "formal",
        "concise",
        "tech_focused",
    )
    letters = [
        CoverLetterVariant(tone=tones[index], content=f"Draft {index + 1}")
        for index in range(letter_count)
    ]
    return CoverLetterResult(
        letters=letters,
    )


def build_rewrite_result(
    *,
    section_count: int,
    rewrite_items: int,
    advisory_items: int,
    conditional_items: int,
) -> CVRewriteResult:
    sections: list[RewritePlanSection] = []
    rewrite_remaining = rewrite_items
    advisory_remaining = advisory_items
    conditional_remaining = conditional_items

    for section_index in range(section_count):
        items: list[RewritePlanItem] = []
        if rewrite_remaining > 0:
            items.append(
                RewritePlanItem(
                    kind="rewrite",
                    title=f"Rewrite item {section_index + 1}",
                    rewrite=RewriteExample(
                        section=f"Section {section_index + 1}",
                        current_text=f"Original text {section_index + 1}.",
                        rewritten_text=f"Improved text {section_index + 1}.",
                    ),
                )
            )
            rewrite_remaining -= 1

        while advisory_remaining > 0 and len(items) < 3:
            items.append(
                RewritePlanItem(
                    kind="advisory",
                    guidance=f"Advisory guidance {advisory_remaining}",
                )
            )
            advisory_remaining -= 1

        while conditional_remaining > 0 and len(items) < 4:
            items.append(
                RewritePlanItem(
                    kind="conditional",
                    guidance=f"Conditional guidance {conditional_remaining}",
                )
            )
            conditional_remaining -= 1

        if not items:
            items.append(
                RewritePlanItem(
                    kind="advisory",
                    guidance=f"Advisory fallback {section_index + 1}",
                )
            )

        sections.append(
            RewritePlanSection(
                title=f"Section {section_index + 1}",
                items=items,
            )
        )

    while rewrite_remaining > 0:
        sections[0].items.append(
            RewritePlanItem(
                kind="rewrite",
                title=f"Rewrite extra {rewrite_remaining}",
                rewrite=RewriteExample(
                    section="Section 1",
                    current_text=f"Original extra {rewrite_remaining}.",
                    rewritten_text=f"Improved extra {rewrite_remaining}.",
                ),
            )
        )
        rewrite_remaining -= 1

    while advisory_remaining > 0:
        sections[0].items.append(
            RewritePlanItem(
                kind="advisory",
                guidance=f"Advisory guidance {advisory_remaining}",
            )
        )
        advisory_remaining -= 1

    while conditional_remaining > 0:
        sections[0].items.append(
            RewritePlanItem(
                kind="conditional",
                guidance=f"Conditional guidance {conditional_remaining}",
            )
        )
        conditional_remaining -= 1

    return CVRewriteResult(
        overview="Rewrite plan overview.",
        sections=sections,
    )


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (
            build_claim_result(cover_letter_review=build_claim_review(supported=2)),
            "No unsupported claims found.",
        ),
        (
            build_claim_result(
                cover_letter_review=build_claim_review(
                    supported=2, advisory_notes=["Keep it grounded"]
                )
            ),
            "No unsupported claims found.",
        ),
        (
            build_claim_result(cover_letter_review=build_claim_review(supported=2, unsupported=1)),
            "One claim still needs evidence before you use it.",
        ),
        (
            build_claim_result(
                cover_letter_review=build_claim_review(
                    supported=1,
                    unsupported=2,
                    advisory_notes=["Tone is a bit strong"],
                ),
                cv_rewrite_review=build_claim_review(supported=1, unsupported=1),
            ),
            "A few claims still need evidence before you use them.",
        ),
        (
            build_claim_result(cover_letter_review=build_claim_review(unsupported=1)),
            "Check these claims before you use them.",
        ),
        (
            build_claim_result(
                cover_letter_review=build_claim_review(unsupported=2),
                cv_rewrite_review=build_claim_review(unsupported=2),
            ),
            "Several claims are unsupported. Fix them before reuse.",
        ),
        (
            build_claim_result(
                cover_letter_review=build_claim_review(unsupported=3),
                cv_rewrite_review=build_claim_review(unsupported=3),
            ),
            "Too many unsupported claims. Rewrite before reuse.",
        ),
    ],
)
def test_claim_directional_note_covers_scenarios(
    result: ClaimValidationResult, expected: str
) -> None:
    assert claim_directional_note(result) == expected


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (
            build_cover_letter_result(letter_count=1),
            "You have one usable draft. Compare it against the job description, then send.",
        ),
        (
            build_cover_letter_result(letter_count=2),
            "You have two usable drafts. Read both, pick the one that fits the tone of the role.",
        ),
        (
            build_cover_letter_result(letter_count=3),
            "You have three usable drafts. Pick the strongest angle and send only one.",
        ),
    ],
)
def test_cover_letter_directional_note_covers_scenarios(
    result: CoverLetterResult, expected: str
) -> None:
    assert cover_letter_directional_note(result) == expected


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (
            build_rewrite_result(
                section_count=1,
                rewrite_items=1,
                advisory_items=1,
                conditional_items=0,
            ),
            "The rewrite plan is focused. Start with the highest-impact edits first.",
        ),
        (
            build_rewrite_result(
                section_count=2,
                rewrite_items=2,
                advisory_items=2,
                conditional_items=0,
            ),
            "The rewrite plan spans multiple fixes. Keep wording and evidence boundaries consistent.",
        ),
        (
            build_rewrite_result(
                section_count=3,
                rewrite_items=4,
                advisory_items=2,
                conditional_items=1,
            ),
            "The rewrite plan is broad. Tackle one section at a time and keep style consistent. Keep conditional suggestions clearly marked as conditional.",
        ),
        (
            build_rewrite_result(
                section_count=2,
                rewrite_items=2,
                advisory_items=1,
                conditional_items=3,
            ),
            "The rewrite plan includes many conditional notes. Confirm evidence before turning suggestions into assertive CV wording. Keep conditional suggestions clearly marked as conditional.",
        ),
    ],
)
def test_rewrite_directional_note_covers_scenarios(result: CVRewriteResult, expected: str) -> None:
    assert rewrite_directional_note(result) == expected
