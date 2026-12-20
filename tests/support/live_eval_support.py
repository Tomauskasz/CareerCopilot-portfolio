from __future__ import annotations

import json
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deepeval.evaluate import evaluate
from deepeval.evaluate.configs import AsyncConfig, CacheConfig, DisplayConfig, ErrorConfig
from deepeval.evaluate.types import EvaluationResult
from deepeval.test_case import LLMTestCase

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators import (
    AnalysisRunResult,
    build_default_cv_assistant_orchestrator,
)
from tests.support.fixture_flow_support import build_fixture_orchestrator
from tests.support.service_stack_support import (
    EvalScenario,
    build_junior_fixture_service_orchestrator,
    load_eval_scenarios,
    model_to_json,
    run_scenario,
)

REAL_BACKEND_ATS_ONLY_SCENARIO = EvalScenario(
    scenario_id="real-backend-ats-only",
    candidate_fixture="sample_candidate_cv.pdf",
    job_fixture="sample_job_description.docx",
    flow="ats_only",
    expected_properties=(
        "uses the real backend ATS-only flow with real PDF and DOCX parsing",
        "returns a specific ATS audit grounded in the provided CV and role context",
        "persists real ATS-only backend artifacts under the test data directory",
    ),
)


@dataclass(frozen=True, slots=True)
class ScenarioRun:
    scenario: EvalScenario
    result: AnalysisRunResult


def build_live_eval_settings(tmp_path: Path) -> AppSettings:
    return AppSettings().model_copy(update={"data_dir": tmp_path / "data"})


def run_live_eval_scenarios(
    tmp_path: Path,
    scenario_ids: Sequence[str] | None = None,
) -> tuple[AppSettings, dict[str, ScenarioRun]]:
    settings = build_live_eval_settings(tmp_path)
    scenario_runs: dict[str, ScenarioRun] = {}
    for scenario in load_eval_scenarios(scenario_ids):
        if scenario.scenario_id == "junior-analyst-fit":
            orchestrator, *_ = build_junior_fixture_service_orchestrator(
                tmp_path / scenario.scenario_id
            )
        else:
            orchestrator = build_fixture_orchestrator(tmp_path / scenario.scenario_id)
        scenario_runs[scenario.scenario_id] = ScenarioRun(
            scenario=scenario,
            result=run_scenario(
                orchestrator,
                scenario,
                staging_dir=tmp_path / "staged-inputs" / scenario.scenario_id,
            ),
        )
    return settings, scenario_runs


def run_real_backend_ats_only_scenario(tmp_path: Path) -> tuple[AppSettings, ScenarioRun]:
    settings = build_live_eval_settings(tmp_path)
    orchestrator = build_default_cv_assistant_orchestrator(settings=settings)
    staged_input_dir = tmp_path / "staged-inputs" / REAL_BACKEND_ATS_ONLY_SCENARIO.scenario_id
    staged_cv = _stage_binary_input(
        _repo_fixture_path("sample_candidate_cv.pdf"), staged_input_dir, "candidate"
    )
    staged_job = _stage_binary_input(
        _repo_fixture_path("sample_job_description.docx"),
        staged_input_dir,
        "job-description",
    )
    result = orchestrator.run_ats_only(
        cv_file_path=staged_cv,
        job_description_file_path=staged_job,
    )
    return settings, ScenarioRun(scenario=REAL_BACKEND_ATS_ONLY_SCENARIO, result=result)


def build_ats_audit_cases(runs: Sequence[ScenarioRun]) -> list[LLMTestCase]:
    cases: list[LLMTestCase] = []
    for run in _runs_with_artifact(runs, "ats_audit"):
        assert run.result.ats_audit is not None
        cases.append(
            LLMTestCase(
                name=f"ats-audit-{run.scenario.scenario_id}",
                tags=["ats_audit", run.scenario.scenario_id],
                input=_build_eval_input(run.scenario, run.result),
                actual_output=model_to_json(run.result.ats_audit),
                expected_output=(
                    "A useful ATS audit should be specific to the CV and role context, highlight "
                    "clear strengths or risks, and suggest practical rewrite targets."
                ),
                retrieval_context=_build_retrieval_context(run.result),
                additional_metadata={
                    "stage": "ats_audit",
                    "scenario_id": run.scenario.scenario_id,
                    "flow": run.scenario.flow,
                },
            )
        )
    return cases


def build_match_analysis_cases(runs: Sequence[ScenarioRun]) -> list[LLMTestCase]:
    cases: list[LLMTestCase] = []
    for run in _runs_with_artifact(runs, "match_analysis"):
        assert run.result.match_analysis is not None
        cases.append(
            LLMTestCase(
                name=f"match-analysis-{run.scenario.scenario_id}",
                tags=["match_analysis", run.scenario.scenario_id],
                input=_build_eval_input(run.scenario, run.result),
                actual_output=model_to_json(run.result.match_analysis),
                expected_output=(
                    "A relevant match analysis should explain fit using grounded CV evidence, note "
                    "meaningful missing skills when present, and stay focused on the target role."
                ),
                retrieval_context=_build_retrieval_context(run.result),
                additional_metadata={
                    "stage": "match_analysis",
                    "scenario_id": run.scenario.scenario_id,
                    "flow": run.scenario.flow,
                },
            )
        )
    return cases


def build_cover_letter_cases(runs: Sequence[ScenarioRun]) -> list[LLMTestCase]:
    cases: list[LLMTestCase] = []
    for run in _runs_with_artifact(runs, "cover_letter"):
        assert run.result.cover_letter is not None
        cases.append(
            LLMTestCase(
                name=f"cover-letter-{run.scenario.scenario_id}",
                tags=["cover_letter", run.scenario.scenario_id],
                input=_build_eval_input(run.scenario, run.result),
                actual_output=model_to_json(run.result.cover_letter),
                expected_output=(
                    "The cover letters stay grounded in the candidate CV, reflect the role "
                    "context, and avoid invented facts or unsupported achievements."
                ),
                retrieval_context=_build_retrieval_context(run.result),
                additional_metadata={
                    "stage": "cover_letter",
                    "scenario_id": run.scenario.scenario_id,
                    "flow": run.scenario.flow,
                },
            )
        )
    return cases


def build_interview_prep_cases(runs: Sequence[ScenarioRun]) -> list[LLMTestCase]:
    cases: list[LLMTestCase] = []
    for run in _runs_with_artifact(runs, "interview_prep"):
        assert run.result.interview_prep is not None
        cases.append(
            LLMTestCase(
                name=f"interview-prep-{run.scenario.scenario_id}",
                tags=["interview_prep", run.scenario.scenario_id],
                input=_build_eval_input(run.scenario, run.result),
                actual_output=model_to_json(run.result.interview_prep),
                expected_output=(
                    "The interview prep should stay grounded in candidate evidence, reflect role "
                    "gaps when present, and ask practical role-specific questions."
                ),
                retrieval_context=_build_retrieval_context(run.result),
                additional_metadata={
                    "stage": "interview_prep",
                    "scenario_id": run.scenario.scenario_id,
                    "flow": run.scenario.flow,
                },
            )
        )
    return cases


def evaluate_and_persist(
    *,
    report_name: str,
    test_cases: list[LLMTestCase],
    metrics: list[Any],
    settings: AppSettings,
) -> tuple[EvaluationResult, Path]:
    evaluation_result = evaluate(
        test_cases=test_cases,
        metrics=metrics,
        async_config=AsyncConfig(run_async=False),
        display_config=DisplayConfig(show_indicator=False, print_results=False),
        cache_config=CacheConfig(write_cache=False, use_cache=False),
        error_config=ErrorConfig(ignore_errors=False, skip_on_missing_params=False),
    )
    report_path = _write_report(report_name, evaluation_result, settings)
    return evaluation_result, report_path


def summarize_failures(evaluation_result: EvaluationResult) -> str:
    failures: list[str] = []
    for test_result in evaluation_result.test_results:
        if test_result.success:
            continue
        metrics_data = getattr(test_result, "metrics_data", None) or []
        for metric in metrics_data:
            if getattr(metric, "success", False):
                continue
            metric_name = getattr(metric, "name", "metric")
            reason = getattr(metric, "reason", None) or getattr(metric, "error", None) or "failed"
            failures.append(f"{test_result.name}: {metric_name} - {reason}")
    return "\n".join(failures)


def _runs_with_artifact(runs: Sequence[ScenarioRun], artifact_name: str) -> list[ScenarioRun]:
    return [run for run in runs if getattr(run.result, artifact_name) is not None]


def _build_eval_input(scenario: EvalScenario, result: AnalysisRunResult) -> str:
    assert result.parsed_document is not None
    job_text = result.job_description.raw_text if result.job_description is not None else "None"
    return (
        f"Scenario: {scenario.scenario_id}\n"
        f"Flow: {scenario.flow}\n"
        f"Expected properties:\n- "
        + "\n- ".join(scenario.expected_properties)
        + "\n\nParsed CV:\n"
        + result.parsed_document.raw_text
        + "\n\nJob description:\n"
        + job_text
    )


def _build_retrieval_context(result: AnalysisRunResult) -> list[str]:
    assert result.parsed_document is not None
    context = [result.parsed_document.raw_text]
    if result.job_description is not None:
        context.append(result.job_description.raw_text)
    return context


def _write_report(
    report_name: str, evaluation_result: EvaluationResult, settings: AppSettings
) -> Path:
    report_dir = settings.data_dir / "eval_results"
    report_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    report_path = report_dir / f"{report_name}-{timestamp}.json"
    payload = {
        "report_name": report_name,
        "generated_at": datetime.now(UTC).isoformat(),
        "evaluation_model": settings.openai_model,
        "test_run_id": evaluation_result.test_run_id,
        "confident_link": evaluation_result.confident_link,
        "test_results": [
            _serialize_test_result(test_result) for test_result in evaluation_result.test_results
        ],
    }
    report_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    return report_path


def _repo_fixture_path(name: str) -> Path:
    return Path(__file__).resolve().parents[1] / "fixtures" / name


def _stage_binary_input(source_path: Path, staging_dir: Path, prefix: str) -> Path:
    staging_dir.mkdir(parents=True, exist_ok=True)
    staged_path = staging_dir / f"{prefix}{source_path.suffix}"
    shutil.copy2(source_path, staged_path)
    return staged_path


def _serialize_test_result(test_result: Any) -> dict[str, Any]:
    return {
        "name": test_result.name,
        "success": test_result.success,
        "input": test_result.input,
        "actual_output": test_result.actual_output,
        "expected_output": test_result.expected_output,
        "retrieval_context": test_result.retrieval_context,
        "additional_metadata": test_result.additional_metadata,
        "metrics": [_serialize_metric(metric) for metric in (test_result.metrics_data or [])],
    }


def _serialize_metric(metric: Any) -> dict[str, Any]:
    return {
        "name": getattr(metric, "name", None),
        "threshold": getattr(metric, "threshold", None),
        "success": getattr(metric, "success", None),
        "score": getattr(metric, "score", None),
        "reason": getattr(metric, "reason", None),
        "strict_mode": getattr(metric, "strict_mode", None),
        "evaluation_model": getattr(metric, "evaluation_model", None),
        "error": getattr(metric, "error", None),
        "evaluation_cost": getattr(metric, "evaluation_cost", None),
        "verbose_logs": getattr(metric, "verbose_logs", None),
    }
