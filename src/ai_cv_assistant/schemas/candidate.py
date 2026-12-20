"""Candidate profile contracts extracted from a CV."""

from pydantic import Field, HttpUrl

from ai_cv_assistant.schemas.base import ContractModel


class EducationItem(ContractModel):
    """A single education entry from the candidate profile."""

    institution: str
    degree: str | None = None
    field_of_study: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None
    highlights: list[str] = Field(default_factory=list)
    source_excerpt: str | None = None
    field_source_excerpts: dict[str, str] = Field(default_factory=dict)


class ExperienceItem(ContractModel):
    """A single work experience entry from the candidate profile."""

    role: str
    company: str
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None
    employment_type: str | None = None
    achievements: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    source_excerpt: str | None = None
    field_source_excerpts: dict[str, str] = Field(default_factory=dict)


class ProjectItem(ContractModel):
    """A project entry relevant to the candidate profile."""

    name: str
    role: str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    url: HttpUrl | None = None
    source_excerpt: str | None = None
    field_source_excerpts: dict[str, str] = Field(default_factory=dict)
    technology_source_excerpts: dict[str, str] = Field(default_factory=dict)


class CandidateProfile(ContractModel):
    """Canonical structured context extracted from a candidate CV."""

    full_name: str | None = None
    full_name_source_excerpt: str | None = None
    headline: str | None = None
    headline_source_excerpt: str | None = None
    summary: str | None = None
    summary_source_excerpt: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    location_source_excerpt: str | None = None
    linkedin_url: HttpUrl | None = None
    portfolio_url: HttpUrl | None = None
    skills: list[str] = Field(default_factory=list)
    skill_source_excerpts: dict[str, str] = Field(default_factory=dict)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    certification_source_excerpts: dict[str, str] = Field(default_factory=dict)
    languages: list[str] = Field(default_factory=list)
    language_source_excerpts: dict[str, str] = Field(default_factory=dict)


__all__ = [
    "CandidateProfile",
    "EducationItem",
    "ExperienceItem",
    "ProjectItem",
]
