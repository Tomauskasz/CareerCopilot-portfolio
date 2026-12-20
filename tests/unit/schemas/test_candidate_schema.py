import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem


def test_candidate_profile_validates_nested_entries() -> None:
    profile = CandidateProfile.model_validate(
        {
            "full_name": "Jane Doe",
            "headline": "Data Analyst",
            "skills": ["Python", "SQL"],
            "experience": [
                {
                    "role": "Data Analyst",
                    "company": "Example Corp",
                    "start_date": "2023-01",
                    "end_date": "2025-02",
                    "achievements": ["Built weekly KPI dashboards"],
                }
            ],
            "projects": [
                {
                    "name": "Retention Analytics",
                    "description": "Modeled retention trends for leadership reviews.",
                    "technologies": ["Python", "Pandas"],
                    "url": "https://example.com/project",
                }
            ],
            "languages": ["English", "Polish"],
        }
    )

    assert profile.experience[0].company == "Example Corp"
    assert str(profile.projects[0].url) == "https://example.com/project"


def test_experience_item_requires_role_and_company() -> None:
    with pytest.raises(ValidationError):
        ExperienceItem.model_validate({"company": "Example Corp"})


def test_candidate_profile_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        CandidateProfile.model_validate(
            {
                "full_name": "Jane Doe",
                "unknown": "value",
            }
        )


def test_candidate_profile_json_schema_contains_nested_sections() -> None:
    schema = CandidateProfile.model_json_schema()

    assert "experience" in schema["properties"]
    assert "education" in schema["properties"]
    assert "$defs" in schema
