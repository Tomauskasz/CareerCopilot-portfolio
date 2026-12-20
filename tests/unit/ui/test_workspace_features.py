"""Tests for workspace feature panels mounted through the review extension slot seam."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.keyword_planner import (
    KeywordPlacementItem,
    KeywordPlacementPlanResult,
    KeywordPlacementTarget,
)
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewritePlanItem, RewritePlanSection
from ai_cv_assistant.schemas.story_bank import (
    StoryBankResult,
    StoryCard,
    StoryEvidenceReference,
    StoryStar,
)
from ai_cv_assistant.schemas.tailored_cv import (
    TailoredCVBlock,
    TailoredCVDraftResult,
    TailoredCVSection,
)
from ai_cv_assistant.schemas.workspace import ReviewWorkspaceSnapshot, RunSummary, SessionSummary
from ai_cv_assistant.ui.workspace_features import (
    build_review_workspace_feature_slots,
)

if TYPE_CHECKING:
    from ai_cv_assistant.schemas.ats import ATSAuditResult
    from ai_cv_assistant.schemas.workspace import RunManifest


def _make_session(session_id: str = "session-123") -> SessionSummary:
    return SessionSummary(
        session_id=session_id,
        status="completed",
        created_at=datetime(2026, 3, 21, 16, 0, tzinfo=UTC),
        updated_at=datetime(2026, 3, 21, 17, 0, tzinfo=UTC),
        active_run_id="run-001",
    )


def _make_run(run_id: str = "run-001") -> RunSummary:
    return RunSummary(
        session_id="session-123",
        run_id=run_id,
        flow_key="full",
        status="completed",
        started_at=datetime(2026, 3, 21, 16, 0, tzinfo=UTC),
        completed_at=datetime(2026, 3, 21, 17, 0, tzinfo=UTC),
    )


def _make_manifest() -> RunManifest:
    from ai_cv_assistant.schemas.workspace import RunManifest

    return RunManifest(
        session_id="session-123",
        run_id="run-001",
        flow_key="full",
        status="completed",
        started_at=datetime(2026, 3, 21, 16, 0, tzinfo=UTC),
        completed_at=datetime(2026, 3, 21, 17, 0, tzinfo=UTC),
        artifact_paths=[],
    )


def _make_parsed_document() -> ParsedDocument:
    return ParsedDocument(
        raw_text="Jane Doe built weekly KPI dashboards for leadership.",
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )


def _make_candidate_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        summary="Data analyst with Python and SQL experience delivering KPI dashboards.",
        skills=["Python", "SQL", "Streamlit"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                start_date="2023-01",
                end_date="Present",
                achievements=["Built weekly KPI dashboards for leadership."],
            )
        ],
    )


def _make_ats_audit() -> ATSAuditResult:
    from ai_cv_assistant.schemas.ats import ATSAuditResult

    return ATSAuditResult(
        section_clarity_score=82,
        keyword_coverage_score=71,
        parseability_score=88,
        experience_specificity_score=76,
        format_risk_score=22,
        overall_ats_score=78,
        strengths=["Clear work experience order"],
        issues=[],
        missing_keywords=["ETL"],
        rewrite_targets=[],
        summary="Solid ATS baseline with some role-specific gaps.",
    )


def _make_match_analysis() -> MatchAnalysisResult:
    return MatchAnalysisResult(
        overall_match_score=74,
        matched_requirements=[
            RequirementMatch(
                requirement=RequirementItem(
                    requirement="Build dashboards in Python and SQL",
                    category="analytics",
                    importance="required",
                ),
                match_score=86,
                matched=True,
                evidence=["Built weekly KPI dashboards for leadership."],
                explanation="Strong overlap with dashboard work.",
            )
        ],
        partial_matches=[],
        missing_skills=["ETL"],
        strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
        fit_summary="Strong analytics fit with ETL gaps.",
        key_fit_points=["Dashboard setup", "Reporting expertise"],
    )


def _make_keyword_plan() -> KeywordPlacementPlanResult:
    return KeywordPlacementPlanResult(
        overview="Use evidence-first keyword placement.",
        items=[
            KeywordPlacementItem(
                keyword="ETL",
                importance="high",
                coverage_status="missing_supportable",
                why_it_matters="Role-relevant keyword.",
                recommended_sections=[
                    KeywordPlacementTarget(
                        section="Experience",
                        reason="Add ETL to workflow description",
                    )
                ],
                suggested_direction="Anchor ETL wording to existing workflow evidence.",
            )
        ],
    )


def _make_story_bank() -> StoryBankResult:
    return StoryBankResult(
        overview="Build reusable grounded stories.",
        cards=[
            StoryCard(
                title="KPI Dashboard Delivery",
                theme="Data Visualization",
                summary="Built weekly KPI dashboards for leadership using Python and SQL.",
                star=StoryStar(
                    situation="Leadership needed weekly visibility into key metrics.",
                    task="Build automated KPI dashboards from multiple data sources.",
                    action="Designed Python scripts to extract and transform data, created SQL queries for aggregation.",
                    result="Reduced reporting time from 4 hours to 15 minutes weekly.",
                ),
                best_use_cases=["behavioral_interview", "cv_summary"],
                skills_supported=["Python", "SQL", "Streamlit"],
                requirements_supported=["Dashboard building", "Data visualization"],
                source_evidence=[
                    StoryEvidenceReference(
                        excerpt="Built weekly KPI dashboards for leadership.",
                        source_type="experience",
                        source_label="Example Corp",
                    )
                ],
            )
        ],
    )


def _make_tailored_draft() -> TailoredCVDraftResult:
    return TailoredCVDraftResult(
        overview="Tailored CV draft.",
        headline="Data Analyst | SQL | Python",
        sections=[
            TailoredCVSection(
                kind="summary",
                title="Professional Summary",
                blocks=[
                    TailoredCVBlock(
                        kind="paragraph",
                        content="Data analyst with Python, SQL, and KPI dashboard experience.",
                    )
                ],
            )
        ],
        usage_notes=[],
    )


def _make_cv_rewrite() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Focus the rewrite on evidence-led role alignment.",
        sections=[
            RewritePlanSection(
                title="Summary Positioning",
                items=[
                    RewritePlanItem(
                        kind="advisory",
                        title="Rewrite summary for role alignment",
                        guidance="Add stronger dashboard outcome language.",
                    )
                ],
            )
        ],
    )


def _make_full_snapshot() -> ReviewWorkspaceSnapshot:
    """Create a fully-populated snapshot with all required artifacts."""
    return ReviewWorkspaceSnapshot(
        session=_make_session(),
        run=_make_run(),
        manifest=_make_manifest(),
        parsed_document=_make_parsed_document(),
        candidate_profile=_make_candidate_profile(),
        ats_audit=_make_ats_audit(),
        match_analysis=_make_match_analysis(),
        cv_rewrite=_make_cv_rewrite(),
        cv_rewrite_grounding_review=None,
        keyword_placement_plan=_make_keyword_plan(),
        story_bank=_make_story_bank(),
        tailored_cv_draft=_make_tailored_draft(),
        tailored_cv_grounding_review=None,
        tailored_cv_claim_review=None,
        cover_letter=None,
        cover_letter_grounding_review=None,
        claim_validation=None,
        interview_prep=None,
    )


def _make_snapshot_without(**exclusions: bool) -> ReviewWorkspaceSnapshot:
    """Create a snapshot with specific artifacts excluded."""
    return ReviewWorkspaceSnapshot(
        session=_make_session(),
        run=_make_run(),
        manifest=_make_manifest(),
        parsed_document=_make_parsed_document() if "parsed_doc" not in exclusions else None,
        candidate_profile=_make_candidate_profile() if "profile" not in exclusions else None,
        ats_audit=_make_ats_audit() if "ats" not in exclusions else None,
        match_analysis=_make_match_analysis() if "match" not in exclusions else None,
        cv_rewrite=_make_cv_rewrite() if "rewrite" not in exclusions else None,
        cv_rewrite_grounding_review=None,
        keyword_placement_plan=_make_keyword_plan() if "keyword_plan" not in exclusions else None,
        story_bank=_make_story_bank() if "story_bank" not in exclusions else None,
        tailored_cv_draft=_make_tailored_draft() if "tailored_draft" not in exclusions else None,
        tailored_cv_grounding_review=None,
        tailored_cv_claim_review=None,
        cover_letter=None,
        cover_letter_grounding_review=None,
        claim_validation=None,
        interview_prep=None,
    )


class MockOrchestrator:
    """Mock implementing WorkspaceFeatureOrchestratorProtocol."""

    def __init__(
        self,
        runs: tuple[RunSummary, ...] = (),
        snapshot: ReviewWorkspaceSnapshot | None = None,
    ):
        self._runs = runs
        self._snapshot = snapshot or _make_full_snapshot()

    def list_session_runs(self, session_id: str) -> tuple[RunSummary, ...]:
        return self._runs

    def load_review_workspace_snapshot(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> ReviewWorkspaceSnapshot:
        return self._snapshot

    def load_persisted_run_result(self, *, session_id: str, run_id: str) -> object:
        return MagicMock()


class FakeResult:
    """Fake result with missing session attributes."""

    pass


def test_build_review_workspace_feature_slots_returns_slots_for_full_snapshot() -> None:
    orchestrator = MockOrchestrator(runs=())

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "keyword planner" in slot_names
    assert "story bank" in slot_names
    assert "tailored draft" in slot_names


def test_build_review_workspace_feature_slots_includes_run_diff_when_multiple_runs() -> None:
    snapshot = _make_full_snapshot()
    other_run = RunSummary(
        session_id="session-123",
        run_id="run-000",
        flow_key="full",
        status="completed",
        started_at=datetime(2026, 3, 20, 16, 0, tzinfo=UTC),
        completed_at=datetime(2026, 3, 20, 17, 0, tzinfo=UTC),
    )
    orchestrator = MockOrchestrator(runs=(other_run, snapshot.run), snapshot=snapshot)

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "run diff" in slot_names


def test_build_review_workspace_feature_slots_excludes_run_diff_when_single_run() -> None:
    snapshot = _make_full_snapshot()
    orchestrator = MockOrchestrator(runs=(snapshot.run,), snapshot=snapshot)

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "run diff" not in slot_names


def test_build_review_workspace_feature_slots_returns_empty_when_missing_session() -> None:
    orchestrator = MockOrchestrator()

    result = build_review_workspace_feature_slots(
        current_result=FakeResult(),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    assert result == ()


def test_build_review_workspace_feature_slots_returns_empty_when_missing_run_id() -> None:
    orchestrator = MockOrchestrator()

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(session=MagicMock(session_id="session-123", active_run_id="")),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    assert result == ()


def test_build_review_workspace_feature_slots_orders_by_order_field() -> None:
    snapshot = _make_full_snapshot()
    other_run = RunSummary(
        session_id="session-123",
        run_id="run-000",
        flow_key="full",
        status="completed",
        started_at=datetime(2026, 3, 20, 16, 0, tzinfo=UTC),
        completed_at=datetime(2026, 3, 20, 17, 0, tzinfo=UTC),
    )
    orchestrator = MockOrchestrator(runs=(other_run, snapshot.run), snapshot=snapshot)

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    assert len(result) == 4
    orders = [slot.order for slot in result]
    assert orders == sorted(orders)


def test_keyword_planner_excluded_without_match_analysis() -> None:
    orchestrator = MockOrchestrator(snapshot=_make_snapshot_without(match=True))

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "keyword planner" not in slot_names


def test_story_bank_excluded_without_match_analysis() -> None:
    orchestrator = MockOrchestrator(snapshot=_make_snapshot_without(match=True))

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "story bank" not in slot_names


def test_tailored_cv_excluded_without_cv_rewrite() -> None:
    orchestrator = MockOrchestrator(snapshot=_make_snapshot_without(rewrite=True))

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "tailored draft" not in slot_names


def test_keyword_planner_requires_ats_audit() -> None:
    orchestrator = MockOrchestrator(snapshot=_make_snapshot_without(ats=True))

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "keyword planner" not in slot_names


def test_story_bank_renders_without_ats() -> None:
    orchestrator = MockOrchestrator(snapshot=_make_snapshot_without(ats=True))

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "story bank" in slot_names


def test_tailored_cv_requires_match_analysis() -> None:
    orchestrator = MockOrchestrator(snapshot=_make_snapshot_without(match=True))

    result = build_review_workspace_feature_slots(
        current_result=MagicMock(
            session=MagicMock(session_id="session-123", active_run_id="run-001")
        ),
        orchestrator=orchestrator,
        settings=MagicMock(),
    )

    slot_names = [slot.name for slot in result]
    assert "tailored draft" not in slot_names
