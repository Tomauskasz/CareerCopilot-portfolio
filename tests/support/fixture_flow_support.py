from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import cast

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators import CVAssistantOrchestrator
from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterTone,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.services.errors import ClaimValidationServiceError
from ai_cv_assistant.storage.session_store import SessionStore

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


@dataclass(frozen=True, slots=True)
class FixtureFlowScenario:
    unsupported_cover_letter_claim: bool = False
    unsupported_interview_prep_claim: bool = False
    omit_cover_letter_review: bool = False
    omit_cv_rewrite_review: bool = False
    block_cv_rewrite: bool = False
    block_cover_letter: bool = False


class FixtureIngestionService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def ingest_cv(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        path = Path(file_path)
        text = path.read_text(encoding="utf-8")
        self._session_store.update_session(
            session_id,
            {
                "uploaded_cv_path": str(path),
                "parsed_document_path": "parsed_document.json",
            },
            expected_active_run_id=run_id,
        )
        return ParsedDocument(
            raw_text=text,
            markdown_text=text,
            document_metadata=DocumentMetadata(source_name=path.name, file_extension=path.suffix),
            parsing_notes=[],
        )

    def ingest_job_description(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        path = Path(file_path)
        text = path.read_text(encoding="utf-8")
        self._session_store.update_session(
            session_id,
            {
                "job_description_path": str(path),
                "parsed_job_description_path": "parsed_job_description.json",
            },
            expected_active_run_id=run_id,
        )
        return ParsedDocument(
            raw_text=text,
            markdown_text=text,
            document_metadata=DocumentMetadata(source_name=path.name, file_extension=path.suffix),
            parsing_notes=[],
        )

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self._session_store.update_session(
            session_id,
            {
                "job_description_text": job_description_text,
                "parsed_job_description_path": "parsed_job_description.json",
            },
            expected_active_run_id=run_id,
        )
        return ParsedDocument(
            raw_text=job_description_text,
            markdown_text=job_description_text,
            document_metadata=DocumentMetadata(
                source_name="pasted-job-description", file_extension=".txt"
            ),
            parsing_notes=[],
        )


class FixtureProfileExtractionService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def extract_profile(
        self,
        parsed_document: ParsedDocument,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> CandidateProfile:
        lines = [line.strip() for line in parsed_document.raw_text.splitlines() if line.strip()]
        name = lines[0] if lines else None
        headline = lines[1] if len(lines) > 1 else None
        skills_line = self._extract_section_line(lines, "Skills")
        skills = (
            [item.strip() for item in skills_line.split(",") if item.strip()] if skills_line else []
        )
        achievements = [line[2:] for line in lines if line.startswith("-")]
        profile = CandidateProfile(
            full_name=name,
            headline=headline,
            summary=lines[3] if len(lines) > 3 else headline,
            skills=skills,
            experience=[
                ExperienceItem(
                    role=headline or "Candidate",
                    company="Fixture Company",
                    achievements=achievements,
                )
            ],
        )
        self._session_store.update_session(
            session_id,
            {"candidate_profile_path": "candidate_profile.json"},
            expected_active_run_id=run_id,
        )
        return profile

    @staticmethod
    def _extract_section_line(lines: list[str], section_name: str) -> str:
        for index, line in enumerate(lines):
            if line == section_name and index + 1 < len(lines):
                return lines[index + 1]
        return ""


class FixtureATSAuditService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def run_ats_audit(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        run_id: str | None = None,
    ) -> ATSAuditResult:
        cv_text = parsed_document.raw_text
        cv_text_lower = cv_text.lower()
        strengths: list[str] = []
        if "sql" in cv_text_lower:
            strengths.append("Direct SQL reporting evidence appears in the CV.")
        if "dashboard" in cv_text_lower:
            strengths.append("Dashboard experience is explicitly described.")
        if "excel" in cv_text_lower:
            strengths.append("Spreadsheet experience is clearly surfaced.")

        missing_keywords: list[str] = []
        if (
            job_description is not None
            and "Power BI" in job_description.raw_text
            and "Power BI" not in parsed_document.raw_text
        ):
            missing_keywords.append("Power BI")

        issues: list[ATSIssue] = []
        rewrite_targets: list[RewriteTarget] = []
        if missing_keywords:
            issues.append(
                ATSIssue(
                    title="Missing role keywords",
                    severity="medium",
                    explanation=(
                        "The CV does not mention one or more role keywords from the job "
                        "description."
                    ),
                )
            )
            rewrite_targets.append(
                RewriteTarget(
                    section="Summary",
                    current_problem="The summary does not reflect all of the role keywords.",
                    suggested_fix=(
                        "Reference missing job-description terminology only when it is "
                        "supported by the CV."
                    ),
                )
            )
        else:
            issues.append(
                ATSIssue(
                    title="Impact language can be sharper",
                    severity="low",
                    explanation=(
                        "The experience bullets are readable, but some lines still describe tasks "
                        "more than outcomes."
                    ),
                )
            )
            rewrite_targets.append(
                RewriteTarget(
                    section="Experience",
                    current_problem="Some bullets emphasize duties more than business impact.",
                    suggested_fix=(
                        "Tighten the strongest bullets around reporting outcomes and recurring "
                        "analysis support."
                    ),
                )
            )

        summary = (
            (
                "Role-aligned ATS baseline with explicit reporting evidence and only minor "
                "rewrite needs."
            )
            if not missing_keywords
            else (
                "Useful ATS baseline with clear evidence but some missing role keywords to address."
            )
        )
        result = ATSAuditResult(
            section_clarity_score=78,
            keyword_coverage_score=68,
            parseability_score=87,
            experience_specificity_score=74,
            format_risk_score=18,
            overall_ats_score=76,
            strengths=strengths or ["Readable structure with clear section headings."],
            issues=issues,
            missing_keywords=missing_keywords,
            rewrite_targets=rewrite_targets,
            summary=summary,
        )
        self._session_store.update_session(
            session_id,
            {"ats_audit_path": "ats_audit.json"},
            expected_active_run_id=run_id,
        )
        return result


class FixtureMatchAnalysisService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def run_match_analysis(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        session_id: str,
        run_id: str | None = None,
    ) -> MatchAnalysisResult:
        cv_text = parsed_document.raw_text.lower()
        jd_text = job_description.raw_text.lower()
        requirements: list[RequirementMatch] = []
        partials: list[RequirementMatch] = []
        missing: list[str] = []
        for term, category in [
            ("excel", "spreadsheets"),
            ("sql", "analytics"),
            ("dashboard", "reporting"),
            ("cleaning", "data_quality"),
            ("experiment", "experimentation"),
            ("dbt", "transformation"),
            ("airflow", "pipelines"),
            ("tableau", "bi"),
            ("python", "programming"),
            ("semantic modeling", "data_architecture"),
        ]:
            if term in jd_text:
                item = RequirementItem(
                    requirement=term.upper(), category=category, importance="required"
                )
                if term in cv_text:
                    requirements.append(
                        RequirementMatch(
                            requirement=item,
                            match_score=84,
                            matched=True,
                            evidence=[term.upper()],
                            explanation=f"The CV mentions {term}.",
                        )
                    )
                elif term in {"dashboard", "tableau"}:
                    adjacent_evidence = [
                        skill
                        for skill in candidate_profile.skills
                        if skill.lower() in {"excel", "communication", "scheduling"}
                    ]
                    if not adjacent_evidence:
                        missing.append(term.upper())
                        continue
                    partials.append(
                        RequirementMatch(
                            requirement=item,
                            match_score=56,
                            matched=False,
                            evidence=adjacent_evidence,
                            explanation=(
                                "The CV shows adjacent general skills in "
                                + ", ".join(adjacent_evidence)
                                + f", but not direct {term} evidence."
                            ),
                        )
                    )
                else:
                    missing.append(term.upper())

        result = MatchAnalysisResult(
            overall_match_score=max(35, 55 + len(requirements) * 8 - len(missing) * 3),
            matched_requirements=requirements,
            partial_matches=partials,
            missing_skills=missing,
            strongest_cv_evidence=self._strongest_evidence(candidate_profile, requirements),
            fit_summary=self._fit_summary(candidate_profile, requirements, missing),
            key_fit_points=[
                f"Candidate demonstrates {match.requirement.requirement}."
                for match in requirements[:3]
            ]
            or ["Candidate meets baseline expectations."],
        )
        self._session_store.update_session(
            session_id,
            {"match_analysis_path": "match_analysis.json"},
            expected_active_run_id=run_id,
        )
        return result

    @staticmethod
    def _strongest_evidence(
        candidate_profile: CandidateProfile,
        requirements: list[RequirementMatch],
    ) -> list[str]:
        evidence = [match.evidence[0] for match in requirements if match.evidence]
        if evidence:
            return evidence
        if candidate_profile.skills:
            return candidate_profile.skills[:3]
        if candidate_profile.experience:
            return candidate_profile.experience[0].achievements[:2]
        return [candidate_profile.headline or "candidate evidence"]

    @staticmethod
    def _fit_summary(
        candidate_profile: CandidateProfile,
        requirements: list[RequirementMatch],
        missing: list[str],
    ) -> str:
        if requirements and not missing:
            return (
                "Strong fit grounded in "
                + ", ".join(match.evidence[0] for match in requirements[:4])
                + "."
            )
        if requirements:
            return (
                "Relevant overlap is present through "
                + ", ".join(match.evidence[0] for match in requirements[:3])
                + ", demonstrating alignment with core responsibilities. "
                + "However, the candidate should address missing areas such as "
                + ", ".join(missing)
                + " openly to build a stronger case."
            )
        evidence = ", ".join(candidate_profile.skills[:3]) or (
            candidate_profile.headline or "candidate evidence"
        )
        if missing:
            return (
                "The CV shows useful general evidence in "
                + evidence
                + ", but the role still needs "
                + ", ".join(missing)
                + " openly."
            )
        return f"The CV shows useful general evidence in {evidence}."


class FixtureCVRewriteService:
    def __init__(self, session_store: SessionStore, *, scenario: FixtureFlowScenario) -> None:
        self._session_store = session_store
        self._scenario = scenario

    def rewrite_cv(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CVRewriteResult, GroundingReviewResult]:
        if self._scenario.block_cv_rewrite:
            review = GroundingReviewResult(
                verdict="warn",
                summary="Fixture CV rewrite was blocked by grounding policy.",
                issues=[
                    GroundingIssue(
                        field="sections[0].items[0].rewrite.rewritten_text",
                        category="unsupported_claim",
                        severity="medium",
                        offending_text="clearer alignment to the target role",
                        reason="Fixture scenario intentionally blocks the optional rewrite artifact.",
                    )
                ],
            )
            self._session_store.update_session(
                session_id,
                {
                    "cv_rewrite_path": "cv_rewrite.json",
                    "cv_rewrite_grounding_review_path": "cv_rewrite_grounding_review.json",
                },
                expected_active_run_id=run_id,
            )
            result = CVRewriteResult(
                overview="Focus first on the top rewrite, then apply supporting guidance.",
                sections=[
                    RewritePlanSection(
                        title="Summary Plan",
                        items=[
                            RewritePlanItem(
                                kind="rewrite",
                                title="Clarify the professional summary.",
                                rewrite=RewriteExample(
                                    section="Summary",
                                    current_text=candidate_profile.summary or "Candidate summary",
                                    rewritten_text=(
                                        f"{candidate_profile.headline or 'Candidate'} with clearer alignment to the target role."
                                    ),
                                ),
                            )
                        ],
                    )
                ],
            )
            return result, review
        headline = candidate_profile.headline or "Candidate"
        result = CVRewriteResult(
            overview="Focus first on the top rewrite, then apply supporting guidance.",
            sections=[
                RewritePlanSection(
                    title="Summary Plan",
                    items=[
                        RewritePlanItem(
                            kind="rewrite",
                            title="Clarify the professional summary.",
                            rewrite=RewriteExample(
                                section="Summary",
                                current_text=candidate_profile.summary or headline,
                                rewritten_text=(
                                    f"{headline} with clearer alignment to the target role."
                                ),
                            ),
                        ),
                        RewritePlanItem(
                            kind="advisory",
                            guidance="Strengthen evidence around reporting impact.",
                        ),
                        RewritePlanItem(
                            kind="advisory",
                            guidance="Address the most important missing skill honestly.",
                        ),
                    ],
                )
            ],
        )
        self._session_store.update_session(
            session_id,
            {"cv_rewrite_path": "cv_rewrite.json"},
            expected_active_run_id=run_id,
        )
        return result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])


class FixtureCoverLetterService:
    def __init__(self, session_store: SessionStore, *, scenario: FixtureFlowScenario) -> None:
        self._session_store = session_store
        self._scenario = scenario

    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        if self._scenario.block_cover_letter:
            review = GroundingReviewResult(
                verdict="warn",
                summary="Fixture cover letter was blocked by grounding policy.",
                issues=[
                    GroundingIssue(
                        field="letters[0].content",
                        category="unsupported_claim",
                        severity="medium",
                        offending_text="stays grounded in that experience",
                        reason="Fixture scenario intentionally blocks the optional cover-letter artifact.",
                    )
                ],
            )
            self._session_store.update_session(
                session_id,
                {
                    "cover_letter_path": "cover_letter.json",
                    "cover_letter_grounding_review_path": "cover_letter_grounding_review.json",
                },
                expected_active_run_id=run_id,
            )
            tones = tuple(requested_tones or ("formal", "concise"))
            return (
                CoverLetterResult(
                    letters=[
                        CoverLetterVariant(
                            tone=cast(CoverLetterTone, tone),
                            content="This cover letter stays grounded in that experience.",
                        )
                        for tone in tones
                    ]
                ),
                review,
            )
        tones = tuple(requested_tones or ("formal", "concise"))
        skills = ", ".join(candidate_profile.skills[:5])
        achievements = [
            achievement
            for experience in candidate_profile.experience[:2]
            for achievement in experience.achievements[:3]
        ]
        evidence_snippet = "; ".join(achievements[:3]) or (candidate_profile.summary or skills)
        extra_evidence = achievements[3] if len(achievements) > 3 else None
        role_sentence = self._role_alignment_sentence(candidate_profile, match_result)
        result = CoverLetterResult(
            letters=[
                CoverLetterVariant(
                    tone=cast(CoverLetterTone, tone),
                    content=(
                        f"{role_sentence} "
                        f"{candidate_profile.full_name or 'The candidate'} is applying as a "
                        f"{candidate_profile.headline or 'candidate'} with {skills}. "
                        f"The CV shows {evidence_snippet}. "
                        f"{extra_evidence + '. ' if extra_evidence else ''}"
                        f"This {tone.replace('_', ' ')} version stays grounded in that experience."
                    ),
                )
                for tone in tones
            ],
        )
        self._session_store.update_session(
            session_id,
            {"cover_letter_path": "cover_letter.json"},
            expected_active_run_id=run_id,
        )
        return result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])

    @staticmethod
    def _role_alignment_sentence(
        candidate_profile: CandidateProfile,
        match_result: MatchAnalysisResult,
    ) -> str:
        matched_labels = {
            match.requirement.requirement.upper() for match in match_result.matched_requirements
        }
        has_experiment_evidence = any(
            "experiment" in achievement.lower()
            for experience in candidate_profile.experience
            for achievement in experience.achievements
        )
        if "EXPERIMENT" in matched_labels and has_experiment_evidence:
            return (
                "Your experiment-readout work and product-manager collaboration line up with the "
                "role's experimentation focus."
            )
        if {"DASHBOARD", "SQL"}.issubset(matched_labels):
            return (
                "Your KPI dashboards and SQL reporting line up with the role's dashboarding and "
                "reporting focus."
            )
        if "DASHBOARD" in matched_labels:
            return "Your dashboard work gives a grounded base for the role's reporting focus."
        return "Your reporting background gives a grounded base for this role."


class FixtureClaimValidationService:
    def __init__(self, session_store: SessionStore, *, scenario: FixtureFlowScenario) -> None:
        self._session_store = session_store
        self._scenario = scenario

    def validate_claims(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        ats_audit_result: ATSAuditResult | None = None,
        match_analysis_result: MatchAnalysisResult | None = None,
        cover_letter_result: CoverLetterResult | None = None,
        cv_rewrite_result: CVRewriteResult | None = None,
        interview_prep_result: InterviewPrepResult | None = None,
        run_id: str | None = None,
    ) -> ClaimValidationResult:
        if self._scenario.omit_cover_letter_review and cover_letter_result is not None:
            raise ClaimValidationServiceError(
                "Claim validation omitted review sections for generated artifacts."
            )
        if self._scenario.omit_cv_rewrite_review and cv_rewrite_result is not None:
            raise ClaimValidationServiceError(
                "Claim validation omitted review sections for generated artifacts."
            )
        result = ClaimValidationResult(
            validation_summary="Fixture claim validation completed.",
            cover_letter_review=(
                ClaimValidationArtifactReview(
                    summary="Fixture cover letter review completed.",
                    supported_findings=(
                        []
                        if self._scenario.unsupported_cover_letter_claim
                        else [
                            ClaimValidationFinding(
                                location="letters[0].content",
                                observed_text="version stays grounded in that experience.",
                                reason="Fixture-supported generated text.",
                            )
                        ]
                    ),
                    unsupported_findings=(
                        [
                            ClaimValidationFinding(
                                location="letters[0].content",
                                observed_text=cover_letter_result.letters[0].content,
                                reason="Fixture scenario marks this cover-letter claim as unsupported.",
                                safer_rewrite="Keep the sentence closer to the explicit CV evidence.",
                            )
                        ]
                        if self._scenario.unsupported_cover_letter_claim
                        and cover_letter_result is not None
                        else []
                    ),
                )
                if cover_letter_result is not None
                else None
            ),
            cv_rewrite_review=(
                ClaimValidationArtifactReview(
                    summary="Fixture CV rewrite review completed.",
                    supported_findings=[
                        ClaimValidationFinding(
                            location="sections[0].items[0].rewrite",
                            observed_text=(
                                cv_rewrite_result.sections[0].items[0].rewrite.rewritten_text
                                if cv_rewrite_result is not None
                                and cv_rewrite_result.sections
                                and cv_rewrite_result.sections[0].items
                                and cv_rewrite_result.sections[0].items[0].rewrite is not None
                                else candidate_profile.headline or "Candidate summary"
                            ),
                            reason="Fixture-supported generated text.",
                        )
                    ],
                )
                if cv_rewrite_result is not None
                else None
            ),
            interview_prep_review=(
                ClaimValidationArtifactReview(
                    summary="Fixture interview prep review completed.",
                    supported_findings=(
                        []
                        if self._scenario.unsupported_interview_prep_claim
                        else [
                            ClaimValidationFinding(
                                location="prep_summary",
                                observed_text="Prepared for interview",
                                reason="Fixture-supported generated text.",
                            )
                        ]
                    ),
                    unsupported_findings=(
                        [
                            ClaimValidationFinding(
                                location="prep_summary",
                                observed_text=interview_prep_result.prep_summary,
                                reason="Fixture scenario marks this interview-prep claim as unsupported.",
                                safer_rewrite="Keep the prep summary closer to explicit CV evidence.",
                            )
                        ]
                        if self._scenario.unsupported_interview_prep_claim
                        and interview_prep_result is not None
                        else []
                    ),
                )
                if interview_prep_result is not None
                else None
            ),
        )
        self._session_store.update_session(
            session_id,
            {"claim_validation_path": "claim_validation.json"},
            expected_active_run_id=run_id,
        )
        return result


class FixtureInterviewPrepService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def generate_interview_prep(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> InterviewPrepResult:
        achievement_topics = self._achievement_topics(candidate_profile)
        growth_focus = self._growth_focus(match_result, job_description)
        star_topics = self._supporting_topics(candidate_profile, achievement_topics, growth_focus)
        first_topic = self._topic_fragment(star_topics[0])
        second_topic = self._topic_fragment(
            star_topics[1] if len(star_topics) > 1 else star_topics[0]
        )
        third_topic = self._topic_fragment(
            star_topics[2] if len(star_topics) > 2 else star_topics[0]
        )
        result = InterviewPrepResult(
            questions=[
                InterviewQuestion(
                    question=f"Tell me about the time you {first_topic}.",
                    category="experience",
                ),
                InterviewQuestion(
                    question=f"How did you {second_topic}?",
                    category="technical",
                ),
                InterviewQuestion(
                    question=f"Describe a time you {third_topic}.",
                    category="behavioral",
                ),
                InterviewQuestion(
                    question=(
                        f"How would you close your {growth_focus.lower()} gap?"
                        if match_result.missing_skills
                        else f"How would you deepen your {growth_focus.lower()} impact?"
                    ),
                    category="skill_gap" if match_result.missing_skills else "general",
                ),
                InterviewQuestion(
                    question="How do you prioritize competing requests without losing analytical quality?",
                    category="general",
                ),
            ],
            weak_areas=[growth_focus],
            star_hints=[StarHint(topic=topic) for topic in star_topics],
            prep_summary=(
                f"Use {first_topic}, {second_topic}, and {third_topic} as STAR anchors, then "
                f"address {growth_focus.lower()} directly."
            ),
        )
        self._session_store.update_session(
            session_id,
            {"interview_prep_path": "interview_prep.json"},
            expected_active_run_id=run_id,
        )
        return result

    @staticmethod
    def _achievement_topics(candidate_profile: CandidateProfile) -> list[str]:
        topics: list[str] = []
        for experience in candidate_profile.experience:
            topics.extend(
                achievement for achievement in experience.achievements if achievement.strip()
            )
        if topics:
            return topics
        if candidate_profile.summary:
            return [candidate_profile.summary]
        if candidate_profile.skills:
            return candidate_profile.skills[:3]
        return [candidate_profile.headline or "role fit"]

    @staticmethod
    def _topic_fragment(topic: str) -> str:
        stripped = topic.strip().rstrip(".")
        if not stripped:
            return "your strongest relevant work"
        return stripped[0].lower() + stripped[1:]

    @staticmethod
    def _supporting_topics(
        candidate_profile: CandidateProfile,
        achievement_topics: list[str],
        growth_focus: str,
    ) -> list[str]:
        topics = [topic for topic in achievement_topics[:3] if topic.strip()]
        fallback_topics = [
            growth_focus,
            candidate_profile.headline or "role fit",
            candidate_profile.summary or growth_focus,
        ]
        for topic in fallback_topics:
            if len(topics) >= 3:
                break
            cleaned = topic.strip()
            if cleaned and cleaned not in topics:
                topics.append(cleaned)
        while len(topics) < 3:
            topics.append(growth_focus)
        return topics[:3]

    @staticmethod
    def _growth_focus(
        match_result: MatchAnalysisResult,
        job_description: ParsedDocument | None,
    ) -> str:
        if match_result.missing_skills:
            return match_result.missing_skills[0]
        if job_description is not None:
            lowered = job_description.raw_text.lower()
            for keywords, focus in [
                (("experiment", "stakeholder"), "experiment storytelling for product stakeholders"),
                (("experiment",), "experiment storytelling"),
                (("dashboard", "stakeholder"), "dashboard storytelling for stakeholders"),
                (("dashboard",), "dashboard delivery"),
                (("report", "stakeholder"), "reporting impact for stakeholders"),
                (("report",), "reporting impact"),
                (("kpi",), "kpi framing"),
                (("pipeline",), "pipeline ownership"),
            ]:
                if all(keyword in lowered for keyword in keywords):
                    return focus
        if match_result.strongest_cv_evidence:
            return match_result.strongest_cv_evidence[0].lower()
        return "role fit"


def build_fixture_orchestrator(
    tmp_path: Path,
    *,
    session_store: SessionStore | None = None,
    scenario: FixtureFlowScenario | None = None,
) -> CVAssistantOrchestrator:
    settings = build_settings(tmp_path)
    active_session_store = session_store or SessionStore(settings=settings)
    active_scenario = scenario or FixtureFlowScenario()
    return CVAssistantOrchestrator(
        ingestion_service=FixtureIngestionService(active_session_store),
        profile_extraction_service=FixtureProfileExtractionService(active_session_store),
        ats_audit_service=FixtureATSAuditService(active_session_store),
        match_analysis_service=FixtureMatchAnalysisService(active_session_store),
        cv_rewrite_service=FixtureCVRewriteService(active_session_store, scenario=active_scenario),
        cover_letter_service=FixtureCoverLetterService(
            active_session_store,
            scenario=active_scenario,
        ),
        claim_validation_service=FixtureClaimValidationService(
            active_session_store,
            scenario=active_scenario,
        ),
        interview_prep_service=FixtureInterviewPrepService(active_session_store),
        session_store=active_session_store,
    )
