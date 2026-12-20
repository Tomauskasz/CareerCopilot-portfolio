from pathlib import Path

import pytest
from pydantic import HttpUrl
from tests.support.service_fakes import FailingSessionStore, build_candidate_profile

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import (
    CandidateProfile,
    EducationItem,
    ExperienceItem,
    ProjectItem,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.services.errors import ProfileExtractionServiceError
from ai_cv_assistant.services.profile_extraction_service import ProfileExtractionService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingProfileGenerator:
    def __init__(self, candidate_profile: CandidateProfile) -> None:
        self.candidate_profile = candidate_profile
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CandidateProfile],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CandidateProfile:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.candidate_profile


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def build_parsed_document() -> ParsedDocument:
    fixture_path = Path(__file__).resolve().parents[2] / "fixtures" / "profile_extraction_cv.txt"
    raw_text = fixture_path.read_text(encoding="utf-8")
    return ParsedDocument(
        raw_text=raw_text,
        markdown_text=raw_text,
        document_metadata=DocumentMetadata(
            source_name="resume.pdf",
            file_extension=".pdf",
        ),
        parsing_notes=[],
    )


def test_extract_profile_persists_artifact_and_session_path(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    service = ProfileExtractionService(
        profile_generator=RecordingProfileGenerator(build_candidate_profile()),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    profile = service.extract_profile(build_parsed_document(), session_id=session.session_id)
    reloaded_session = session_store.get_session(session.session_id)
    loaded_profile = artifact_store.load_json_artifact(
        session.session_id,
        "candidate_profile",
        model=CandidateProfile,
    )

    assert profile.full_name == "Jane Doe"
    assert reloaded_session.candidate_profile_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "candidate_profile.json"
    )
    assert loaded_profile.full_name == "Jane Doe"


def test_extract_profile_cleans_up_artifact_on_session_update_failure(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    service = ProfileExtractionService(
        profile_generator=RecordingProfileGenerator(build_candidate_profile()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(session.session_id),
    )

    with pytest.raises(ProfileExtractionServiceError):
        service.extract_profile(build_parsed_document(), session_id=session.session_id)

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "candidate_profile.json"
    assert not artifact_path.exists()
    assert real_session_store.get_session(session.session_id).candidate_profile_path is None


def test_extract_profile_persists_grounded_filtered_profile(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    hallucinated_profile = CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        skills=["Python", "SQL", "dbt"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                achievements=["Built weekly KPI dashboards for leadership."],
            ),
            ExperienceItem(
                role="Analytics Engineer",
                company="Invented Labs",
                achievements=["Built Airflow pipelines for cross-functional teams."],
            ),
        ],
        projects=[
            ProjectItem(
                name="Built weekly KPI dashboards for leadership.",
                description="Built weekly KPI dashboards for leadership.",
                technologies=["Python", "dbt"],
            )
        ],
        certifications=["SQL", "AWS Certified Developer"],
    )
    service = ProfileExtractionService(
        profile_generator=RecordingProfileGenerator(hallucinated_profile),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    profile = service.extract_profile(build_parsed_document(), session_id=session.session_id)
    loaded_profile = artifact_store.load_json_artifact(
        session.session_id,
        "candidate_profile",
        model=CandidateProfile,
    )

    assert profile.skills == ["Python", "SQL"]
    assert profile.full_name_source_excerpt == "Jane Doe"
    assert profile.headline_source_excerpt == "Data Analyst"
    assert len(profile.experience) == 1
    assert profile.experience[0].company == "Example Corp"
    assert (
        profile.experience[0].source_excerpt == "Data Analyst | Example Corp | 2023-01 to Present"
    )
    assert profile.experience[0].field_source_excerpts == {
        "role": "Data Analyst | Example Corp | 2023-01 to Present",
        "company": "Data Analyst | Example Corp | 2023-01 to Present",
    }
    assert len(profile.projects) == 1
    assert profile.projects[0].name == "Built weekly KPI dashboards for leadership."
    assert profile.projects[0].technologies == ["Python"]
    assert profile.projects[0].source_excerpt == "- Built weekly KPI dashboards for leadership."
    assert profile.projects[0].field_source_excerpts == {
        "name": "- Built weekly KPI dashboards for leadership."
    }
    assert profile.projects[0].technology_source_excerpts == {"Python": "Python, SQL, Streamlit"}
    assert profile.certifications == ["SQL"]
    assert profile.skill_source_excerpts == {
        "Python": "Python, SQL, Streamlit",
        "SQL": "Python, SQL, Streamlit",
    }
    assert profile.certification_source_excerpts == {"SQL": "Python, SQL, Streamlit"}
    assert profile.language_source_excerpts == {}
    assert loaded_profile == profile


def test_extract_profile_persists_pruned_top_level_summary_fields(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    hallucinated_profile = CandidateProfile(
        full_name="Jane Doe",
        headline="Senior Analytics Manager",
        summary="Led experimentation strategy across ETL programs.",
        location="Berlin, Germany",
        languages=["English", "Polish", "German"],
    )
    service = ProfileExtractionService(
        profile_generator=RecordingProfileGenerator(hallucinated_profile),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    profile = service.extract_profile(build_parsed_document(), session_id=session.session_id)
    loaded_profile = artifact_store.load_json_artifact(
        session.session_id,
        "candidate_profile",
        model=CandidateProfile,
    )

    assert profile.headline is None
    assert profile.summary is None
    assert profile.location is None
    assert profile.location_source_excerpt is None
    assert profile.languages == ["English", "Polish"]
    assert profile.language_source_excerpts == {
        "English": "English, Polish",
        "Polish": "English, Polish",
    }
    assert profile.headline_source_excerpt is None
    assert profile.summary_source_excerpt is None
    assert loaded_profile == profile


def test_extract_profile_persists_pruned_full_name_and_language_provenance(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    hallucinated_profile = CandidateProfile(
        full_name="Jane Q. Doe",
        languages=["English", "Polish", "German"],
    )
    service = ProfileExtractionService(
        profile_generator=RecordingProfileGenerator(hallucinated_profile),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    profile = service.extract_profile(build_parsed_document(), session_id=session.session_id)
    loaded_profile = artifact_store.load_json_artifact(
        session.session_id,
        "candidate_profile",
        model=CandidateProfile,
    )

    assert profile.full_name is None
    assert profile.full_name_source_excerpt is None
    assert profile.languages == ["English", "Polish"]
    assert profile.language_source_excerpts == {
        "English": "English, Polish",
        "Polish": "English, Polish",
    }
    assert loaded_profile == profile


def test_extract_profile_persists_pruned_nested_scalar_fields(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    hallucinated_profile = CandidateProfile(
        full_name="Jane Doe",
        phone="+49 555 000 999",
        linkedin_url=HttpUrl("https://linkedin.com/in/invented-profile"),
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                start_date="2020-01",
                end_date="2022-12",
                location="Berlin, Germany",
                employment_type="Contract",
                achievements=["Built weekly KPI dashboards for leadership."],
            )
        ],
        projects=[
            ProjectItem(
                name="Built weekly KPI dashboards for leadership.",
                role="Project lead",
                description="Built weekly KPI dashboards for leadership.",
                technologies=["Python"],
                url=HttpUrl("https://portfolio.example.com/projects/kpi-dashboard"),
            )
        ],
        education=[
            EducationItem(
                institution="University of Warsaw",
                degree="BSc in Economics",
                field_of_study="Finance",
                start_date="2018-09",
                end_date="2021-06",
                location="Berlin, Germany",
            )
        ],
    )
    service = ProfileExtractionService(
        profile_generator=RecordingProfileGenerator(hallucinated_profile),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    profile = service.extract_profile(build_parsed_document(), session_id=session.session_id)
    loaded_profile = artifact_store.load_json_artifact(
        session.session_id,
        "candidate_profile",
        model=CandidateProfile,
    )

    assert profile.phone is None
    assert profile.linkedin_url is None
    assert profile.experience[0].start_date is None
    assert profile.experience[0].end_date is None
    assert profile.experience[0].location is None
    assert profile.experience[0].employment_type is None
    assert (
        profile.experience[0].source_excerpt == "Data Analyst | Example Corp | 2023-01 to Present"
    )
    assert profile.experience[0].field_source_excerpts == {
        "role": "Data Analyst | Example Corp | 2023-01 to Present",
        "company": "Data Analyst | Example Corp | 2023-01 to Present",
    }
    assert profile.projects[0].role is None
    assert profile.projects[0].url is None
    assert profile.projects[0].source_excerpt == "- Built weekly KPI dashboards for leadership."
    assert profile.projects[0].field_source_excerpts == {
        "name": "- Built weekly KPI dashboards for leadership."
    }
    assert profile.projects[0].technology_source_excerpts == {"Python": "Python, SQL, Streamlit"}
    assert profile.education[0].field_of_study is None
    assert profile.education[0].start_date is None
    assert profile.education[0].end_date is None
    assert profile.education[0].location is None
    assert (
        profile.education[0].source_excerpt
        == "BSc in Economics | University of Warsaw | 2019-10 to 2022-06"
    )
    assert profile.education[0].field_source_excerpts == {
        "institution": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "degree": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
    }
    assert loaded_profile == profile


def test_extract_profile_persists_without_unsupported_project_name_or_institution(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    hallucinated_profile = CandidateProfile(
        full_name="Jane Doe",
        projects=[
            ProjectItem(
                name="Invented project codename",
                description="Built weekly KPI dashboards for leadership.",
                technologies=["Python"],
            )
        ],
        education=[
            EducationItem(
                institution="Invented Academy",
                degree="BSc in Economics",
                start_date="2019-10",
            )
        ],
    )
    service = ProfileExtractionService(
        profile_generator=RecordingProfileGenerator(hallucinated_profile),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    profile = service.extract_profile(build_parsed_document(), session_id=session.session_id)
    loaded_profile = artifact_store.load_json_artifact(
        session.session_id,
        "candidate_profile",
        model=CandidateProfile,
    )

    assert profile.projects == []
    assert profile.education == []
    assert loaded_profile == profile
