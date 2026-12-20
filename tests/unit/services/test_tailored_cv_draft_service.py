from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FakeArtifactStore,
    FakeSessionStore,
    build_candidate_profile,
    build_job_description,
    build_match_result,
    build_parsed_cv,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
)
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftResult
from ai_cv_assistant.services.errors import TailoredCVDraftPromptError, TailoredCVDraftServiceError
from ai_cv_assistant.services.tailored_cv_draft_service import TailoredCVDraftService


class FakeDraftGenerator:
    def __init__(self, events: list[TailoredCVDraftResult | Exception]) -> None:
        self._events = events
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[TailoredCVDraftResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> TailoredCVDraftResult:
        self.calls.append({"input_text": input_text, "instructions": instructions})
        event = self._events.pop(0)
        if isinstance(event, Exception):
            raise event
        return event


class FakeGroundingReviewGenerator:
    def __init__(self, reviews: list[GroundingReviewResult]) -> None:
        self._reviews = reviews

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
        return self._reviews.pop(0)


class FakeClaimReviewGenerator:
    def __init__(self, review: ClaimValidationArtifactReview) -> None:
        self.review = review

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationArtifactReview],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationArtifactReview:
        return self.review


def build_settings(*, retries: int = 1) -> AppSettings:
    return AppSettings.model_validate({"OPENAI_API_KEY": "test-key", "RETRIES": retries})


def build_tailored_cv_result(
    *, headline: str = "Data Analyst | Python | SQL"
) -> TailoredCVDraftResult:
    return TailoredCVDraftResult.model_validate(
        {
            "overview": "Tailored CV draft emphasizing analytics delivery and reporting automation.",
            "headline": headline,
            "sections": [
                {
                    "kind": "summary",
                    "title": "Professional Summary",
                    "blocks": [
                        {
                            "kind": "paragraph",
                            "content": "Data analyst with Python and SQL experience delivering KPI dashboards.",
                        }
                    ],
                },
                {
                    "kind": "experience",
                    "title": "Experience",
                    "blocks": [
                        {
                            "kind": "bullets",
                            "bullets": [
                                "Built weekly KPI dashboards for leadership.",
                                "Automated SQL reporting for recurring business reviews.",
                            ],
                        }
                    ],
                },
            ],
            "usage_notes": ["Keep section ordering aligned to the target role."],
        }
    )


def build_pass_review() -> GroundingReviewResult:
    return GroundingReviewResult(verdict="pass", summary="Grounded.")


def build_warn_review() -> GroundingReviewResult:
    return GroundingReviewResult(
        verdict="warn",
        summary="One line should stay conservative.",
        issues=[
            GroundingIssue(
                field="sections[0].blocks[0].content",
                offending_text="Owns experimentation strategy",
                category="unsupported_claim",
                severity="medium",
                reason="The parsed CV does not support ownership of experimentation strategy.",
            )
        ],
    )


def build_claim_review(*, unsupported: bool = False) -> ClaimValidationArtifactReview:
    unsupported_findings = (
        [
            ClaimValidationFinding(
                location="sections[0].blocks[0].content",
                observed_text="delivering KPI dashboards",
                reason="Supported but could still be tightened for scope.",
            )
        ]
        if unsupported
        else []
    )
    return ClaimValidationArtifactReview(
        summary="No unsupported claims." if not unsupported else "One line should be softened.",
        unsupported_findings=unsupported_findings,
        advisory_notes=["Review the final phrasing before export."],
    )


def write_prompt_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    prompt_path = tmp_path / "tailored_cv.md"
    grounding_prompt_path = tmp_path / "tailored_cv_grounding_review.md"
    claim_prompt_path = tmp_path / "tailored_cv_claim_review.md"
    prompt_path.write_text("Draft tailored CV.", encoding="utf-8")
    grounding_prompt_path.write_text("Review grounding.", encoding="utf-8")
    claim_prompt_path.write_text("Review claims.", encoding="utf-8")
    return prompt_path, grounding_prompt_path, claim_prompt_path


def build_service(
    tmp_path: Path,
    *,
    draft_events: list[TailoredCVDraftResult | Exception],
    grounding_reviews: list[GroundingReviewResult],
    claim_review: ClaimValidationArtifactReview,
    retries: int = 1,
) -> tuple[TailoredCVDraftService, FakeArtifactStore]:
    prompt_path, grounding_prompt_path, claim_prompt_path = write_prompt_files(tmp_path)
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    service = TailoredCVDraftService(
        draft_generator=FakeDraftGenerator(draft_events),
        grounding_review_generator=FakeGroundingReviewGenerator(grounding_reviews),
        claim_review_generator=FakeClaimReviewGenerator(claim_review),
        artifact_store=artifact_store,
        session_store=FakeSessionStore(),
        settings=build_settings(retries=retries),
        prompt_path=prompt_path,
        grounding_review_prompt_path=grounding_prompt_path,
        claim_review_prompt_path=claim_prompt_path,
    )
    return service, artifact_store


def test_tailored_cv_draft_service_persists_draft_and_local_reviews(tmp_path: Path) -> None:
    service, artifact_store = build_service(
        tmp_path,
        draft_events=[build_tailored_cv_result()],
        grounding_reviews=[build_pass_review()],
        claim_review=build_claim_review(),
    )

    package = service.generate_tailored_cv_draft(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        "session-123",
        job_description=build_job_description(),
        run_id="run-123",
    )

    assert package.draft.headline == "Data Analyst | Python | SQL"
    assert package.grounding_review.verdict == "pass"
    assert package.claim_review.summary == "No unsupported claims."
    assert [name for _, name, _ in artifact_store.save_json_artifact_calls] == [
        "tailored_cv_grounding_review",
        "tailored_cv_claim_review",
        "tailored_cv_draft",
    ]


def test_tailored_cv_draft_service_retries_after_malformed_generation(tmp_path: Path) -> None:
    service, _ = build_service(
        tmp_path,
        draft_events=[OpenAIResponseFormatError("bad shape"), build_tailored_cv_result()],
        grounding_reviews=[build_pass_review()],
        claim_review=build_claim_review(),
    )

    package = service.generate_tailored_cv_draft(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        "session-123",
    )

    assert package.draft.sections[0].title == "Professional Summary"


def test_tailored_cv_draft_service_preserves_warning_bearing_draft(tmp_path: Path) -> None:
    service, _ = build_service(
        tmp_path,
        draft_events=[build_tailored_cv_result()],
        grounding_reviews=[build_warn_review()],
        claim_review=build_claim_review(unsupported=True),
        retries=0,
    )

    package = service.generate_tailored_cv_draft(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        "session-123",
    )

    assert package.grounding_review.verdict == "warn"
    assert len(package.claim_review.unsupported_findings) == 1


def test_tailored_cv_draft_service_falls_back_on_unanchored_claim_review_findings(
    tmp_path: Path,
) -> None:
    service, _ = build_service(
        tmp_path,
        draft_events=[build_tailored_cv_result()],
        grounding_reviews=[build_pass_review()],
        claim_review=ClaimValidationArtifactReview(
            summary="Bad review.",
            unsupported_findings=[
                ClaimValidationFinding(
                    location="sections[0]",
                    observed_text="invented text",
                    reason="Not present in draft.",
                )
            ],
        ),
    )

    package = service.generate_tailored_cv_draft(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        "session-123",
    )

    assert package.draft.headline == "Data Analyst | Python | SQL"
    assert package.claim_review.unsupported_findings == []
    assert package.claim_review.advisory_notes


def test_tailored_cv_draft_service_wraps_prompt_loading_errors(tmp_path: Path) -> None:
    missing_prompt_path = tmp_path / "missing.md"
    grounding_prompt_path, claim_prompt_path = tmp_path / "grounding.md", tmp_path / "claim.md"
    grounding_prompt_path.write_text("Review grounding.", encoding="utf-8")
    claim_prompt_path.write_text("Review claims.", encoding="utf-8")
    service = TailoredCVDraftService(
        draft_generator=FakeDraftGenerator([build_tailored_cv_result()]),
        grounding_review_generator=FakeGroundingReviewGenerator([build_pass_review()]),
        claim_review_generator=FakeClaimReviewGenerator(build_claim_review()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        settings=build_settings(),
        prompt_path=missing_prompt_path,
        grounding_review_prompt_path=grounding_prompt_path,
        claim_review_prompt_path=claim_prompt_path,
    )

    with pytest.raises(TailoredCVDraftPromptError):
        service.generate_tailored_cv_draft(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            "session-123",
        )


def test_tailored_cv_draft_service_wraps_adapter_failures(tmp_path: Path) -> None:
    service, _ = build_service(
        tmp_path,
        draft_events=[OpenAIRequestAdapterError("request failed")],
        grounding_reviews=[build_pass_review()],
        claim_review=build_claim_review(),
    )

    with pytest.raises(TailoredCVDraftServiceError, match="Failed to generate a tailored CV draft"):
        service.generate_tailored_cv_draft(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            "session-123",
        )
