from pathlib import Path

import numpy as np
import pytest
from pydantic import BaseModel
from tests.support.service_fakes import (
    FailingSessionStore,
    build_candidate_profile,
    build_job_description,
    build_parsed_cv,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem
from ai_cv_assistant.services.errors import MatchAnalysisServiceError
from ai_cv_assistant.services.match_analysis_service import MatchAnalysisService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingMatchGenerator:
    def __init__(
        self, requirements: list[RequirementItem], explanation_payload: dict[str, object]
    ) -> None:
        self.requirements = requirements
        self.explanation_payload = explanation_payload
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[BaseModel],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> BaseModel:
        self.calls.append({"text_format": text_format, "input_text": input_text})
        if text_format.__name__ == "RequirementExtractionResult":
            return text_format(requirements=self.requirements)
        return text_format(**self.explanation_payload)


class FakeEmbeddingAdapter:
    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self.vectors = vectors

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        return np.array([self._vector_for_text(text) for text in texts], dtype=np.float32)

    def _vector_for_text(self, text: str) -> list[float]:
        if text in self.vectors:
            return self.vectors[text]
        lowered = text.lower()
        if "etl" in lowered:
            return [0.3, 0.95]
        if "experimentation" in lowered:
            return [0.0, 1.0]
        if "dashboard" in lowered or "sql" in lowered or "python" in lowered:
            return [0.8, 0.2]
        return [0.1, 0.0]

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def build_requirements() -> list[RequirementItem]:
    return [
        RequirementItem(requirement="Build dashboards in Python and SQL", importance="required"),
        RequirementItem(requirement="Run ETL pipelines", importance="required"),
        RequirementItem(requirement="Lead experimentation strategy", importance="preferred"),
    ]


def build_explanation_payload() -> dict[str, object]:
    return {
        "matched_requirements": [
            {
                "requirement": {
                    "requirement": "Build dashboards in Python and SQL",
                    "importance": "required",
                },
                "explanation": "The profile shows direct dashboard delivery with Python and SQL.",
            }
        ],
        "partial_matches": [
            {
                "requirement": {
                    "requirement": "Run ETL pipelines",
                    "importance": "required",
                },
                "explanation": (
                    "The profile indicates adjacent data workflow experience but "
                    "limited ETL terminology."
                ),
            }
        ],
        "missing_skills": ["Lead experimentation strategy"],
        "strongest_cv_evidence": [
            "Built weekly KPI dashboards for leadership.",
            "Python, SQL, Streamlit",
        ],
        "fit_summary": (
            "Strong dashboard and SQL fit with some gaps around experimentation leadership."
        ),
    }


def build_embedding_vectors() -> dict[str, list[float]]:
    return {
        "Build dashboards in Python and SQL": [1.0, 0.0],
        "Run ETL pipelines": [0.3, 0.95],
        "Lead experimentation strategy": [0.0, 1.0],
        "Data Analyst": [0.2, 0.0],
        "Data analyst with Python and SQL experience delivering KPI dashboards.": [1.0, 0.0],
        "Python, SQL, Streamlit": [0.9, 0.1],
        "English": [0.1, 0.0],
        "Data Analyst at Example Corp | 2023-01 - Present": [0.6, 0.1],
        "Built weekly KPI dashboards for leadership.": [0.8, 0.2],
        "Automated SQL reporting for recurring business reviews.": [0.75, 0.25],
    }


def test_run_match_analysis_persists_artifact_and_session_path(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    service = MatchAnalysisService(
        llm_generator=RecordingMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    result = service.run_match_analysis(
        build_candidate_profile(),
        build_parsed_cv(),
        build_job_description(),
        session_id=session.session_id,
    )
    reloaded_session = session_store.get_session(session.session_id)
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "match_analysis",
        model=MatchAnalysisResult,
    )
    loaded_requirements = artifact_store.load_json_artifact(
        session.session_id, "match_requirements"
    )
    loaded_snapshot = artifact_store.load_json_artifact(
        session.session_id, "match_semantic_snapshot"
    )

    assert (
        result.fit_summary
        == "Strong dashboard and SQL fit with some gaps around experimentation leadership."
    )
    assert reloaded_session.match_analysis_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "match_analysis.json"
    )
    assert loaded_result.fit_summary == result.fit_summary
    requirements_path = (
        tmp_path / "data" / "artifacts" / session.session_id / "match_requirements.json"
    )
    snapshot_path = (
        tmp_path / "data" / "artifacts" / session.session_id / "match_semantic_snapshot.json"
    )
    assert requirements_path.exists()
    assert snapshot_path.exists()
    assert (
        loaded_requirements["requirements"][0]["requirement"]
        == "Build dashboards in Python and SQL"
    )
    assert loaded_snapshot["overall_match_score"] == result.overall_match_score


def test_run_match_analysis_cleans_up_new_artifact_on_first_run_update_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    failing_service = MatchAnalysisService(
        llm_generator=RecordingMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(session.session_id),
    )

    with pytest.raises(MatchAnalysisServiceError):
        failing_service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id=session.session_id,
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "match_analysis.json"
    assert not artifact_path.exists()
    assert real_session_store.get_session(session.session_id).match_analysis_path is None


def test_run_match_analysis_preserves_existing_artifact_on_rerun_update_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    initial_service = MatchAnalysisService(
        llm_generator=RecordingMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=artifact_store,
        session_store=real_session_store,
    )
    initial_service.run_match_analysis(
        build_candidate_profile(),
        build_parsed_cv(),
        build_job_description(),
        session_id=session.session_id,
    )

    rerun_payload = build_explanation_payload() | {"fit_summary": "Updated rerun summary."}
    failing_service = MatchAnalysisService(
        llm_generator=RecordingMatchGenerator(build_requirements(), rerun_payload),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(
            session.session_id,
            {
                "match_analysis_path": str(
                    tmp_path / "data" / "artifacts" / session.session_id / "match_analysis.json"
                )
            },
        ),
    )

    with pytest.raises(MatchAnalysisServiceError):
        failing_service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id=session.session_id,
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "match_analysis.json"
    assert artifact_path.exists()
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "match_analysis",
        model=MatchAnalysisResult,
    )
    assert loaded_result.fit_summary == "Updated rerun summary."
    assert real_session_store.get_session(session.session_id).match_analysis_path == str(
        artifact_path
    )
