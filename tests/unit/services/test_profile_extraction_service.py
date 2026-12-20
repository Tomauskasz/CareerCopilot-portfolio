from pathlib import Path

import pytest
from pydantic import BaseModel, HttpUrl
from tests.support.service_fakes import (
    BrokenReadSessionStore,
    FakeArtifactStore,
    FakeSessionStore,
    build_candidate_profile,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.schemas.candidate import (
    CandidateProfile,
    EducationItem,
    ExperienceItem,
    ProjectItem,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.services.errors import (
    ProfileExtractionPromptError,
    ProfileExtractionServiceError,
)
from ai_cv_assistant.services.profile_extraction_service import ProfileExtractionService


class FakeProfileGenerator:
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


class FailingProfileGenerator:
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
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class FailingFormatProfileGenerator:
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
        raise OpenAIResponseFormatError("OpenAI response could not be parsed.")


class WrongProfileModel(BaseModel):
    unsupported: str


class WrongShapeProfileGenerator:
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
        return WrongProfileModel(unsupported="value")  # type: ignore[return-value]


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


def test_profile_extraction_prompt_asset_contains_grounding_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "profile_extraction.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "Do not guess" in prompt_text
    assert "Do not invent" in prompt_text
    assert "schema-compliant `CandidateProfile`" in prompt_text
    assert "normalize it to `https://...`" in prompt_text
    assert "If a structured fact cannot be tied to the parsed CV text, omit it" in prompt_text


def test_extract_profile_loads_prompt_calls_generator_and_updates_session(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    generator = FakeProfileGenerator(build_candidate_profile())
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ProfileExtractionService(
        profile_generator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    profile = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert profile.full_name == "Jane Doe"
    assert generator.calls[0]["text_format"] is CandidateProfile
    assert generator.calls[0]["instructions"] == "Profile extraction instructions"
    assert "ParsedDocument JSON" in str(generator.calls[0]["input_text"])
    assert artifact_store.calls == [("session-123", "candidate_profile", profile)]
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "candidate_profile_path": str(
                    tmp_path / "artifacts" / "session-123" / "candidate_profile.json"
                ),
            },
        )
    ]
    assert profile.full_name_source_excerpt == "Jane Doe"
    assert profile.location_source_excerpt == "Warsaw, Poland"
    assert profile.language_source_excerpts == {
        "English": "English, Polish",
        "Polish": "English, Polish",
    }
    assert profile.experience[0].field_source_excerpts == {
        "role": "Data Analyst | Example Corp | 2023-01 to Present",
        "company": "Data Analyst | Example Corp | 2023-01 to Present",
        "start_date": "Data Analyst | Example Corp | 2023-01 to Present",
        "end_date": "Data Analyst | Example Corp | 2023-01 to Present",
    }


def test_extract_profile_captures_expected_core_facts_from_fixture(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    fixture_profile = build_candidate_profile().model_copy(
        update={
            "summary": (
                "Data analyst with Python and SQL experience delivering KPI dashboards and "
                "business reporting."
            ),
            "education": [
                EducationItem(
                    institution="University of Warsaw",
                    degree="BSc in Economics",
                    start_date="2019-10",
                    end_date="2022-06",
                )
            ],
        }
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(fixture_profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    extracted = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert extracted.full_name == "Jane Doe"
    assert extracted.headline == "Data Analyst"
    assert extracted.summary == (
        "Data analyst with Python and SQL experience delivering KPI dashboards and "
        "business reporting."
    )
    assert extracted.email == "jane.doe@example.com"
    assert extracted.location == "Warsaw, Poland"
    assert extracted.full_name_source_excerpt == "Jane Doe"
    assert extracted.headline_source_excerpt == "Data Analyst"
    assert extracted.summary_source_excerpt == (
        "Data analyst with Python and SQL experience delivering KPI dashboards and "
        "business reporting."
    )
    assert extracted.location_source_excerpt == "Warsaw, Poland"
    assert extracted.skills == ["Python", "SQL", "Streamlit"]
    assert extracted.skill_source_excerpts == {
        "Python": "Python, SQL, Streamlit",
        "SQL": "Python, SQL, Streamlit",
        "Streamlit": "Python, SQL, Streamlit",
    }
    assert extracted.languages == ["English", "Polish"]
    assert extracted.language_source_excerpts == {
        "English": "English, Polish",
        "Polish": "English, Polish",
    }
    assert len(extracted.experience) == 1
    assert extracted.experience[0].role == "Data Analyst"
    assert extracted.experience[0].company == "Example Corp"
    assert extracted.experience[0].start_date == "2023-01"
    assert extracted.experience[0].end_date == "Present"
    assert extracted.experience[0].achievements == [
        "Built weekly KPI dashboards for leadership.",
        "Automated SQL reporting for recurring business reviews.",
    ]
    assert extracted.experience[0].field_source_excerpts == {
        "role": "Data Analyst | Example Corp | 2023-01 to Present",
        "company": "Data Analyst | Example Corp | 2023-01 to Present",
        "start_date": "Data Analyst | Example Corp | 2023-01 to Present",
        "end_date": "Data Analyst | Example Corp | 2023-01 to Present",
    }
    assert (
        extracted.experience[0].source_excerpt == "Data Analyst | Example Corp | 2023-01 to Present"
    )
    assert len(extracted.education) == 1
    assert extracted.education[0].institution == "University of Warsaw"
    assert extracted.education[0].degree == "BSc in Economics"
    assert extracted.education[0].start_date == "2019-10"
    assert extracted.education[0].end_date == "2022-06"
    assert extracted.education[0].field_source_excerpts == {
        "institution": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "degree": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "start_date": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "end_date": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
    }
    assert extracted.projects == []
    assert extracted.certifications == []
    assert "dbt" not in extracted.skills
    assert "Airflow" not in extracted.skills


def test_extract_profile_allows_incomplete_fields_from_model(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    incomplete_profile = CandidateProfile(full_name="Jane Doe")
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(incomplete_profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    profile = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert profile.full_name == "Jane Doe"
    assert profile.skills == []
    assert profile.experience == []


def test_extract_profile_prunes_hallucinated_top_level_skills(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    hallucinated_profile = build_candidate_profile().model_copy(
        update={"skills": ["Python", "SQL", "dbt", "Airflow"]}
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(hallucinated_profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    profile = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert profile.skills == ["Python", "SQL"]


def test_extract_profile_prunes_unsupported_summary_headline_location_and_languages(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    hallucinated_profile = build_candidate_profile().model_copy(
        update={
            "headline": "Senior Analytics Manager",
            "summary": "Led experimentation strategy across ETL programs.",
            "location": "Berlin, Germany",
            "languages": ["English", "Polish", "German"],
        }
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(hallucinated_profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    profile = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert profile.headline is None
    assert profile.summary is None
    assert profile.location is None
    assert profile.location_source_excerpt is None
    assert profile.languages == ["English", "Polish"]
    assert profile.language_source_excerpts == {
        "English": "English, Polish",
        "Polish": "English, Polish",
    }


def test_extract_profile_prunes_unsupported_full_name_and_language_provenance(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    hallucinated_profile = build_candidate_profile().model_copy(
        update={
            "full_name": "Jane Q. Doe",
            "languages": ["English", "Polish", "German"],
        }
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(hallucinated_profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    profile = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert profile.full_name is None
    assert profile.full_name_source_excerpt is None
    assert profile.languages == ["English", "Polish"]
    assert profile.language_source_excerpts == {
        "English": "English, Polish",
        "Polish": "English, Polish",
    }


def test_extract_profile_drops_unsupported_experience_items(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    hallucinated_experience = ExperienceItem(
        role="Analytics Engineer",
        company="Invented Labs",
        achievements=["Built Airflow pipelines for cross-functional teams."],
        skills=["Airflow", "dbt"],
    )
    profile = build_candidate_profile().model_copy(
        update={"experience": [build_candidate_profile().experience[0], hallucinated_experience]}
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    extracted = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert len(extracted.experience) == 1
    assert extracted.experience[0].role == "Data Analyst"
    assert extracted.experience[0].company == "Example Corp"


def test_extract_profile_prunes_unsupported_project_certification_and_education_fields(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    profile = build_candidate_profile().model_copy(
        update={
            "projects": [
                ProjectItem(
                    name="Built weekly KPI dashboards for leadership.",
                    description="Built weekly KPI dashboards for leadership.",
                    technologies=["Python", "Streamlit", "dbt"],
                ),
                ProjectItem(
                    name="Agent platform",
                    description="Built autonomous orchestration for client systems.",
                    technologies=["n8n"],
                ),
            ],
            "certifications": ["SQL", "AWS Certified Developer"],
            "education": [
                EducationItem(
                    institution="University of Warsaw",
                    degree="BSc in Economics",
                    highlights=["Graduated with honors", "Business reporting focus"],
                ),
                EducationItem(
                    institution="Invented Academy",
                    degree="MSc in AI",
                ),
            ],
        }
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    extracted = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert len(extracted.projects) == 1
    assert extracted.projects[0].name == "Built weekly KPI dashboards for leadership."
    assert extracted.projects[0].technologies == ["Python", "Streamlit"]
    assert extracted.projects[0].source_excerpt == "- Built weekly KPI dashboards for leadership."
    assert extracted.projects[0].field_source_excerpts == {
        "name": "- Built weekly KPI dashboards for leadership."
    }
    assert extracted.projects[0].technology_source_excerpts == {
        "Python": "Python, SQL, Streamlit",
        "Streamlit": "Python, SQL, Streamlit",
    }
    assert extracted.certifications == ["SQL"]
    assert len(extracted.education) == 1
    assert extracted.education[0].institution == "University of Warsaw"
    assert extracted.education[0].highlights == []
    assert extracted.education[0].field_source_excerpts == {
        "institution": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "degree": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
    }


def test_extract_profile_drops_project_with_unsupported_name_even_if_description_matches(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    profile = build_candidate_profile().model_copy(
        update={
            "projects": [
                ProjectItem(
                    name="Invented project codename",
                    description="Built weekly KPI dashboards for leadership.",
                    technologies=["Python"],
                )
            ]
        }
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    extracted = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert extracted.projects == []


def test_extract_profile_drops_education_with_unsupported_institution_even_if_degree_matches(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    profile = build_candidate_profile().model_copy(
        update={
            "education": [
                EducationItem(
                    institution="Invented Academy",
                    degree="BSc in Economics",
                    start_date="2019-10",
                )
            ]
        }
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    extracted = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert extracted.education == []


def test_extract_profile_prunes_unsupported_nested_scalar_fields_and_contact_fragments(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    profile = build_candidate_profile().model_copy(
        update={
            "phone": "+49 555 000 999",
            "linkedin_url": HttpUrl("https://linkedin.com/in/invented-profile"),
            "portfolio_url": HttpUrl("https://portfolio.example.com"),
            "experience": [
                ExperienceItem(
                    role="Data Analyst",
                    company="Example Corp",
                    start_date="2023-01",
                    end_date="Present",
                    location="Berlin, Germany",
                    employment_type="Full-time",
                    achievements=["Built weekly KPI dashboards for leadership."],
                ),
                ExperienceItem(
                    role="Data Analyst",
                    company="Example Corp",
                    start_date="2020-01",
                    end_date="2022-12",
                    location="Berlin, Germany",
                    employment_type="Contract",
                    achievements=["Built weekly KPI dashboards for leadership."],
                ),
            ],
            "projects": [
                ProjectItem(
                    name="Built weekly KPI dashboards for leadership.",
                    role="Project lead",
                    description="Built weekly KPI dashboards for leadership.",
                    technologies=["Python", "Streamlit"],
                    url=HttpUrl("https://portfolio.example.com/projects/kpi-dashboard"),
                )
            ],
            "education": [
                EducationItem(
                    institution="University of Warsaw",
                    degree="BSc in Economics",
                    field_of_study="Data Science",
                    start_date="2019-10",
                    end_date="2022-06",
                    location="Berlin, Germany",
                    highlights=["Business reporting focus"],
                ),
                EducationItem(
                    institution="University of Warsaw",
                    degree="BSc in Economics",
                    field_of_study="Finance",
                    start_date="2018-09",
                    end_date="2021-06",
                    location="Berlin, Germany",
                    highlights=["Business reporting focus"],
                ),
            ],
        }
    )
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(profile),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    extracted = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert extracted.phone is None
    assert extracted.linkedin_url is None
    assert extracted.portfolio_url is None
    assert extracted.experience[0].start_date == "2023-01"
    assert extracted.experience[0].end_date == "Present"
    assert extracted.experience[0].location is None
    assert extracted.experience[0].employment_type is None
    assert extracted.experience[0].field_source_excerpts == {
        "role": "Data Analyst | Example Corp | 2023-01 to Present",
        "company": "Data Analyst | Example Corp | 2023-01 to Present",
        "start_date": "Data Analyst | Example Corp | 2023-01 to Present",
        "end_date": "Data Analyst | Example Corp | 2023-01 to Present",
    }
    assert extracted.experience[1].start_date is None
    assert extracted.experience[1].end_date is None
    assert extracted.experience[1].location is None
    assert extracted.experience[1].employment_type is None
    assert extracted.experience[1].field_source_excerpts == {
        "role": "Data Analyst | Example Corp | 2023-01 to Present",
        "company": "Data Analyst | Example Corp | 2023-01 to Present",
    }
    assert extracted.projects[0].role is None
    assert extracted.projects[0].description == "Built weekly KPI dashboards for leadership."
    assert extracted.projects[0].url is None
    assert extracted.projects[0].source_excerpt == "- Built weekly KPI dashboards for leadership."
    assert extracted.projects[0].field_source_excerpts == {
        "name": "- Built weekly KPI dashboards for leadership."
    }
    assert extracted.projects[0].technology_source_excerpts == {
        "Python": "Python, SQL, Streamlit",
        "Streamlit": "Python, SQL, Streamlit",
    }
    assert extracted.education[0].field_of_study is None
    assert extracted.education[0].start_date == "2019-10"
    assert extracted.education[0].end_date == "2022-06"
    assert extracted.education[0].location is None
    assert extracted.education[0].institution == "University of Warsaw"
    assert extracted.education[0].field_source_excerpts == {
        "institution": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "degree": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "start_date": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "end_date": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
    }
    assert extracted.education[1].field_of_study is None
    assert extracted.education[1].start_date is None
    assert extracted.education[1].end_date is None
    assert extracted.education[1].location is None
    assert extracted.education[1].field_source_excerpts == {
        "institution": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
        "degree": "BSc in Economics | University of Warsaw | 2019-10 to 2022-06",
    }
    assert (
        extracted.experience[0].source_excerpt == "Data Analyst | Example Corp | 2023-01 to Present"
    )


def test_extract_profile_adds_experience_source_excerpt_from_role_line(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(build_candidate_profile()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    extracted = service.extract_profile(build_parsed_document(), session_id="session-123")

    assert (
        extracted.experience[0].source_excerpt == "Data Analyst | Example Corp | 2023-01 to Present"
    )


def test_extract_profile_rejects_missing_prompt_asset(tmp_path: Path) -> None:
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(build_candidate_profile()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "missing.md",
    )

    with pytest.raises(ProfileExtractionPromptError):
        service.extract_profile(build_parsed_document(), session_id="session-123")


def test_extract_profile_rejects_empty_prompt_asset(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("   ", encoding="utf-8")
    service = ProfileExtractionService(
        profile_generator=FakeProfileGenerator(build_candidate_profile()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ProfileExtractionPromptError):
        service.extract_profile(build_parsed_document(), session_id="session-123")


def test_extract_profile_wraps_generator_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ProfileExtractionService(
        profile_generator=FailingProfileGenerator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ProfileExtractionServiceError):
        service.extract_profile(build_parsed_document(), session_id="session-123")

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_extract_profile_wraps_openai_format_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    service = ProfileExtractionService(
        profile_generator=FailingFormatProfileGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ProfileExtractionServiceError):
        service.extract_profile(build_parsed_document(), session_id="session-123")


def test_extract_profile_revalidates_wrong_generator_output(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ProfileExtractionService(
        profile_generator=WrongShapeProfileGenerator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ProfileExtractionServiceError):
        service.extract_profile(build_parsed_document(), session_id="session-123")

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_extract_profile_rejects_missing_session_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    generator = FakeProfileGenerator(build_candidate_profile())
    session_store = FakeSessionStore()
    service = ProfileExtractionService(
        profile_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ProfileExtractionServiceError):
        service.extract_profile(build_parsed_document(), session_id="missing-session")

    assert generator.calls == []


def test_extract_profile_wraps_session_read_failures_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "profile_extraction.md"
    prompt_path.write_text("Profile extraction instructions", encoding="utf-8")
    generator = FakeProfileGenerator(build_candidate_profile())
    service = ProfileExtractionService(
        profile_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=BrokenReadSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ProfileExtractionServiceError, match="could not be read"):
        service.extract_profile(build_parsed_document(), session_id="session-123")

    assert generator.calls == []
