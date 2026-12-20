import logging
from pathlib import Path

import numpy as np
import pytest
from pydantic import BaseModel
from tests.support.service_fakes import (
    BrokenReadSessionStore,
    FailingArtifactStore,
    FailingSessionStore,
    FakeArtifactStore,
    FakeSessionStore,
)

from ai_cv_assistant.adapters.errors import (
    EmbeddingComputationError,
    OpenAIRequestAdapterError,
    OpenAIResponseFormatError,
)
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.matching import RequirementItem, RequirementMatch
from ai_cv_assistant.services.errors import MatchAnalysisPromptError, MatchAnalysisServiceError
from ai_cv_assistant.services.match_analysis_service import MatchAnalysisService


class FakeMatchGenerator:
    def __init__(
        self,
        requirements: list[RequirementItem],
        explanation_payload: dict[str, object],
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
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        if text_format.__name__ == "RequirementExtractionResult":
            return text_format(requirements=self.requirements)
        if text_format.__name__ == "MatchExplanationResponse":
            return text_format(**self.explanation_payload)
        raise AssertionError(f"Unexpected text_format {text_format.__name__}")


class FailingMatchGenerator:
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
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class FailingFormatMatchGenerator:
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
        raise OpenAIResponseFormatError("OpenAI response could not be parsed.")


class WrongMatchModel(BaseModel):
    unsupported: str


class WrongShapeGenerator:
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
        return WrongMatchModel(unsupported="value")


class DictExplanationGenerator:
    def __init__(
        self, requirements: list[RequirementItem], explanation_payload: dict[str, object]
    ) -> None:
        self.requirements = requirements
        self.explanation_payload = explanation_payload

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
        if text_format.__name__ == "RequirementExtractionResult":
            return {"requirements": self.requirements}  # type: ignore[return-value]
        return self.explanation_payload  # type: ignore[return-value]


class FakeEmbeddingAdapter:
    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self.vectors = vectors
        self.calls: list[list[str]] = []

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        self.calls.append(texts)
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
        a_norm = float(np.linalg.norm(a))
        b_norm = float(np.linalg.norm(b))
        if a_norm == 0.0 or b_norm == 0.0:
            raise EmbeddingComputationError("zero vector")
        return float(np.dot(a, b) / (a_norm * b_norm))


class FailingEmbeddingAdapter(FakeEmbeddingAdapter):
    def __init__(self) -> None:
        super().__init__({})

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        raise EmbeddingComputationError("embedding failure")


class InvalidShapeEmbeddingAdapter(FakeEmbeddingAdapter):
    def embed_texts(self, texts: list[str]) -> np.ndarray:
        self.calls.append(texts)
        return np.ones((len(texts), 1, 1), dtype=np.float32)


def build_candidate_profile() -> CandidateProfile:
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
                achievements=[
                    "Built weekly KPI dashboards for leadership.",
                    "Automated SQL reporting for recurring business reviews.",
                ],
            )
        ],
        languages=["English"],
    )


def build_job_description() -> ParsedDocument:
    return ParsedDocument(
        raw_text=(
            "Need a data analyst who can build dashboards, run ETL pipelines, "
            "and work with experimentation."
        ),
        markdown_text="# Job description",
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf",
            file_extension=".pdf",
        ),
        parsing_notes=[],
    )


def build_short_job_description() -> ParsedDocument:
    return ParsedDocument(
        raw_text="SQL analyst",
        markdown_text="SQL analyst",
        document_metadata=DocumentMetadata(source_name="short-jd.txt", file_extension=".txt"),
        parsing_notes=[],
    )


def build_noisy_job_description() -> ParsedDocument:
    fixture_path = (
        Path(__file__).resolve().parents[2]
        / "fixtures"
        / "orchestrator_product_reporting_job_description.txt"
    )
    raw_text = fixture_path.read_text(encoding="utf-8")
    raw_text += (
        "\n\nBenefits\n"
        "- Competitive salary\n"
        "- Hybrid work\n"
        "- Great culture\n\n"
        "About us\n"
        "- Fast-growing company"
    )
    return ParsedDocument(
        raw_text=raw_text,
        markdown_text=raw_text,
        document_metadata=DocumentMetadata(
            source_name="noisy-job-description.txt",
            file_extension=".txt",
        ),
        parsing_notes=[],
    )


def build_lithuanian_job_description() -> ParsedDocument:
    return ParsedDocument(
        raw_text="Ieškome duomenų analitiko, kuris kurtų KPI ataskaitas ir dirbtų su SQL bei ETL.",
        markdown_text="# Job description",
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf",
            file_extension=".pdf",
        ),
        parsing_notes=[],
    )


def build_parsed_cv() -> ParsedDocument:
    return ParsedDocument(
        raw_text=(
            "Jane Doe\n"
            "Data analyst with Python and SQL experience delivering KPI dashboards.\n"
            "Built weekly KPI dashboards for leadership.\n"
            "Automated SQL reporting for recurring business reviews."
        ),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )


def build_requirements() -> list[RequirementItem]:
    return [
        RequirementItem(
            requirement="Build dashboards in Python and SQL",
            category="analytics",
            importance="required",
        ),
        RequirementItem(
            requirement="Run ETL pipelines",
            category="data engineering",
            importance="required",
        ),
        RequirementItem(
            requirement="Lead experimentation strategy",
            category="experimentation",
            importance="preferred",
        ),
    ]


def build_explanation_payload() -> dict[str, object]:
    return {
        "matched_requirements": [
            {
                "requirement": {
                    "requirement": "Build dashboards in Python and SQL",
                    "category": "analytics",
                    "importance": "required",
                },
                "explanation": "The profile shows direct dashboard delivery with Python and SQL.",
            }
        ],
        "partial_matches": [
            {
                "requirement": {
                    "requirement": "Run ETL pipelines",
                    "category": "data engineering",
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


def test_match_explainer_prompt_asset_contains_hybrid_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "match_explainer.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "Extract normalized job requirements" in prompt_text
    assert "Do not change the provided scores" in prompt_text
    assert "Do not invent candidate facts" in prompt_text
    assert "candidate profile only as summary context" in prompt_text
    assert "skeptical senior hiring manager" in prompt_text
    assert "Partial overlap is not the same as direct proof" in prompt_text
    assert "95-100" in prompt_text


def test_extract_requirements_loads_prompt_and_returns_typed_items(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    generator = FakeMatchGenerator(build_requirements(), build_explanation_payload())
    service = MatchAnalysisService(
        llm_generator=generator,
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    requirements = service.extract_requirements(build_parsed_cv(), build_job_description())

    assert len(requirements) == 3
    assert requirements[0].importance == "required"
    text_format = generator.calls[0]["text_format"]
    assert isinstance(text_format, type)
    assert text_format.__name__ == "RequirementExtractionResult"
    instructions = str(generator.calls[0]["instructions"])
    assert instructions.startswith("Match analysis instructions")
    assert "required output language: `en`" in instructions
    assert "Return only a RequirementExtractionResult." in instructions


def test_match_analysis_logs_prompt_telemetry_for_both_llm_calls(
    tmp_path: Path,
    caplog,
) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    generator = FakeMatchGenerator(build_requirements(), build_explanation_payload())
    service = MatchAnalysisService(
        llm_generator=generator,
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        settings=AppSettings.model_validate(
            {
                "OPENAI_API_KEY": "test-key",
                "PROMPT_TELEMETRY_ENABLED": True,
            }
        ),
        prompt_path=prompt_path,
    )

    with caplog.at_level(logging.DEBUG):
        service.extract_requirements(build_parsed_cv(), build_job_description())
        service.build_match_result(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            matched_requirements=[],
            partial_matches=[],
            unmatched_requirements=build_requirements(),
            strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
            overall_match_score=70,
        )

    assert "match_analysis.extract_requirements" in caplog.text
    assert "match_analysis.build_match_result" in caplog.text


def test_extract_requirements_accepts_very_short_job_descriptions(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements()[:1], build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    requirements = service.extract_requirements(build_parsed_cv(), build_short_job_description())

    assert len(requirements) == 1


def test_extract_requirements_captures_core_requirements_from_noisy_job_description(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    expected_requirements = [
        RequirementItem(
            requirement="Strong SQL and dashboard development",
            category="analytics",
            importance="required",
        ),
        RequirementItem(
            requirement="Ability to document reporting logic for recurring reviews",
            category="reporting",
            importance="required",
        ),
        RequirementItem(
            requirement="Tableau exposure for shared reporting views",
            category="tools",
            importance="preferred",
        ),
    ]
    generator = FakeMatchGenerator(expected_requirements, build_explanation_payload())
    service = MatchAnalysisService(
        llm_generator=generator,
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    requirements = service.extract_requirements(build_parsed_cv(), build_noisy_job_description())
    input_text = str(generator.calls[0]["input_text"])

    assert [item.requirement for item in requirements] == [
        item.requirement for item in expected_requirements
    ]
    assert [item.importance for item in requirements] == ["required", "required", "preferred"]
    assert "SQL reporting and dashboard delivery" in input_text
    assert "Tableau exposure" in input_text
    assert "Competitive salary" in input_text
    assert "Hybrid work" in input_text
    assert "Great culture" in input_text
    assert all("salary" not in item.requirement.lower() for item in requirements)
    assert all("hybrid" not in item.requirement.lower() for item in requirements)
    assert all("culture" not in item.requirement.lower() for item in requirements)
    assert any("sql" in item.requirement.lower() for item in requirements)
    assert any("tableau" in item.requirement.lower() for item in requirements)


def test_compute_semantic_matches_classifies_scores_and_bounds(tmp_path: Path) -> None:
    embedding_adapter = FakeEmbeddingAdapter(build_embedding_vectors())
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=embedding_adapter,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "unused.md",
    )

    matched, partial, unmatched, strongest_evidence, overall_score = (
        service.compute_semantic_matches(
            build_candidate_profile(),
            build_parsed_cv(),
            build_requirements(),
        )
    )

    assert [item.requirement.requirement for item in matched] == [
        "Build dashboards in Python and SQL"
    ]
    assert [item.requirement.requirement for item in partial] == ["Run ETL pipelines"]
    assert [item.requirement for item in unmatched] == ["Lead experimentation strategy"]
    assert 0 <= overall_score <= 100
    assert strongest_evidence
    assert len(embedding_adapter.calls) == 1


def test_compute_semantic_matches_rejects_profiles_without_usable_evidence(tmp_path: Path) -> None:
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "unused.md",
    )
    blank_profile = CandidateProfile()
    sparse_cv = ParsedDocument(
        raw_text="CV",
        markdown_text="CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )

    with pytest.raises(MatchAnalysisServiceError, match="does not contain enough evidence"):
        service.compute_semantic_matches(blank_profile, sparse_cv, build_requirements())


def test_compute_semantic_matches_rejects_invalid_embedding_shapes(tmp_path: Path) -> None:
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=InvalidShapeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "unused.md",
    )

    with pytest.raises(MatchAnalysisServiceError, match="semantic similarity"):
        service.compute_semantic_matches(
            build_candidate_profile(),
            build_parsed_cv(),
            build_requirements(),
        )


def test_compute_overall_score_weights_required_more_than_preferred() -> None:
    required_heavy = MatchAnalysisService._compute_overall_score([(80, 1.0), (20, 0.5)])
    preferred_heavy = MatchAnalysisService._compute_overall_score([(20, 1.0), (80, 0.5)])

    assert required_heavy > preferred_heavy


def test_match_analysis_service_no_longer_applies_post_score_caps() -> None:
    assert not hasattr(MatchAnalysisService, "_apply_overall_match_cap")


def test_top_unique_evidence_returns_all_unique_candidates() -> None:
    evidence = MatchAnalysisService._top_unique_evidence(
        [
            (95, "Built weekly KPI dashboards for leadership."),
            (91, "Automated SQL reporting for recurring business reviews."),
            (86, "Built weekly KPI dashboards for leadership."),
            (79, "Delivered analytics reports to leadership stakeholders."),
        ]
    )

    assert evidence == [
        "Built weekly KPI dashboards for leadership.",
        "Automated SQL reporting for recurring business reviews.",
        "Delivered analytics reports to leadership stakeholders.",
    ]


def test_parsed_document_evidence_uses_all_non_empty_source_lines() -> None:
    parsed_cv = ParsedDocument(
        raw_text="\n".join([f"Line {index}: concrete evidence" for index in range(25)]),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )

    evidence = MatchAnalysisService._parsed_document_evidence(parsed_cv)

    assert len(evidence) == 25
    assert evidence[0] == "Line 0: concrete evidence"
    assert evidence[-1] == "Line 24: concrete evidence"


def test_run_match_analysis_persists_artifact_and_updates_session(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    generator = FakeMatchGenerator(build_requirements(), build_explanation_payload())
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = MatchAnalysisService(
        llm_generator=generator,
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    result = service.run_match_analysis(
        build_candidate_profile(),
        build_parsed_cv(),
        build_job_description(),
        session_id="session-123",
    )

    assert (
        result.fit_summary
        == "Strong dashboard and SQL fit with some gaps around experimentation leadership."
    )
    assert [call[1] for call in artifact_store.calls] == [
        "match_requirements",
        "match_semantic_snapshot",
        "match_analysis",
    ]
    assert artifact_store.calls[-1] == ("session-123", "match_analysis", result)
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "match_analysis_path": str(
                    tmp_path / "artifacts" / "session-123" / "match_analysis.json"
                ),
            },
        )
    ]
    assert len(generator.calls) == 2
    assert "Parsed CV JSON" in str(generator.calls[1]["input_text"])
    assert "CandidateProfile JSON (summary context only; parsed CV is authoritative):" in str(
        generator.calls[1]["input_text"]
    )
    assert "Source-backed candidate evidence JSON" in str(generator.calls[1]["input_text"])
    assert "markdown_text" not in str(generator.calls[1]["input_text"])
    assert "achievements" not in str(generator.calls[1]["input_text"])


def test_extract_requirements_uses_generation_job_description_prompt_payload(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    generator = FakeMatchGenerator(build_requirements(), build_explanation_payload())
    service = MatchAnalysisService(
        llm_generator=generator,
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    service.extract_requirements(build_parsed_cv(), build_job_description())

    input_text = str(generator.calls[0]["input_text"])
    assert (
        '"raw_text":"Need a data analyst who can build dashboards, run ETL pipelines, and work with experimentation."'
        in input_text
    )
    assert (
        '"raw_source_evidence_lines":["Need a data analyst who can build dashboards, run ETL pipelines, and work with experimentation."]'
        in input_text
    )
    assert '"source_name":"job-description.pdf"' in input_text
    assert "markdown_text" not in input_text
    assert "parsing_notes" not in input_text


def test_build_match_result_rejects_missing_explanations_instead_of_english_fallback(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(
            build_requirements(),
            {
                "matched_requirements": [],
                "partial_matches": build_explanation_payload()["partial_matches"],
                "missing_skills": build_explanation_payload()["missing_skills"],
                "strongest_cv_evidence": build_explanation_payload()["strongest_cv_evidence"],
                "fit_summary": build_explanation_payload()["fit_summary"],
            },
        ),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    matched, partial, unmatched, strongest_evidence, overall_score = (
        service.compute_semantic_matches(
            build_candidate_profile(),
            build_parsed_cv(),
            build_requirements(),
        )
    )

    with pytest.raises(
        MatchAnalysisServiceError, match="omitted one or more requirement explanations"
    ):
        service.build_match_result(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            matched,
            partial,
            unmatched,
            strongest_evidence,
            overall_score,
        )


def test_run_match_analysis_filters_unsupported_explanation_evidence(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    explanation_payload = build_explanation_payload() | {
        "strongest_cv_evidence": ["Invented evidence"],
        "missing_skills": ["Invented skill"],
    }
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), explanation_payload),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.run_match_analysis(
        build_candidate_profile(),
        build_parsed_cv(),
        build_job_description(),
        session_id="session-123",
    )

    assert result.strongest_cv_evidence != ["Invented evidence"]
    assert result.missing_skills == ["Lead experimentation strategy"]


def test_build_match_result_handles_duplicate_requirement_texts_by_category(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    duplicate_requirements = [
        RequirementItem(
            requirement="Work with stakeholders",
            category="communication",
            importance="required",
        ),
        RequirementItem(
            requirement="Work with stakeholders",
            category="leadership",
            importance="preferred",
        ),
    ]
    explanation_payload = {
        "matched_requirements": [
            {
                "requirement": {
                    "requirement": "Work with stakeholders",
                    "category": "communication",
                    "importance": "required",
                },
                "explanation": "Direct communication evidence is present.",
            }
        ],
        "partial_matches": [
            {
                "requirement": {
                    "requirement": "Work with stakeholders",
                    "category": "leadership",
                    "importance": "preferred",
                },
                "explanation": "Leadership evidence is partial.",
            }
        ],
        "missing_skills": [],
        "strongest_cv_evidence": ["Python, SQL, Streamlit"],
        "fit_summary": "Stakeholder work is supported but leadership depth is lighter.",
    }
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(duplicate_requirements, explanation_payload),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    matched = [
        RequirementMatch(
            requirement=duplicate_requirements[0],
            match_score=90,
            matched=True,
            evidence=["Python, SQL, Streamlit"],
        )
    ]
    partial = [
        RequirementMatch(
            requirement=duplicate_requirements[1],
            match_score=55,
            matched=False,
            evidence=["Python, SQL, Streamlit"],
        )
    ]

    result = service.build_match_result(
        build_candidate_profile(),
        build_parsed_cv(),
        build_job_description(),
        matched,
        partial,
        [],
        ["Python, SQL, Streamlit"],
        72,
    )

    assert result.matched_requirements[0].explanation == "Direct communication evidence is present."
    assert result.partial_matches[0].explanation == "Leadership evidence is partial."


def test_build_candidate_evidence_prefers_source_faithful_multilingual_strings() -> None:
    profile = CandidateProfile(
        headline="Duomenų analitikė",
        summary="Kuriu KPI ataskaitas ir automatizuoju SQL ataskaitas.",
        skills=["Python", "SQL", "Power BI"],
        experience=[
            ExperienceItem(
                role="Duomenų analitikė",
                company="Example Corp",
                start_date="2023-01",
                end_date="Dabar",
                achievements=["Kūriau KPI ataskaitas vadovybei."],
            )
        ],
        languages=["Lietuvių", "English"],
    )
    parsed_cv = ParsedDocument(
        raw_text=(
            "Toma Bitvinskaitė\n"
            "Kūriau KPI ataskaitas vadovybei.\n"
            "Automatizavau SQL ataskaitas ir duomenų valymą."
        ),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )

    evidence = MatchAnalysisService._build_candidate_evidence(profile, parsed_cv)

    assert "Kūriau KPI ataskaitas vadovybei." in evidence
    assert "Automatizavau SQL ataskaitas ir duomenų valymą." in evidence
    assert all(not item.startswith("Parsed CV:") for item in evidence)
    assert all(not item.startswith("Experience:") for item in evidence)


def test_build_candidate_evidence_excludes_profile_only_hallucinated_skill() -> None:
    profile = CandidateProfile(
        headline="Data Analyst",
        summary="Data analyst with ETL ownership across analytics systems.",
        skills=["ETL", "Python"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                achievements=["Built weekly KPI dashboards for leadership."],
            )
        ],
    )
    parsed_cv = build_parsed_cv()

    evidence = MatchAnalysisService._build_candidate_evidence(profile, parsed_cv)

    assert "Data analyst with ETL ownership across analytics systems." not in evidence
    assert "ETL" not in evidence
    assert "Built weekly KPI dashboards for leadership." in evidence


def test_compute_semantic_matches_does_not_promote_profile_only_skill_to_match(
    tmp_path: Path,
) -> None:
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "unused.md",
    )
    hallucinated_profile = CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        summary="Data analyst with Python and SQL experience delivering KPI dashboards.",
        skills=["Python", "SQL", "ETL"],
        experience=build_candidate_profile().experience,
    )

    matched, partial, unmatched, strongest_evidence, overall_score = (
        service.compute_semantic_matches(
            hallucinated_profile,
            build_parsed_cv(),
            build_requirements(),
        )
    )

    assert [item.requirement.requirement for item in matched] == [
        "Build dashboards in Python and SQL"
    ]
    assert [item.requirement.requirement for item in partial] == ["Run ETL pipelines"]
    assert [item.requirement for item in unmatched] == ["Lead experimentation strategy"]
    assert "ETL" not in strongest_evidence
    assert overall_score < 100


def test_compute_semantic_matches_prefers_parsed_cv_when_profile_overstates_experience(
    tmp_path: Path,
) -> None:
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "unused.md",
    )
    overstated_profile = CandidateProfile(
        full_name="Jane Doe",
        headline="Experimentation Lead",
        summary="Led experimentation strategy across analytics and ETL programs.",
        skills=["Python", "SQL", "Experimentation"],
        experience=build_candidate_profile().experience,
    )

    matched, partial, unmatched, strongest_evidence, _ = service.compute_semantic_matches(
        overstated_profile,
        build_parsed_cv(),
        build_requirements(),
    )

    assert [item.requirement.requirement for item in matched] == [
        "Build dashboards in Python and SQL"
    ]
    assert [item.requirement.requirement for item in partial] == ["Run ETL pipelines"]
    assert [item.requirement for item in unmatched] == ["Lead experimentation strategy"]
    assert all("experimentation" not in item.lower() for item in strongest_evidence)


def test_filter_supported_evidence_accepts_unicode_normalized_equivalents() -> None:
    import unicodedata

    allowed = ["Kūriau KPI ataskaitas vadovybei."]
    proposed = [unicodedata.normalize("NFD", "Kūriau KPI ataskaitas vadovybei.")]

    filtered = MatchAnalysisService._filter_supported_evidence(allowed, proposed)

    assert filtered == allowed


def test_run_match_analysis_rejects_missing_prompt_asset(tmp_path: Path) -> None:
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "missing.md",
    )

    with pytest.raises(MatchAnalysisPromptError):
        service.extract_requirements(build_parsed_cv(), build_job_description())


def test_run_match_analysis_rejects_empty_prompt_asset(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("   ", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisPromptError):
        service.extract_requirements(build_parsed_cv(), build_job_description())


def test_run_match_analysis_wraps_generator_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FailingMatchGenerator(),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError):
        service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id="session-123",
        )


def test_run_match_analysis_wraps_format_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FailingFormatMatchGenerator(),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError):
        service.build_match_result(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            [],
            [],
            build_requirements(),
            [],
            0,
        )


def test_run_match_analysis_revalidates_wrong_generator_output(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=WrongShapeGenerator(),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError):
        service.extract_requirements(build_parsed_cv(), build_job_description())


def test_run_match_analysis_accepts_valid_dict_output_after_revalidation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=DictExplanationGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.run_match_analysis(
        build_candidate_profile(),
        build_parsed_cv(),
        build_job_description(),
        session_id="session-123",
    )

    assert result.overall_match_score >= 0


def test_run_match_analysis_rejects_missing_session_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    session_store = FakeSessionStore()
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError, match="does not exist"):
        service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id="missing-session",
        )


def test_run_match_analysis_wraps_session_read_failures_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=BrokenReadSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError, match="could not be read"):
        service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id="session-123",
        )


def test_run_match_analysis_wraps_embedding_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FailingEmbeddingAdapter(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError):
        service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id="session-123",
        )


def test_run_match_analysis_wraps_artifact_save_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    session_store = FakeSessionStore()
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FailingArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError):
        service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id="session-123",
        )

    assert session_store.update_calls == []


def test_run_match_analysis_wraps_session_update_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "match_explainer.md"
    prompt_path.write_text("Match analysis instructions", encoding="utf-8")
    service = MatchAnalysisService(
        llm_generator=FakeMatchGenerator(build_requirements(), build_explanation_payload()),
        embedding_adapter=FakeEmbeddingAdapter(build_embedding_vectors()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FailingSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(MatchAnalysisServiceError):
        service.run_match_analysis(
            build_candidate_profile(),
            build_parsed_cv(),
            build_job_description(),
            session_id="session-123",
        )
