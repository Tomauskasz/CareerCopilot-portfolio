# ruff: noqa: E402

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ai_cv_assistant.config import AppSettings

pytestmark = pytest.mark.live_eval

_LIVE_EVAL_ENABLED = bool(AppSettings().openai_api_key) and os.getenv("RUN_LIVE_EVALS") == "1"

if not _LIVE_EVAL_ENABLED:
    pytest.skip("Live evals require OPENAI_API_KEY and RUN_LIVE_EVALS=1.", allow_module_level=True)

from deepeval.evaluate.types import EvaluationResult
from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCaseParams

from tests.support.live_eval_support import (
    REAL_BACKEND_ATS_ONLY_SCENARIO,
    ScenarioRun,
    build_ats_audit_cases,
    build_cover_letter_cases,
    build_interview_prep_cases,
    build_match_analysis_cases,
    evaluate_and_persist,
    run_live_eval_scenarios,
    run_real_backend_ats_only_scenario,
    summarize_failures,
)


@pytest.fixture(scope="module")
def live_eval_runs(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[AppSettings, list[ScenarioRun]]:
    settings, scenario_runs = run_live_eval_scenarios(tmp_path_factory.mktemp("live-evals"))
    return settings, list(scenario_runs.values())


def test_live_ats_audit_usefulness(live_eval_runs: tuple[AppSettings, list[ScenarioRun]]) -> None:
    settings, scenario_runs = live_eval_runs
    metrics = [
        GEval(
            name="ATS Audit Usefulness",
            evaluation_params=[
                LLMTestCaseParams.INPUT,
                LLMTestCaseParams.ACTUAL_OUTPUT,
                LLMTestCaseParams.EXPECTED_OUTPUT,
                LLMTestCaseParams.RETRIEVAL_CONTEXT,
            ],
            criteria=(
                "Assess whether the ATS audit is useful for revising the CV for the target role. "
                "A strong result is specific to the provided CV and role context, highlights "
                "clear strengths or risks, and gives actionable feedback without generic filler."
            ),
            model=settings.openai_model,
            threshold=0.6,
            async_mode=False,
        )
    ]
    evaluation_result, report_path = evaluate_and_persist(
        report_name="live-ats-audit-usefulness",
        test_cases=build_ats_audit_cases(scenario_runs),
        metrics=metrics,
        settings=settings,
    )

    assert _all_success(evaluation_result), _failure_message(evaluation_result, report_path)
    assert report_path.exists()


@pytest.fixture(scope="module")
def real_backend_ats_only_run(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[AppSettings, ScenarioRun]:
    return run_real_backend_ats_only_scenario(tmp_path_factory.mktemp("live-real-backend-ats-only"))


def test_live_real_backend_ats_only_usefulness(
    real_backend_ats_only_run: tuple[AppSettings, ScenarioRun],
) -> None:
    settings, scenario_run = real_backend_ats_only_run
    metrics = [
        GEval(
            name="Real Backend ATS Audit Usefulness",
            evaluation_params=[
                LLMTestCaseParams.INPUT,
                LLMTestCaseParams.ACTUAL_OUTPUT,
                LLMTestCaseParams.EXPECTED_OUTPUT,
                LLMTestCaseParams.RETRIEVAL_CONTEXT,
            ],
            criteria=(
                "Assess whether the ATS audit is useful for revising the CV for the target role. "
                "A strong result is specific to the provided CV and role context, highlights "
                "clear strengths or risks, and gives actionable feedback without generic filler."
            ),
            model=settings.openai_model,
            threshold=0.6,
            async_mode=False,
        )
    ]
    evaluation_result, report_path = evaluate_and_persist(
        report_name=f"live-{REAL_BACKEND_ATS_ONLY_SCENARIO.scenario_id}-ats-audit-usefulness",
        test_cases=build_ats_audit_cases([scenario_run]),
        metrics=metrics,
        settings=settings,
    )

    assert _all_success(evaluation_result), _failure_message(evaluation_result, report_path)
    assert report_path.exists()


def test_live_match_analysis_relevance(
    live_eval_runs: tuple[AppSettings, list[ScenarioRun]],
) -> None:
    settings, scenario_runs = live_eval_runs
    metrics = [
        GEval(
            name="Match Explanation Relevance",
            evaluation_params=[
                LLMTestCaseParams.INPUT,
                LLMTestCaseParams.ACTUAL_OUTPUT,
                LLMTestCaseParams.EXPECTED_OUTPUT,
                LLMTestCaseParams.RETRIEVAL_CONTEXT,
            ],
            criteria=(
                "Assess whether the match analysis is relevant to the role-fit question. A strong "
                "result reflects the candidate evidence and missing skills accurately, focuses on "
                "the target role, and explains the fit clearly rather than restating the input."
            ),
            model=settings.openai_model,
            threshold=0.6,
            async_mode=False,
        ),
    ]
    evaluation_result, report_path = evaluate_and_persist(
        report_name="live-match-analysis-relevance",
        test_cases=build_match_analysis_cases(scenario_runs),
        metrics=metrics,
        settings=settings,
    )

    assert _all_success(evaluation_result), _failure_message(evaluation_result, report_path)
    assert report_path.exists()


def test_live_cover_letter_grounding(live_eval_runs: tuple[AppSettings, list[ScenarioRun]]) -> None:
    settings, scenario_runs = live_eval_runs
    metrics = [
        GEval(
            name="Cover Letter Grounding",
            evaluation_params=[
                LLMTestCaseParams.INPUT,
                LLMTestCaseParams.ACTUAL_OUTPUT,
                LLMTestCaseParams.EXPECTED_OUTPUT,
                LLMTestCaseParams.RETRIEVAL_CONTEXT,
            ],
            criteria=(
                "Assess whether the cover letter variants stay grounded in the provided CV and "
                "role context. A strong result highlights real candidate evidence, reflects the "
                "role, "
                "and avoids invented achievements or unsupported technical claims."
            ),
            model=settings.openai_model,
            threshold=0.65,
            async_mode=False,
        ),
    ]
    evaluation_result, report_path = evaluate_and_persist(
        report_name="live-cover-letter-grounding",
        test_cases=build_cover_letter_cases(scenario_runs),
        metrics=metrics,
        settings=settings,
    )

    assert _all_success(evaluation_result), _failure_message(evaluation_result, report_path)
    assert report_path.exists()


def test_live_interview_prep_relevance(
    live_eval_runs: tuple[AppSettings, list[ScenarioRun]],
) -> None:
    settings, scenario_runs = live_eval_runs
    metrics = [
        GEval(
            name="Interview Prep Relevance",
            evaluation_params=[
                LLMTestCaseParams.INPUT,
                LLMTestCaseParams.ACTUAL_OUTPUT,
                LLMTestCaseParams.EXPECTED_OUTPUT,
                LLMTestCaseParams.RETRIEVAL_CONTEXT,
            ],
            criteria=(
                "Assess whether the interview prep stays grounded in the provided CV and role "
                "context. A strong result highlights real weak areas, asks practical role-specific "
                "questions, and keeps STAR guidance tied to candidate evidence instead of inventing "
                "new experience."
            ),
            model=settings.openai_model,
            threshold=0.55,
            async_mode=False,
        ),
    ]
    evaluation_result, report_path = evaluate_and_persist(
        report_name="live-interview-prep-relevance",
        test_cases=build_interview_prep_cases(scenario_runs),
        metrics=metrics,
        settings=settings,
    )

    assert _all_success(evaluation_result), _failure_message(evaluation_result, report_path)
    assert report_path.exists()


def _all_success(evaluation_result: EvaluationResult) -> bool:
    return all(test_result.success for test_result in evaluation_result.test_results)


def _failure_message(evaluation_result: EvaluationResult, report_path: Path) -> str:
    details = summarize_failures(evaluation_result)
    return f"Live DeepEval checks failed. Report: {report_path}\n{details}"
