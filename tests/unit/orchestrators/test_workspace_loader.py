from datetime import UTC, datetime
from pathlib import Path

import pytest

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.workspace_loader import ReviewWorkspaceSnapshotLoader
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import ClaimValidationArtifactReview
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.keyword_planner import KeywordPlacementPlanResult
from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftResult
from ai_cv_assistant.schemas.workspace import RunArtifactPointer, RunManifest
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import ArtifactStoreError
from ai_cv_assistant.storage.run_store import RunStore
from ai_cv_assistant.storage.session_store import SessionStore


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def build_parsed_document(source_name: str) -> ParsedDocument:
    return ParsedDocument(
        raw_text="Jane Doe built KPI dashboards.",
        markdown_text="# Parsed",
        document_metadata=DocumentMetadata(source_name=source_name, file_extension=".pdf"),
        parsing_notes=[],
    )


def build_candidate_profile() -> CandidateProfile:
    return CandidateProfile(full_name="Jane Doe", headline="Data Analyst", skills=["SQL"])


def build_ats_audit() -> ATSAuditResult:
    return ATSAuditResult(
        section_clarity_score=82,
        keyword_coverage_score=71,
        parseability_score=88,
        experience_specificity_score=76,
        format_risk_score=22,
        overall_ats_score=78,
        strengths=["Clear chronology"],
        issues=[],
        missing_keywords=["ETL"],
        rewrite_targets=[],
        summary="Solid ATS baseline.",
    )


def build_keyword_plan() -> KeywordPlacementPlanResult:
    return KeywordPlacementPlanResult.model_validate(
        {
            "overview": "Use evidence-first placement.",
            "items": [
                {
                    "keyword": "ETL",
                    "importance": "high",
                    "coverage_status": "missing_supportable",
                    "why_it_matters": "Role-relevant keyword.",
                    "recommended_sections": [{"section": "Experience"}],
                    "suggested_direction": "Anchor ETL wording to existing workflow evidence.",
                }
            ],
        }
    )


def build_story_bank() -> StoryBankResult:
    return StoryBankResult.model_validate(
        {
            "overview": "Stories cluster around analytics delivery.",
            "cards": [
                {
                    "title": "Dashboard delivery",
                    "theme": "Analytics execution",
                    "summary": "Built KPI dashboards for leadership.",
                    "star": {"action": "Built weekly KPI dashboards for leadership."},
                    "best_use_cases": ["behavioral_interview"],
                    "source_evidence": [
                        {
                            "excerpt": "Built weekly KPI dashboards for leadership.",
                            "source_type": "experience",
                            "source_label": "Data Analyst at Example Corp",
                        }
                    ],
                }
            ],
        }
    )


def build_tailored_cv_draft() -> TailoredCVDraftResult:
    return TailoredCVDraftResult.model_validate(
        {
            "overview": "Tailored draft overview.",
            "headline": "Data Analyst | SQL | Python",
            "sections": [
                {
                    "kind": "summary",
                    "title": "Summary",
                    "blocks": [{"kind": "paragraph", "content": "Grounded summary."}],
                }
            ],
        }
    )


def test_workspace_loader_hydrates_partial_snapshot_from_manifest(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    loader = ReviewWorkspaceSnapshotLoader(
        settings=settings,
        session_store=session_store,
        run_store=run_store,
        artifact_store=artifact_store,
    )

    session = session_store.create_session()
    parsed_document_path = artifact_store.save_json_artifact(
        session.session_id,
        "parsed_document",
        build_parsed_document("resume.pdf"),
        run_id="run-123",
    )
    candidate_profile_path = artifact_store.save_json_artifact(
        session.session_id,
        "candidate_profile",
        build_candidate_profile(),
        run_id="run-123",
    )
    ats_audit_path = artifact_store.save_json_artifact(
        session.session_id,
        "ats_audit",
        build_ats_audit(),
        run_id="run-123",
    )
    session_store.update_session(
        session.session_id,
        {
            "status": "completed",
            "parsed_document_path": str(parsed_document_path),
            "candidate_profile_path": str(candidate_profile_path),
            "ats_audit_path": str(ats_audit_path),
        },
    )
    manifest = RunManifest(
        session_id=session.session_id,
        run_id="run-123",
        flow_key="ats_only",
        status="completed",
        started_at=datetime(2026, 4, 11, 9, 0, tzinfo=UTC),
        completed_at=datetime(2026, 4, 11, 9, 2, tzinfo=UTC),
        artifact_paths=[
            RunArtifactPointer(artifact_key="parsed_document", path=str(parsed_document_path)),
            RunArtifactPointer(artifact_key="candidate_profile", path=str(candidate_profile_path)),
            RunArtifactPointer(artifact_key="ats_audit", path=str(ats_audit_path)),
        ],
        latest_result_metrics={"ats_score": 78},
    )
    manifest_path = artifact_store.save_run_manifest(manifest)
    run_store.upsert_run(manifest, manifest_path=str(manifest_path))

    snapshot = loader.load_snapshot(session.session_id, "run-123")

    assert snapshot.run.run_id == "run-123"
    assert snapshot.parsed_document is not None
    assert snapshot.candidate_profile is not None
    assert snapshot.ats_audit is not None
    assert snapshot.match_analysis is None


def test_workspace_loader_skips_missing_artifact_files_for_partial_runs(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    loader = ReviewWorkspaceSnapshotLoader(
        settings=settings,
        session_store=session_store,
        run_store=run_store,
        artifact_store=artifact_store,
    )

    session = session_store.create_session()
    parsed_document_path = artifact_store.save_json_artifact(
        session.session_id,
        "parsed_document",
        build_parsed_document("resume.pdf"),
        run_id="run-123",
    )
    manifest = RunManifest(
        session_id=session.session_id,
        run_id="run-123",
        flow_key="full",
        status="failed",
        started_at=datetime(2026, 4, 11, 9, 0, tzinfo=UTC),
        completed_at=datetime(2026, 4, 11, 9, 1, tzinfo=UTC),
        artifact_paths=[
            RunArtifactPointer(artifact_key="parsed_document", path=str(parsed_document_path)),
            RunArtifactPointer(
                artifact_key="claim_validation",
                path=str(
                    tmp_path
                    / "data"
                    / "artifacts"
                    / session.session_id
                    / "run-123"
                    / "claim_validation.json"
                ),
            ),
        ],
        error_message="pipeline failed",
    )
    session_store.update_session(
        session.session_id, {"status": "failed", "last_error": "pipeline failed"}
    )
    manifest_path = artifact_store.save_run_manifest(manifest)
    run_store.upsert_run(manifest, manifest_path=str(manifest_path))

    snapshot = loader.load_snapshot(session.session_id, "run-123")

    assert snapshot.parsed_document is not None
    assert snapshot.claim_validation is None
    assert snapshot.manifest.error_message == "pipeline failed"


def test_workspace_loader_rejects_artifact_paths_outside_requested_run(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    loader = ReviewWorkspaceSnapshotLoader(
        settings=settings,
        session_store=session_store,
        run_store=run_store,
        artifact_store=artifact_store,
    )

    session = session_store.create_session()
    other_run_path = artifact_store.save_json_artifact(
        session.session_id,
        "parsed_document",
        build_parsed_document("resume.pdf"),
        run_id="run-other",
    )
    manifest = RunManifest(
        session_id=session.session_id,
        run_id="run-123",
        flow_key="ats_only",
        status="completed",
        started_at=datetime(2026, 4, 11, 9, 0, tzinfo=UTC),
        completed_at=datetime(2026, 4, 11, 9, 2, tzinfo=UTC),
        artifact_paths=[
            RunArtifactPointer(artifact_key="parsed_document", path=str(other_run_path))
        ],
    )
    session_store.update_session(session.session_id, {"status": "completed"})
    manifest_path = artifact_store.save_run_manifest(manifest)
    run_store.upsert_run(manifest, manifest_path=str(manifest_path))

    with pytest.raises(ArtifactStoreError, match="does not belong"):
        loader.load_snapshot(session.session_id, "run-123")


def test_workspace_loader_hydrates_new_authoring_feature_artifacts(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    loader = ReviewWorkspaceSnapshotLoader(
        settings=settings,
        session_store=session_store,
        run_store=run_store,
        artifact_store=artifact_store,
    )

    session = session_store.create_session()
    keyword_plan_path = artifact_store.save_json_artifact(
        session.session_id,
        "keyword_placement_plan",
        build_keyword_plan(),
        run_id="run-123",
    )
    story_bank_path = artifact_store.save_json_artifact(
        session.session_id,
        "story_bank",
        build_story_bank(),
        run_id="run-123",
    )
    tailored_cv_path = artifact_store.save_json_artifact(
        session.session_id,
        "tailored_cv_draft",
        build_tailored_cv_draft(),
        run_id="run-123",
    )
    tailored_cv_grounding_path = artifact_store.save_json_artifact(
        session.session_id,
        "tailored_cv_grounding_review",
        GroundingReviewResult(verdict="pass", summary="Grounded."),
        run_id="run-123",
    )
    tailored_cv_claim_path = artifact_store.save_json_artifact(
        session.session_id,
        "tailored_cv_claim_review",
        ClaimValidationArtifactReview(summary="No unsupported claims."),
        run_id="run-123",
    )
    manifest = RunManifest(
        session_id=session.session_id,
        run_id="run-123",
        flow_key="full",
        status="completed",
        started_at=datetime(2026, 4, 11, 9, 0, tzinfo=UTC),
        completed_at=datetime(2026, 4, 11, 9, 2, tzinfo=UTC),
        artifact_paths=[
            RunArtifactPointer(artifact_key="keyword_placement_plan", path=str(keyword_plan_path)),
            RunArtifactPointer(artifact_key="story_bank", path=str(story_bank_path)),
            RunArtifactPointer(artifact_key="tailored_cv_draft", path=str(tailored_cv_path)),
            RunArtifactPointer(
                artifact_key="tailored_cv_grounding_review",
                path=str(tailored_cv_grounding_path),
            ),
            RunArtifactPointer(
                artifact_key="tailored_cv_claim_review",
                path=str(tailored_cv_claim_path),
            ),
        ],
    )
    session_store.update_session(session.session_id, {"status": "completed"})
    manifest_path = artifact_store.save_run_manifest(manifest)
    run_store.upsert_run(manifest, manifest_path=str(manifest_path))

    snapshot = loader.load_snapshot(session.session_id, "run-123")

    assert snapshot.keyword_placement_plan is not None
    assert snapshot.story_bank is not None
    assert snapshot.tailored_cv_draft is not None
    assert snapshot.tailored_cv_grounding_review is not None
    assert snapshot.tailored_cv_claim_review is not None
