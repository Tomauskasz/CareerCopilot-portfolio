"""Profile extraction service backed by a structured LLM prompt."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.adapters.errors import OpenAIAdapterError
from ai_cv_assistant.adapters.openai_adapter import OpenAIAdapter
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import (
    CandidateProfile,
    EducationItem,
    ExperienceItem,
    ProjectItem,
)
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.services.errors import (
    ProfileExtractionPromptError,
    ProfileExtractionServiceError,
)
from ai_cv_assistant.services.language_policy import extract_unicode_tokens, normalize_unicode_text
from ai_cv_assistant.services.persistence_protocols import (
    ArtifactPersistenceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import (
    ArtifactStoreError,
    SessionNotFoundError,
    SessionStoreError,
)
from ai_cv_assistant.storage.session_store import SessionStore

logger = logging.getLogger(__name__)


class ProfileGeneratorProtocol(Protocol):
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CandidateProfile],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CandidateProfile: ...


class ProfileExtractionService:
    """Generate a structured candidate profile from a parsed CV."""

    DEFAULT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "profile_extraction.md"

    def __init__(
        self,
        profile_generator: ProfileGeneratorProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        settings: AppSettings | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._profile_generator = profile_generator or OpenAIAdapter(settings=self._settings)
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._prompt_path = (
            Path(prompt_path) if prompt_path is not None else self.DEFAULT_PROMPT_PATH
        )

    def extract_profile(
        self,
        parsed_document: ParsedDocument,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> CandidateProfile:
        """Extract and persist a candidate profile from a parsed CV document."""

        logger.info("Session %s: extracting candidate profile", session_id)
        self._validate_session_exists(session_id, run_id=run_id)
        instructions = self._load_prompt()
        input_text = self._build_input_text(parsed_document)
        artifact_path: Path | None = None

        try:
            logger.info("Session %s: generating candidate profile with LLM", session_id)
            raw_profile = self._profile_generator.generate_structured(
                input_text=input_text,
                text_format=CandidateProfile,
                instructions=instructions,
            )
            profile = self._coerce_candidate_profile(raw_profile)
            profile = self._ground_candidate_profile(parsed_document, profile)

            logger.info("Session %s: saving candidate profile artifact", session_id)
            artifact_path = self._artifact_store.save_json_artifact(
                session_id,
                "candidate_profile",
                profile,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {"candidate_profile_path": str(artifact_path)},
                expected_active_run_id=run_id,
            )
            logger.info("Session %s: candidate profile ready", session_id)
            return profile
        except (OpenAIAdapterError, ArtifactStoreError, SessionStoreError, ValidationError) as exc:
            self._cleanup_file(artifact_path)
            raise ProfileExtractionServiceError(
                f"Failed to extract a candidate profile for session '{session_id}'."
            ) from exc

    def _load_prompt(self) -> str:
        try:
            prompt_text = self._prompt_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ProfileExtractionPromptError(
                f"Profile extraction prompt could not be loaded from '{self._prompt_path}'."
            ) from exc

        if not prompt_text:
            raise ProfileExtractionPromptError(
                f"Profile extraction prompt at '{self._prompt_path}' is empty."
            )
        return prompt_text

    @staticmethod
    def _coerce_candidate_profile(profile: object) -> CandidateProfile:
        if isinstance(profile, CandidateProfile):
            return profile
        if isinstance(profile, BaseModel):
            return CandidateProfile.model_validate(profile.model_dump(mode="python"))
        return CandidateProfile.model_validate(profile)

    @staticmethod
    def _build_input_text(parsed_document: ParsedDocument) -> str:
        return (
            "Extract a CandidateProfile from the following parsed CV document.\n\n"
            f"ParsedDocument JSON:\n{parsed_document.model_dump_json(indent=2)}"
        )

    @classmethod
    def _ground_candidate_profile(
        cls,
        parsed_document: ParsedDocument,
        profile: CandidateProfile,
    ) -> CandidateProfile:
        source_text = cls._source_text(parsed_document)
        source_tokens = extract_unicode_tokens(source_text)
        grounded_experience = cls._ground_experience_items(
            profile.experience,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        grounded_projects = cls._ground_project_items(
            profile.projects,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        grounded_education = cls._ground_education_items(
            profile.education,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        grounded_skills, skill_source_excerpts = cls._filter_supported_strings_with_provenance(
            profile.skills,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        grounded_certifications, certification_source_excerpts = (
            cls._filter_supported_strings_with_provenance(
                profile.certifications,
                source_text=source_text,
                source_tokens=source_tokens,
            )
        )
        grounded_languages, language_source_excerpts = (
            cls._filter_supported_strings_with_provenance(
                profile.languages,
                source_text=source_text,
                source_tokens=source_tokens,
            )
        )
        grounded_full_name = cls._ground_optional_string(
            profile.full_name,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        grounded_location = cls._ground_optional_string(
            profile.location,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        grounded_headline = cls._ground_optional_string(
            profile.headline,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        grounded_summary = cls._ground_optional_string(
            profile.summary,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        return profile.model_copy(
            update={
                "full_name": grounded_full_name,
                "full_name_source_excerpt": cls._find_optional_string_source_excerpt(
                    grounded_full_name,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "headline": grounded_headline,
                "headline_source_excerpt": cls._find_optional_string_source_excerpt(
                    grounded_headline,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "summary": grounded_summary,
                "summary_source_excerpt": cls._find_optional_string_source_excerpt(
                    grounded_summary,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "email": cls._ground_optional_fragment(
                    profile.email,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "phone": cls._ground_optional_fragment(
                    profile.phone,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "location": grounded_location,
                "location_source_excerpt": cls._find_optional_string_source_excerpt(
                    grounded_location,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "linkedin_url": cls._ground_optional_fragment(
                    profile.linkedin_url,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "portfolio_url": cls._ground_optional_fragment(
                    profile.portfolio_url,
                    source_text=source_text,
                    source_tokens=source_tokens,
                ),
                "skills": grounded_skills,
                "skill_source_excerpts": skill_source_excerpts,
                "experience": grounded_experience,
                "education": grounded_education,
                "projects": grounded_projects,
                "certifications": grounded_certifications,
                "certification_source_excerpts": certification_source_excerpts,
                "languages": grounded_languages,
                "language_source_excerpts": language_source_excerpts,
            }
        )

    @classmethod
    def _ground_optional_string(
        cls,
        value: str | None,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> str | None:
        if not cls._is_supported_fragment(
            value,
            source_text=source_text,
            source_tokens=source_tokens,
        ):
            return None
        return value

    @classmethod
    def _ground_optional_fragment(
        cls,
        value: object | None,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> object | None:
        if value is None:
            return None
        if not cls._is_supported_fragment(
            str(value),
            source_text=source_text,
            source_tokens=source_tokens,
        ):
            return None
        return value

    @staticmethod
    def _source_text(parsed_document: ParsedDocument) -> str:
        return "\n".join(
            part for part in (parsed_document.raw_text, parsed_document.markdown_text) if part
        )

    @classmethod
    def _ground_experience_items(
        cls,
        experience_items: list[ExperienceItem],
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> list[ExperienceItem]:
        grounded: list[ExperienceItem] = []
        for item in experience_items:
            role_supported = cls._is_supported_fragment(
                item.role,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            company_supported = cls._is_supported_fragment(
                item.company,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            combined_supported = cls._is_supported_fragment(
                f"{item.role} {item.company}",
                source_text=source_text,
                source_tokens=source_tokens,
            )
            if not (combined_supported or (role_supported and company_supported)):
                continue
            grounded_start_date = cls._ground_optional_string(
                item.start_date,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_end_date = cls._ground_optional_string(
                item.end_date,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_location = cls._ground_optional_string(
                item.location,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_employment_type = cls._ground_optional_string(
                item.employment_type,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_achievements = cls._filter_supported_strings(
                item.achievements,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_skills = cls._filter_supported_strings(
                item.skills,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            source_excerpt = cls._find_experience_source_excerpt(
                item,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded.append(
                item.model_copy(
                    update={
                        "start_date": grounded_start_date,
                        "end_date": grounded_end_date,
                        "location": grounded_location,
                        "employment_type": grounded_employment_type,
                        "achievements": grounded_achievements,
                        "skills": grounded_skills,
                        "source_excerpt": source_excerpt,
                        "field_source_excerpts": cls._build_field_source_excerpts(
                            {
                                "role": item.role,
                                "company": item.company,
                                "start_date": grounded_start_date,
                                "end_date": grounded_end_date,
                                "location": grounded_location,
                                "employment_type": grounded_employment_type,
                            },
                            source_text=source_text,
                            source_tokens=source_tokens,
                            default_excerpt=source_excerpt,
                        ),
                    }
                )
            )
        return grounded

    @classmethod
    def _ground_project_items(
        cls,
        project_items: list[ProjectItem],
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> list[ProjectItem]:
        grounded: list[ProjectItem] = []
        for item in project_items:
            if not cls._is_supported_fragment(
                item.name,
                source_text=source_text,
                source_tokens=source_tokens,
            ):
                continue
            grounded_role = cls._ground_optional_string(
                item.role,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_description = cls._ground_optional_string(
                item.description,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_technologies = cls._filter_supported_strings(
                item.technologies,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            source_excerpt = cls._find_project_source_excerpt(
                item,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded.append(
                item.model_copy(
                    update={
                        "role": grounded_role,
                        "description": grounded_description,
                        "technologies": grounded_technologies,
                        "url": cls._ground_optional_fragment(
                            item.url,
                            source_text=source_text,
                            source_tokens=source_tokens,
                        ),
                        "source_excerpt": source_excerpt,
                        "field_source_excerpts": cls._build_field_source_excerpts(
                            {
                                "name": item.name,
                                "role": grounded_role,
                            },
                            source_text=source_text,
                            source_tokens=source_tokens,
                            default_excerpt=source_excerpt,
                        ),
                        "technology_source_excerpts": cls._build_string_source_excerpts(
                            grounded_technologies,
                            source_text=source_text,
                            source_tokens=source_tokens,
                            default_excerpt=source_excerpt,
                        ),
                    }
                )
            )
        return grounded

    @classmethod
    def _ground_education_items(
        cls,
        education_items: list[EducationItem],
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> list[EducationItem]:
        grounded: list[EducationItem] = []
        for item in education_items:
            if not cls._is_supported_fragment(
                item.institution,
                source_text=source_text,
                source_tokens=source_tokens,
            ):
                continue
            grounded_degree = cls._ground_optional_string(
                item.degree,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_field_of_study = cls._ground_optional_string(
                item.field_of_study,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_start_date = cls._ground_optional_string(
                item.start_date,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_end_date = cls._ground_optional_string(
                item.end_date,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_location = cls._ground_optional_string(
                item.location,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded_highlights = cls._filter_supported_strings(
                item.highlights,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            source_excerpt = cls._find_education_source_excerpt(
                item,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            grounded.append(
                item.model_copy(
                    update={
                        "degree": grounded_degree,
                        "field_of_study": grounded_field_of_study,
                        "start_date": grounded_start_date,
                        "end_date": grounded_end_date,
                        "location": grounded_location,
                        "highlights": grounded_highlights,
                        "source_excerpt": source_excerpt,
                        "field_source_excerpts": cls._build_field_source_excerpts(
                            {
                                "institution": item.institution,
                                "degree": grounded_degree,
                                "field_of_study": grounded_field_of_study,
                                "start_date": grounded_start_date,
                                "end_date": grounded_end_date,
                                "location": grounded_location,
                            },
                            source_text=source_text,
                            source_tokens=source_tokens,
                            default_excerpt=source_excerpt,
                        ),
                    }
                )
            )
        return grounded

    @classmethod
    def _find_experience_source_excerpt(
        cls,
        item: ExperienceItem,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> str | None:
        candidates = [
            cls._find_source_line(
                f"{item.role} {item.company} {item.start_date or ''} {item.end_date or ''}".strip(),
                source_text=source_text,
                source_tokens=source_tokens,
            ),
            cls._find_source_line(
                f"{item.role} {item.company}".strip(),
                source_text=source_text,
                source_tokens=source_tokens,
            ),
        ]
        for achievement in item.achievements:
            candidates.append(
                cls._find_source_line(
                    achievement,
                    source_text=source_text,
                    source_tokens=source_tokens,
                )
            )
        return next((candidate for candidate in candidates if candidate is not None), None)

    @classmethod
    def _find_project_source_excerpt(
        cls,
        item: ProjectItem,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> str | None:
        return cls._find_source_line(
            item.name,
            source_text=source_text,
            source_tokens=source_tokens,
        ) or cls._find_source_line(
            item.description,
            source_text=source_text,
            source_tokens=source_tokens,
        )

    @classmethod
    def _find_education_source_excerpt(
        cls,
        item: EducationItem,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> str | None:
        candidates = [
            cls._find_source_line(
                (
                    f"{item.degree or ''} {item.institution} {item.start_date or ''} "
                    f"{item.end_date or ''}"
                ).strip(),
                source_text=source_text,
                source_tokens=source_tokens,
            ),
            cls._find_source_line(
                f"{item.degree or ''} {item.institution}".strip(),
                source_text=source_text,
                source_tokens=source_tokens,
            ),
            cls._find_source_line(
                item.institution,
                source_text=source_text,
                source_tokens=source_tokens,
            ),
        ]
        return next((candidate for candidate in candidates if candidate is not None), None)

    @classmethod
    def _find_supported_string_source_excerpt(
        cls,
        value: str,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> str | None:
        if not cls._is_supported_fragment(
            value,
            source_text=source_text,
            source_tokens=source_tokens,
        ):
            return None

        lines = [line.strip() for line in re.split(r"\r?\n", source_text) if line.strip()]
        normalized_value = normalize_unicode_text(value)
        value_tokens = extract_unicode_tokens(value)

        exact_match = cls._best_exact_source_excerpt(lines, normalized_value)
        if exact_match is not None:
            return exact_match

        if not value_tokens:
            return None

        return cls._best_token_source_excerpt(lines, value_tokens)

    @staticmethod
    def _source_line_sort_key(line: str) -> tuple[int, int, str]:
        """Return the sort key that prefers shorter, tighter source excerpts."""

        return (len(extract_unicode_tokens(line)), len(line), line)

    @classmethod
    def _best_exact_source_excerpt(
        cls,
        lines: list[str],
        normalized_value: str,
    ) -> str | None:
        """Return the tightest line that contains the normalized source value."""

        exact_matches = [line for line in lines if normalized_value in normalize_unicode_text(line)]
        if not exact_matches:
            return None
        return min(exact_matches, key=cls._source_line_sort_key)

    @classmethod
    def _best_token_source_excerpt(
        cls,
        lines: list[str],
        value_tokens: set[str],
    ) -> str | None:
        """Return the tightest line whose tokens cover the requested value tokens."""

        token_matches = [
            line for line in lines if value_tokens.issubset(extract_unicode_tokens(line))
        ]
        if not token_matches:
            return None
        return min(token_matches, key=cls._source_line_sort_key)

    @classmethod
    def _find_optional_string_source_excerpt(
        cls,
        value: str | None,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> str | None:
        if value is None:
            return None
        return cls._find_supported_string_source_excerpt(
            value,
            source_text=source_text,
            source_tokens=source_tokens,
        )

    @classmethod
    def _build_field_source_excerpts(
        cls,
        field_values: dict[str, str | None],
        *,
        source_text: str,
        source_tokens: set[str],
        default_excerpt: str | None = None,
    ) -> dict[str, str]:
        provenance: dict[str, str] = {}
        for field_name, value in field_values.items():
            if value is None:
                continue
            if default_excerpt is not None and cls._is_supported_fragment(
                value,
                source_text=default_excerpt,
                source_tokens=extract_unicode_tokens(default_excerpt),
            ):
                provenance[field_name] = default_excerpt
                continue
            source_excerpt = cls._find_optional_string_source_excerpt(
                value,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            if source_excerpt is None:
                source_excerpt = default_excerpt
            if source_excerpt is not None:
                provenance[field_name] = source_excerpt
        return provenance

    @classmethod
    def _build_string_source_excerpts(
        cls,
        values: list[str],
        *,
        source_text: str,
        source_tokens: set[str],
        default_excerpt: str | None = None,
    ) -> dict[str, str]:
        provenance: dict[str, str] = {}
        for value in values:
            source_excerpt = cls._find_optional_string_source_excerpt(
                value,
                source_text=source_text,
                source_tokens=source_tokens,
            )
            if source_excerpt is None:
                source_excerpt = default_excerpt
            if source_excerpt is not None:
                provenance[value] = source_excerpt
        return provenance

    @classmethod
    def _find_source_line(
        cls,
        fragment: str | None,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> str | None:
        if fragment is None:
            return None
        if not cls._is_supported_fragment(
            fragment,
            source_text=source_text,
            source_tokens=source_tokens,
        ):
            return None

        lines = [line.strip() for line in re.split(r"\r?\n", source_text) if line.strip()]
        normalized_fragment = normalize_unicode_text(fragment)
        for line in lines:
            if normalized_fragment in normalize_unicode_text(line):
                return line
        fragment_tokens = extract_unicode_tokens(fragment)
        if not fragment_tokens:
            return None
        for line in lines:
            if fragment_tokens.issubset(extract_unicode_tokens(line)):
                return line
        return None

    @classmethod
    def _filter_supported_strings(
        cls,
        values: list[str],
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> list[str]:
        supported, _ = cls._filter_supported_strings_with_provenance(
            values,
            source_text=source_text,
            source_tokens=source_tokens,
        )
        return supported

    @classmethod
    def _filter_supported_strings_with_provenance(
        cls,
        values: list[str],
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> tuple[list[str], dict[str, str]]:
        supported: list[str] = []
        provenance: dict[str, str] = {}
        seen: set[str] = set()
        for value in values:
            normalized_value = normalize_unicode_text(value)
            if not normalized_value or normalized_value in seen:
                continue
            if cls._is_supported_fragment(
                value,
                source_text=source_text,
                source_tokens=source_tokens,
            ):
                supported.append(value)
                seen.add(normalized_value)
                source_excerpt = cls._find_supported_string_source_excerpt(
                    value,
                    source_text=source_text,
                    source_tokens=source_tokens,
                )
                if source_excerpt is not None:
                    provenance[value] = source_excerpt
        return supported, provenance

    @staticmethod
    def _is_supported_fragment(
        fragment: str | None,
        *,
        source_text: str,
        source_tokens: set[str],
    ) -> bool:
        if fragment is None:
            return False
        normalized_fragment = normalize_unicode_text(fragment)
        if not normalized_fragment:
            return False
        normalized_source = normalize_unicode_text(source_text)
        if normalized_fragment in normalized_source:
            return True
        fragment_tokens = extract_unicode_tokens(fragment)
        if not fragment_tokens:
            return normalized_fragment in normalized_source
        return fragment_tokens.issubset(source_tokens)

    def _validate_session_exists(self, session_id: str, *, run_id: str | None) -> None:
        try:
            self._session_store.get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionNotFoundError as exc:
            raise ProfileExtractionServiceError(
                f"Session '{session_id}' does not exist for profile extraction."
            ) from exc
        except SessionStoreError as exc:
            raise ProfileExtractionServiceError(
                f"Session state could not be read for profile extraction '{session_id}'."
            ) from exc

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial profile artifact: %s", path)


__all__ = ["ProfileExtractionService"]
