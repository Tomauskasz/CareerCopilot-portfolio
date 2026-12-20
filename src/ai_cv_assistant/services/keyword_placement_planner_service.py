"""Deterministic keyword placement guidance derived from review artifacts."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from ai_cv_assistant.schemas.ats import ATSAuditResult, RewriteTarget
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem, ProjectItem
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.keyword_planner import (
    KeywordCoverageStatus,
    KeywordImportance,
    KeywordPlacementItem,
    KeywordPlacementPlanResult,
    KeywordPlacementTarget,
)
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.services.errors import KeywordPlacementPlannerServiceError
from ai_cv_assistant.services.feature_seams import EvidenceResolver
from ai_cv_assistant.services.language_policy import extract_unicode_tokens, normalize_unicode_text

_MAX_EVIDENCE_ITEMS = 3
_IMPORTANCE_RANK = {"low": 0, "medium": 1, "high": 2}
_MATCH_IMPORTANCE_TO_PLANNER: dict[str, KeywordImportance] = {
    "optional": "low",
    "preferred": "medium",
    "required": "high",
}
_STATUS_ORDER = {
    "unsupported_to_add": 0,
    "missing_supportable": 1,
    "weak": 2,
    "covered": 3,
}
_SHORT_KEYWORD_MAX_WORDS = 4
_SHORT_KEYWORD_MAX_LENGTH = 48
_UNICODE_TOKEN_PATTERN = re.compile(r"[^\W\d_][\w+/#.-]*", flags=re.UNICODE)


@dataclass(slots=True)
class _KeywordCandidate:
    keyword: str
    normalized_keyword: str
    importance: KeywordImportance = "medium"
    sources: set[str] = field(default_factory=set)
    matched_requirements: list[RequirementMatch] = field(default_factory=list)
    partial_requirements: list[RequirementMatch] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class _EvidenceExcerpt:
    text: str
    section: str
    exact: bool
    source: str


class KeywordPlacementPlannerService:
    """Build section-aware keyword placement guidance from review outputs."""

    def __init__(self, evidence_resolver: EvidenceResolver | None = None) -> None:
        """Initialize the planner with an optional evidence resolver seam."""

        self._evidence_resolver = evidence_resolver

    def plan_keyword_placement(
        self,
        *,
        parsed_cv: ParsedDocument,
        candidate_profile: CandidateProfile,
        ats_audit: ATSAuditResult,
        match_analysis: MatchAnalysisResult,
        job_description: ParsedDocument | None = None,
        evidence_resolver: EvidenceResolver | None = None,
    ) -> KeywordPlacementPlanResult:
        """Return a deterministic keyword placement plan from existing review evidence."""

        del job_description

        candidates = self._collect_keyword_candidates(ats_audit, match_analysis)
        if not candidates:
            raise KeywordPlacementPlannerServiceError(
                "Keyword placement planning requires ATS or match-analysis keyword signals."
            )

        resolver = evidence_resolver or self._evidence_resolver
        items = [
            self._build_plan_item(
                candidate,
                parsed_cv=parsed_cv,
                candidate_profile=candidate_profile,
                ats_audit=ats_audit,
                resolver=resolver,
            )
            for candidate in candidates
        ]
        ordered_items = sorted(
            items,
            key=lambda item: (
                _STATUS_ORDER[item.coverage_status],
                -_IMPORTANCE_RANK[item.importance],
                item.keyword.casefold(),
            ),
        )
        return KeywordPlacementPlanResult(
            overview=self._build_overview(ordered_items),
            items=ordered_items,
        )

    def _collect_keyword_candidates(
        self,
        ats_audit: ATSAuditResult,
        match_analysis: MatchAnalysisResult,
    ) -> list[_KeywordCandidate]:
        candidates: dict[str, _KeywordCandidate] = {}

        for keyword in ats_audit.missing_keywords:
            self._upsert_candidate(
                candidates,
                keyword,
                source="ats_missing",
                importance="high",
            )

        for keyword in match_analysis.missing_skills:
            self._upsert_candidate(
                candidates,
                keyword,
                source="match_missing",
                importance="high",
            )

        for requirement_match in match_analysis.matched_requirements:
            keyword = self._keyword_from_requirement(requirement_match.requirement)
            if keyword is None:
                continue
            candidate = self._upsert_candidate(
                candidates,
                keyword,
                source="matched_requirement",
                importance=_MATCH_IMPORTANCE_TO_PLANNER[requirement_match.requirement.importance],
            )
            candidate.matched_requirements.append(requirement_match)

        for requirement_match in match_analysis.partial_matches:
            keyword = self._keyword_from_requirement(requirement_match.requirement)
            if keyword is None:
                continue
            candidate = self._upsert_candidate(
                candidates,
                keyword,
                source="partial_requirement",
                importance=_MATCH_IMPORTANCE_TO_PLANNER[requirement_match.requirement.importance],
            )
            candidate.partial_requirements.append(requirement_match)

        return list(candidates.values())

    def _upsert_candidate(
        self,
        candidates: dict[str, _KeywordCandidate],
        keyword: str,
        *,
        source: str,
        importance: KeywordImportance,
    ) -> _KeywordCandidate:
        cleaned_keyword = " ".join(keyword.split())
        normalized_keyword = normalize_unicode_text(cleaned_keyword)
        if not normalized_keyword:
            raise KeywordPlacementPlannerServiceError("Keyword planner received an empty keyword.")

        candidate = candidates.get(normalized_keyword)
        if candidate is None:
            candidate = _KeywordCandidate(
                keyword=cleaned_keyword,
                normalized_keyword=normalized_keyword,
            )
            candidates[normalized_keyword] = candidate
        candidate.sources.add(source)
        if _IMPORTANCE_RANK[importance] > _IMPORTANCE_RANK[candidate.importance]:
            candidate.importance = importance
        return candidate

    def _keyword_from_requirement(self, requirement: RequirementItem) -> str | None:
        cleaned_requirement = " ".join(requirement.requirement.split())
        if not cleaned_requirement:
            return None
        word_count = len(cleaned_requirement.split())
        if (
            word_count > _SHORT_KEYWORD_MAX_WORDS
            or len(cleaned_requirement) > _SHORT_KEYWORD_MAX_LENGTH
        ):
            return None
        if re.search(r"[.!?]", cleaned_requirement):
            return None
        return cleaned_requirement

    def _build_plan_item(
        self,
        candidate: _KeywordCandidate,
        *,
        parsed_cv: ParsedDocument,
        candidate_profile: CandidateProfile,
        ats_audit: ATSAuditResult,
        resolver: EvidenceResolver | None,
    ) -> KeywordPlacementItem:
        evidence = self._collect_evidence(
            candidate,
            parsed_cv=parsed_cv,
            candidate_profile=candidate_profile,
            resolver=resolver,
        )
        exact_evidence = [excerpt for excerpt in evidence if excerpt.exact]
        supportable_evidence = [excerpt for excerpt in evidence if not excerpt.exact]
        status = self._classify_keyword(candidate, exact_evidence, supportable_evidence)
        return KeywordPlacementItem(
            keyword=candidate.keyword,
            importance=candidate.importance,
            coverage_status=status,
            why_it_matters=self._build_why_it_matters(candidate, ats_audit),
            recommended_sections=self._recommend_sections(candidate, evidence, status, ats_audit),
            grounded_evidence=[excerpt.text for excerpt in evidence[:_MAX_EVIDENCE_ITEMS]],
            suggested_direction=self._build_suggested_direction(candidate.keyword, status),
            caution_note=self._build_caution_note(candidate.keyword, status),
        )

    def _collect_evidence(
        self,
        candidate: _KeywordCandidate,
        *,
        parsed_cv: ParsedDocument,
        candidate_profile: CandidateProfile,
        resolver: EvidenceResolver | None,
    ) -> list[_EvidenceExcerpt]:
        keyword_tokens = extract_unicode_tokens(candidate.keyword)
        evidence: list[_EvidenceExcerpt] = []
        seen: set[str] = set()

        def add_excerpt(text: str, section: str) -> None:
            self._add_evidence_excerpt(
                evidence=evidence,
                seen=seen,
                text=text,
                section=section,
                source="local",
                normalized_keyword=candidate.normalized_keyword,
                keyword_tokens=keyword_tokens,
            )

        def add_resolver_excerpt(text: str) -> None:
            self._add_evidence_excerpt(
                evidence=evidence,
                seen=seen,
                text=text,
                section="Experience",
                source="resolver",
                normalized_keyword=candidate.normalized_keyword,
                keyword_tokens=keyword_tokens,
            )

        if candidate_profile.summary:
            add_excerpt(candidate_profile.summary, "Summary")
        if candidate_profile.headline:
            add_excerpt(candidate_profile.headline, "Summary")

        for skill in candidate_profile.skills:
            add_excerpt(skill, "Skills")
            skill_excerpt = candidate_profile.skill_source_excerpts.get(skill)
            if skill_excerpt:
                add_excerpt(skill_excerpt, "Skills")

        for experience in candidate_profile.experience:
            self._collect_experience_evidence(add_excerpt, experience)

        for project in candidate_profile.projects:
            self._collect_project_evidence(add_excerpt, project)

        for certification in candidate_profile.certifications:
            add_excerpt(certification, "Certifications")
            cert_excerpt = candidate_profile.certification_source_excerpts.get(certification)
            if cert_excerpt:
                add_excerpt(cert_excerpt, "Certifications")

        for requirement_match in [*candidate.matched_requirements, *candidate.partial_requirements]:
            for excerpt in requirement_match.evidence:
                add_excerpt(excerpt, "Experience")

        for line in parsed_cv.raw_text.splitlines():
            add_excerpt(line, "Source")

        if resolver is not None and len(evidence) < _MAX_EVIDENCE_ITEMS:
            for excerpt in resolver.resolve(candidate.keyword, limit=_MAX_EVIDENCE_ITEMS):
                add_resolver_excerpt(excerpt)

        return evidence[:_MAX_EVIDENCE_ITEMS]

    def _add_evidence_excerpt(
        self,
        *,
        evidence: list[_EvidenceExcerpt],
        seen: set[str],
        text: str,
        section: str,
        source: str,
        normalized_keyword: str,
        keyword_tokens: set[str],
    ) -> None:
        cleaned_text = " ".join(text.split())
        if not cleaned_text:
            return
        normalized_text = normalize_unicode_text(cleaned_text)
        if normalized_text in seen:
            return
        exact = self._contains_exact_keyword(normalized_keyword, normalized_text)
        overlap = keyword_tokens & extract_unicode_tokens(cleaned_text)
        if not exact and not overlap:
            return
        seen.add(normalized_text)
        evidence.append(
            _EvidenceExcerpt(
                text=cleaned_text,
                section=section,
                exact=exact,
                source=source,
            )
        )

    @staticmethod
    def _contains_exact_keyword(normalized_keyword: str, normalized_text: str) -> bool:
        keyword_tokens = _UNICODE_TOKEN_PATTERN.findall(normalized_keyword)
        text_tokens = _UNICODE_TOKEN_PATTERN.findall(normalized_text)
        if not keyword_tokens or len(keyword_tokens) > len(text_tokens):
            return False
        token_window = len(keyword_tokens)
        return any(
            text_tokens[index : index + token_window] == keyword_tokens
            for index in range(len(text_tokens) - token_window + 1)
        )

    def _collect_experience_evidence(
        self,
        add_excerpt: Callable[[str, str], None],
        experience: ExperienceItem,
    ) -> None:
        add_excerpt(f"{experience.role} at {experience.company}", "Experience")
        if experience.source_excerpt:
            add_excerpt(experience.source_excerpt, "Experience")
        for excerpt in experience.field_source_excerpts.values():
            add_excerpt(excerpt, "Experience")
        for achievement in experience.achievements:
            add_excerpt(achievement, "Experience")
        for skill in experience.skills:
            add_excerpt(skill, "Experience")

    def _collect_project_evidence(
        self, add_excerpt: Callable[[str, str], None], project: ProjectItem
    ) -> None:
        add_excerpt(project.name, "Projects")
        if project.role:
            add_excerpt(project.role, "Projects")
        if project.description:
            add_excerpt(project.description, "Projects")
        if project.source_excerpt:
            add_excerpt(project.source_excerpt, "Projects")
        for excerpt in project.field_source_excerpts.values():
            add_excerpt(excerpt, "Projects")
        for technology in project.technologies:
            add_excerpt(technology, "Projects")
            tech_excerpt = project.technology_source_excerpts.get(technology)
            if tech_excerpt:
                add_excerpt(tech_excerpt, "Projects")

    def _classify_keyword(
        self,
        candidate: _KeywordCandidate,
        exact_evidence: list[_EvidenceExcerpt],
        supportable_evidence: list[_EvidenceExcerpt],
    ) -> KeywordCoverageStatus:
        has_matched_requirement = bool(candidate.matched_requirements)
        has_partial_requirement = bool(candidate.partial_requirements)
        exact_in_work_history = any(
            excerpt.section in {"Experience", "Projects", "Certifications"}
            and excerpt.source == "local"
            for excerpt in exact_evidence
        )
        local_exact_evidence = [excerpt for excerpt in exact_evidence if excerpt.source == "local"]

        if local_exact_evidence and (has_matched_requirement or exact_in_work_history):
            return "covered"
        if local_exact_evidence:
            return "weak"
        if supportable_evidence or has_partial_requirement:
            return "missing_supportable"
        return "unsupported_to_add"

    def _build_why_it_matters(
        self,
        candidate: _KeywordCandidate,
        ats_audit: ATSAuditResult,
    ) -> str:
        if candidate.matched_requirements or candidate.partial_requirements:
            requirement = (
                candidate.matched_requirements[0].requirement.requirement
                if candidate.matched_requirements
                else candidate.partial_requirements[0].requirement.requirement
            )
            return f"The target role explicitly asks for {requirement}."

        for rewrite_target in ats_audit.rewrite_targets:
            if self._rewrite_target_mentions_keyword(rewrite_target, candidate.normalized_keyword):
                return (
                    f"ATS feedback points to the {rewrite_target.section} section as a place to tighten "
                    "role language."
                )

        if "match_missing" in candidate.sources and "ats_missing" in candidate.sources:
            return "Both the ATS audit and match analysis flagged this as a current gap."
        if "match_missing" in candidate.sources:
            return "Match analysis treated this as a role-relevant gap in the current CV wording."
        return "ATS audit flagged this as missing role language for the target job."

    def _recommend_sections(
        self,
        candidate: _KeywordCandidate,
        evidence: list[_EvidenceExcerpt],
        status: KeywordCoverageStatus,
        ats_audit: ATSAuditResult,
    ) -> list[KeywordPlacementTarget]:
        sections: list[str] = []

        for rewrite_target in ats_audit.rewrite_targets:
            if self._rewrite_target_mentions_keyword(rewrite_target, candidate.normalized_keyword):
                sections.append(rewrite_target.section)

        sections.extend(excerpt.section for excerpt in evidence)

        if candidate.importance == "high" and status != "unsupported_to_add":
            sections.append("Summary")

        if any(excerpt.section == "Skills" for excerpt in evidence) or self._looks_like_short_skill(
            candidate.keyword
        ):
            sections.append("Skills")

        if status == "unsupported_to_add" and not sections:
            sections.extend(["Experience", "Projects"])

        ordered_unique_sections: list[str] = []
        for section in sections:
            cleaned_section = " ".join(section.split())
            if not cleaned_section:
                continue
            if cleaned_section.casefold() in {item.casefold() for item in ordered_unique_sections}:
                continue
            if status == "unsupported_to_add" and cleaned_section.casefold() == "summary":
                continue
            ordered_unique_sections.append(cleaned_section)

        if not ordered_unique_sections:
            ordered_unique_sections.append("Experience")

        return [
            KeywordPlacementTarget(section=section, reason=self._section_reason(section, status))
            for section in ordered_unique_sections[:3]
        ]

    def _rewrite_target_mentions_keyword(
        self, rewrite_target: RewriteTarget, normalized_keyword: str
    ) -> bool:
        combined_text = normalize_unicode_text(
            f"{rewrite_target.current_problem} {rewrite_target.suggested_fix}"
        )
        return normalized_keyword in combined_text

    def _looks_like_short_skill(self, keyword: str) -> bool:
        return len(keyword.split()) <= 3 and len(keyword) <= 24

    def _section_reason(self, section: str, status: KeywordCoverageStatus) -> str:
        lowered_section = section.casefold()
        if lowered_section == "summary":
            return "Reuse the keyword here only after it is already supported elsewhere in the CV."
        if lowered_section == "skills":
            return (
                "Useful for short tool or platform terms, but only when real evidence exists below."
            )
        if lowered_section == "projects":
            return "A good fit when the clearest proof comes from project work or shipped examples."
        if lowered_section == "certifications":
            return "Best for credentials or platform terms backed by a real certificate."
        if status == "unsupported_to_add":
            return "Only add it beside concrete evidence if the CV can already support the claim."
        return "Best place to connect the keyword to real work, scope, and outcomes."

    def _build_suggested_direction(self, keyword: str, status: KeywordCoverageStatus) -> str:
        if status == "covered":
            return (
                f"Keep {keyword} visible where it is already proven and reuse the same wording in the "
                "strongest matching bullet or summary line."
            )
        if status == "weak":
            return (
                f"Keep {keyword}, but tie it to a clearer example, tool, scope, or outcome so the term "
                "does not read as a thin label."
            )
        if status == "missing_supportable":
            return (
                f"Only add {keyword} if you anchor it to the existing evidence below rather than "
                "presenting it as a new unsupported capability."
            )
        return (
            f"Leave {keyword} out for now unless you can point to real experience, project work, or "
            "certification evidence that proves it."
        )

    def _build_caution_note(self, keyword: str, status: KeywordCoverageStatus) -> str | None:
        if status != "unsupported_to_add":
            return None
        return (
            f"Do not add {keyword} as a candidate-facing claim unless the CV can support it with "
            "verifiable source evidence."
        )

    def _build_overview(self, items: list[KeywordPlacementItem]) -> str:
        covered = sum(1 for item in items if item.coverage_status == "covered")
        weak = sum(1 for item in items if item.coverage_status == "weak")
        supportable = sum(1 for item in items if item.coverage_status == "missing_supportable")
        unsupported = sum(1 for item in items if item.coverage_status == "unsupported_to_add")
        return (
            "Use this plan to tighten keyword placement without inventing evidence: "
            f"{covered} covered, {weak} weak, {supportable} supportable gaps, and {unsupported} "
            "keywords that should stay out unless the CV can prove them."
        )


__all__ = ["KeywordPlacementPlannerService"]
