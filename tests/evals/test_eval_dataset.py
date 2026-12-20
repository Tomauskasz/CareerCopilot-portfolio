import json
from pathlib import Path

import pytest

from tests.support import service_stack_support
from tests.support.fixture_flow_support import build_fixture_orchestrator
from tests.support.service_stack_support import FIXTURES_DIR, load_eval_scenarios, run_scenario


def test_eval_dataset_contains_at_least_five_scenarios_with_property_checks() -> None:
    scenarios = load_eval_scenarios()

    assert len(scenarios) >= 5
    for scenario in scenarios:
        assert scenario.scenario_id
        assert scenario.candidate_fixture
        assert scenario.flow in {"full", "ats_only", "interview_only"}
        assert len(scenario.expected_properties) >= 3


def test_eval_dataset_references_existing_fixture_files() -> None:
    scenarios = load_eval_scenarios()

    for scenario in scenarios:
        candidate_path = FIXTURES_DIR / scenario.candidate_fixture
        assert candidate_path.exists()
        if scenario.job_fixture is not None:
            job_path = FIXTURES_DIR / scenario.job_fixture
            assert job_path.exists()


def test_eval_dataset_includes_new_product_analytics_scenarios() -> None:
    scenario_ids = {scenario.scenario_id for scenario in load_eval_scenarios()}

    assert {
        "product-analytics-experiment-fit",
        "product-analytics-tableau-interview",
        "product-platform-gap-review",
    }.issubset(scenario_ids)


def test_eval_dataset_expected_properties_hold_for_fixture_flows(tmp_path: Path) -> None:
    scenarios = load_eval_scenarios()

    for scenario in scenarios:
        result = run_scenario(
            build_fixture_orchestrator(tmp_path / scenario.scenario_id),
            scenario,
            staging_dir=tmp_path / scenario.scenario_id / "staged-inputs",
        )
        scenario_id = scenario.scenario_id
        expected_properties = set(scenario.expected_properties)

        assert result.session.status == "completed", scenario_id
        if scenario_id == "junior-analyst-fit":
            assert result.ats_audit is not None
            assert result.interview_prep is not None
            assert result.match_analysis is not None
            assert "returns a completed session" in expected_properties
            assert "includes ats_audit and interview_prep artifacts" in expected_properties
            assert (
                "keeps match analysis grounded in reporting and SQL evidence" in expected_properties
            )
            assert any(
                evidence in {"SQL", "DASHBOARD"}
                for evidence in result.match_analysis.strongest_cv_evidence
            )
        elif scenario_id == "technical-analytics-engineer":
            assert result.match_analysis is not None
            assert "surfaces dbt and airflow as strong evidence" in expected_properties
            assert "DBT" in result.match_analysis.strongest_cv_evidence
            assert "AIRFLOW" in result.match_analysis.strongest_cv_evidence
            assert "returns one or more cover letter variants" in expected_properties
            assert result.cover_letter is not None and len(result.cover_letter.letters) >= 1
            assert (
                "keeps interview prep aligned with experimentation context" in expected_properties
            )
            assert result.interview_prep is not None
            assert "EXPERIMENT" in (
                result.match_analysis.strongest_cv_evidence + result.match_analysis.missing_skills
            )
        elif scenario_id == "weak-cv-strong-role":
            assert result.match_analysis is not None
            assert "flags missing SQL or experimentation skills" in expected_properties
            assert "SQL" in result.match_analysis.missing_skills
            assert "EXPERIMENT" in result.match_analysis.missing_skills
            assert (
                "preserves candidate facts without inventing technical experience"
                in expected_properties
            )
            assert result.candidate_profile is not None
            assert "dbt" not in [skill.lower() for skill in result.candidate_profile.skills]
            assert "produces weak areas for interview prep" in expected_properties
            assert result.interview_prep is not None
            assert any(
                question.category == "skill_gap" for question in result.interview_prep.questions
            )
        elif scenario_id == "ats-only-no-role-context":
            assert "completes without a job description" in expected_properties
            assert result.ats_audit is not None
            assert result.job_description is None
            assert "returns ats_audit but no cover letters" in expected_properties
            assert result.cover_letter is None
            assert result.interview_prep is None
            assert "keeps the session in completed state" in expected_properties
        elif scenario_id == "interview-only-targeted-gap-review":
            assert "returns interview prep without ats_audit" in expected_properties
            assert result.ats_audit is None
            assert result.interview_prep is not None
            assert "includes a skill_gap question when gaps exist" in expected_properties
            assert any(
                question.category == "skill_gap" for question in result.interview_prep.questions
            )
            assert "keeps weak areas aligned with missing skills" in expected_properties
            assert result.match_analysis is not None
            assert any(
                weak_area in result.match_analysis.missing_skills
                for weak_area in result.interview_prep.weak_areas
            )
        elif scenario_id == "product-analytics-experiment-fit":
            assert result.cover_letter is not None
            assert result.interview_prep is not None
            assert result.match_analysis is not None
            assert "SQL" in result.match_analysis.strongest_cv_evidence
            assert "DASHBOARD" in result.match_analysis.strongest_cv_evidence
            assert "EXPERIMENT" in result.match_analysis.missing_skills
            assert "TABLEAU" in result.match_analysis.missing_skills
            assert any(
                question.category == "skill_gap" for question in result.interview_prep.questions
            )
        elif scenario_id == "product-analytics-tableau-interview":
            assert result.ats_audit is None
            assert result.match_analysis is not None
            assert result.interview_prep is not None
            assert result.cover_letter is None
            assert "TABLEAU" in result.match_analysis.missing_skills
            assert result.interview_prep.weak_areas == ["TABLEAU"]
            assert any(
                question.category == "skill_gap" for question in result.interview_prep.questions
            )
        elif scenario_id == "product-platform-gap-review":
            assert result.ats_audit is None
            assert result.match_analysis is not None
            assert result.interview_prep is not None
            assert result.cover_letter is None
            assert "DBT" in result.match_analysis.missing_skills
            assert "AIRFLOW" in result.match_analysis.missing_skills
            assert result.interview_prep.weak_areas == ["DBT"]
            assert any(
                question.category == "skill_gap" for question in result.interview_prep.questions
            )


def test_load_eval_scenarios_rejects_invalid_flow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    invalid_dataset_path = tmp_path / "invalid_eval_scenarios.json"
    invalid_dataset_path.write_text(
        json.dumps(
            [
                {
                    "scenario_id": "bad-flow",
                    "candidate_fixture": "orchestrator_junior_cv.txt",
                    "job_fixture": None,
                    "flow": "unknown",
                    "expected_properties": ["still should fail"],
                }
            ],
            indent=2,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(service_stack_support, "EVAL_DATASET_PATH", invalid_dataset_path)

    with pytest.raises(ValueError, match="unsupported flow"):
        load_eval_scenarios()


def test_load_eval_scenarios_rejects_non_string_expected_properties(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    invalid_dataset_path = tmp_path / "invalid_eval_properties.json"
    invalid_dataset_path.write_text(
        json.dumps(
            [
                {
                    "scenario_id": "bad-properties",
                    "candidate_fixture": "orchestrator_junior_cv.txt",
                    "job_fixture": None,
                    "flow": "ats_only",
                    "expected_properties": ["valid", 42],
                }
            ],
            indent=2,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(service_stack_support, "EVAL_DATASET_PATH", invalid_dataset_path)

    with pytest.raises(ValueError, match="expected_properties"):
        load_eval_scenarios()


def test_load_eval_scenarios_rejects_unknown_requested_ids() -> None:
    with pytest.raises(ValueError, match="Unknown eval scenario ids"):
        load_eval_scenarios(["does-not-exist"])
