"""Serializer registry inputs for human-facing exports."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
)
from ai_cv_assistant.schemas.grounding import GroundingIssue
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.keyword_planner import KeywordPlacementItem, KeywordPlacementPlanResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementMatch
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewritePlanItem
from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult
from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftPackage
from ai_cv_assistant.ui.export.models import (
    ExportBlock,
    ExportDocument,
    ExportFormat,
    ExportSection,
)
from ai_cv_assistant.ui.render.run_diff_section import (
    artifact_change_badge,
    format_finding_delta,
    format_list_delta,
    format_metric_delta,
)
from ai_cv_assistant.ui.scoring import tone_label

ArtifactSerializer = Callable[[object], ExportDocument]


@dataclass(frozen=True, slots=True)
class ReviewBriefExportPayload:
    """Context required to export the stacked review brief."""

    result: AnalysisRunResult
    flow_label: str
    display_claim_validation: ClaimValidationResult | None = None


@dataclass(frozen=True, slots=True)
class CVRewriteExportPayload:
    """Context required to export the rewrite plan."""

    rewrite: CVRewriteResult
    review: ClaimValidationArtifactReview | None = None


@dataclass(frozen=True, slots=True)
class CoverLetterExportPayload:
    """Context required to export cover letters."""

    cover_letters: CoverLetterResult
    review: ClaimValidationArtifactReview | None = None


@dataclass(frozen=True, slots=True)
class InterviewPrepExportPayload:
    """Context required to export interview prep."""

    interview_prep: InterviewPrepResult
    review: ClaimValidationArtifactReview | None = None


@dataclass(frozen=True, slots=True)
class ArtifactExportDefinition:
    """Serializer definition for one exportable artifact."""

    serializer: ArtifactSerializer
    default_formats: tuple[ExportFormat, ...]
    default_file_stem: str


def _paragraph(text: str, *, heading: str | None = None) -> ExportBlock:
    return ExportBlock(heading=heading, body=text)


def _bullets(items: Sequence[str], *, heading: str | None = None) -> ExportBlock:
    return ExportBlock(heading=heading, bullets=list(items))


def _warning_lines_from_review(review: ClaimValidationArtifactReview | None) -> list[str]:
    if review is None:
        return []
    warnings = [review.summary]
    if review.unsupported_findings:
        warnings.append(f"Unsupported findings: {len(review.unsupported_findings)}")
    return warnings


def _finding_lines(findings: Sequence[ClaimValidationFinding]) -> list[str]:
    lines: list[str] = []
    for finding in findings:
        line = f"{finding.location}: {finding.observed_text}"
        if finding.reason:
            line = f"{line} ({finding.reason})"
        if finding.safer_rewrite:
            line = f"{line} | Safer rewrite: {finding.safer_rewrite}"
        lines.append(line)
    return lines


def _claim_review_sections(
    review: ClaimValidationArtifactReview | None,
    *,
    summary_title: str,
) -> list[ExportSection]:
    if review is None:
        return []

    blocks = [_paragraph(review.summary)]
    if review.unsupported_findings:
        blocks.append(
            _bullets(_finding_lines(review.unsupported_findings), heading="Unsupported findings")
        )
    if review.supported_findings:
        blocks.append(
            _bullets(_finding_lines(review.supported_findings), heading="Supported findings")
        )
    if review.advisory_notes:
        blocks.append(_bullets(review.advisory_notes, heading="Advisory notes"))
    return [ExportSection(title=summary_title, blocks=blocks)]


def _grounding_issue_lines(issues: Sequence[GroundingIssue]) -> list[str]:
    lines: list[str] = []
    for issue in issues:
        line = f"{issue.field}: {issue.offending_text} ({issue.reason})"
        if issue.revision_guidance:
            line = f"{line} | Revision guidance: {issue.revision_guidance}"
        lines.append(line)
    return lines


def serialize_review_brief(payload: object) -> ExportDocument:
    """Serialize an aggregate review result into one export document."""

    if not isinstance(payload, ReviewBriefExportPayload):
        raise TypeError("review_brief exports require ReviewBriefExportPayload.")

    result = payload.result
    display_claim_validation = payload.display_claim_validation
    sections: list[ExportSection] = []
    warnings = list(result.warnings)

    if result.candidate_profile is not None:
        sections.extend(_candidate_profile_sections(result.candidate_profile))
    if result.ats_audit is not None:
        sections.extend(_ats_sections(result.ats_audit))
    if result.match_analysis is not None:
        sections.extend(_match_sections(result.match_analysis))
    if result.cv_rewrite is not None:
        rewrite_doc = serialize_cv_rewrite(
            CVRewriteExportPayload(
                rewrite=result.cv_rewrite,
                review=display_claim_validation.cv_rewrite_review
                if display_claim_validation is not None
                else None,
            )
        )
        warnings.extend(f"Rewrite plan: {warning}" for warning in rewrite_doc.warnings)
        sections.extend(rewrite_doc.sections)
    if result.cover_letter is not None:
        cover_doc = serialize_cover_letters(
            CoverLetterExportPayload(
                cover_letters=result.cover_letter,
                review=display_claim_validation.cover_letter_review
                if display_claim_validation is not None
                else None,
            )
        )
        warnings.extend(f"Cover letters: {warning}" for warning in cover_doc.warnings)
        sections.extend(cover_doc.sections)
    if result.interview_prep is not None:
        interview_doc = serialize_interview_prep(
            InterviewPrepExportPayload(
                interview_prep=result.interview_prep,
                review=display_claim_validation.interview_prep_review
                if display_claim_validation is not None
                else None,
            )
        )
        warnings.extend(f"Interview prep: {warning}" for warning in interview_doc.warnings)
        sections.extend(interview_doc.sections)
    if display_claim_validation is not None:
        trust_doc = serialize_trust_check(display_claim_validation)
        warnings.extend(f"Trust Check: {warning}" for warning in trust_doc.warnings)
        sections.extend(trust_doc.sections)

    if not sections:
        sections.append(
            ExportSection(
                title="Review Summary", blocks=[_paragraph("No review content available.")]
            )
        )

    metadata = [f"Flow: {payload.flow_label}", f"Session: {result.session.session_id}"]
    active_run_id = result.session.active_run_id
    if active_run_id:
        metadata.append(f"Run: {active_run_id}")
    return ExportDocument(
        title=f"CareerCopilot {payload.flow_label}",
        metadata=metadata,
        warnings=warnings,
        sections=sections,
    )


def serialize_cv_rewrite(payload: object) -> ExportDocument:
    """Serialize a rewrite plan into one export document."""

    if not isinstance(payload, CVRewriteExportPayload):
        raise TypeError("cv_rewrite exports require CVRewriteExportPayload.")

    sections = [
        ExportSection(title="Rewrite Overview", blocks=[_paragraph(payload.rewrite.overview)])
    ]
    for section in payload.rewrite.sections:
        blocks: list[ExportBlock] = []
        if section.purpose is not None:
            blocks.append(_paragraph(section.purpose, heading="Purpose"))
        for item in section.items:
            blocks.extend(_rewrite_item_blocks(item))
        sections.append(ExportSection(title=section.title, blocks=blocks))
    sections.extend(_claim_review_sections(payload.review, summary_title="Rewrite Trust Check"))
    return ExportDocument(
        title="Rewrite Plan",
        warnings=_warning_lines_from_review(payload.review),
        sections=sections,
    )


def _rewrite_item_blocks(item: RewritePlanItem) -> list[ExportBlock]:
    blocks: list[ExportBlock] = []
    heading = item.title or item.kind.replace("_", " ").title()
    if item.kind == "rewrite" and item.rewrite is not None:
        lines = [
            f"Section: {item.rewrite.section}",
            f"Current text: {item.rewrite.current_text}",
            f"Rewritten text: {item.rewrite.rewritten_text}",
        ]
        if item.rewrite.rationale:
            lines.append(f"Rationale: {item.rewrite.rationale}")
        blocks.append(_paragraph("\n".join(lines), heading=heading))
        return blocks
    if item.guidance is not None:
        text = item.guidance
        if item.priority is not None:
            text = f"Priority: {item.priority}\n{text}"
        blocks.append(_paragraph(text, heading=heading))
    return blocks


def serialize_cover_letters(payload: object) -> ExportDocument:
    """Serialize cover letters into one export document."""

    if not isinstance(payload, CoverLetterExportPayload):
        raise TypeError("cover_letter exports require CoverLetterExportPayload.")

    sections = [
        ExportSection(
            title=f"{tone_label(letter.tone)} Cover Letter",
            blocks=[_paragraph(letter.content)],
        )
        for letter in payload.cover_letters.letters
    ]
    sections.extend(
        _claim_review_sections(payload.review, summary_title="Cover Letter Trust Check")
    )
    return ExportDocument(
        title="Cover Letters",
        warnings=_warning_lines_from_review(payload.review),
        sections=sections,
    )


def serialize_trust_check(payload: object) -> ExportDocument:
    """Serialize the Trust Check result into one export document."""

    if not isinstance(payload, ClaimValidationResult):
        raise TypeError("trust_check exports require ClaimValidationResult.")

    sections = [
        ExportSection(
            title="Trust Check Summary",
            blocks=[
                _paragraph(payload.validation_summary),
                _bullets(
                    [
                        f"Supported findings: {len(payload.supported_findings)}",
                        f"Unsupported findings: {len(payload.unsupported_findings)}",
                    ]
                ),
            ],
        )
    ]
    for label, review in payload.iter_reviews():
        sections.extend(_claim_review_sections(review, summary_title=f"{label} Review"))
    warnings = []
    if payload.unsupported_findings:
        warnings.append(f"Unsupported findings: {len(payload.unsupported_findings)}")
    return ExportDocument(title="Trust Check", warnings=warnings, sections=sections)


def serialize_interview_prep(payload: object) -> ExportDocument:
    """Serialize interview prep into one export document."""

    if not isinstance(payload, InterviewPrepExportPayload):
        raise TypeError("interview_prep exports require InterviewPrepExportPayload.")

    star_blocks = [
        _paragraph(text, heading=star_hint.topic)
        for star_hint in payload.interview_prep.star_hints
        if (text := _star_hint_text(star_hint))
    ]

    sections = [
        ExportSection(
            title="Interview Prep Summary", blocks=[_paragraph(payload.interview_prep.prep_summary)]
        ),
        ExportSection(title="Weak Areas", blocks=[_bullets(payload.interview_prep.weak_areas)]),
        ExportSection(
            title="Likely Interview Questions",
            blocks=[_bullets(_question_lines(payload.interview_prep.questions))],
        ),
        ExportSection(
            title="STAR Examples",
            blocks=star_blocks or [_paragraph("No STAR examples returned.")],
        ),
    ]
    sections.extend(
        _claim_review_sections(payload.review, summary_title="Interview Prep Trust Check")
    )
    return ExportDocument(
        title="Interview Prep",
        warnings=_warning_lines_from_review(payload.review),
        sections=sections,
    )


def _question_lines(questions: Sequence[InterviewQuestion]) -> list[str]:
    lines: list[str] = []
    for question in questions:
        line = f"[{question.category.replace('_', ' ').title()}] {question.question}"
        if question.rationale:
            line = f"{line} | {question.rationale}"
        lines.append(line)
    return lines


def _star_hint_text(star_hint: StarHint) -> str:
    parts = []
    if star_hint.situation:
        parts.append(f"Situation: {star_hint.situation}")
    if star_hint.task:
        parts.append(f"Task: {star_hint.task}")
    if star_hint.action:
        parts.append(f"Action: {star_hint.action}")
    if star_hint.result:
        parts.append(f"Result: {star_hint.result}")
    return "\n".join(parts)


def serialize_keyword_placement(payload: object) -> ExportDocument:
    """Serialize a keyword placement plan into one export document."""

    if not isinstance(payload, KeywordPlacementPlanResult):
        raise TypeError("keyword_placement_plan exports require KeywordPlacementPlanResult.")

    groups: dict[str, list[KeywordPlacementItem]] = defaultdict(list)
    for item in payload.items:
        groups[item.coverage_status].append(item)
    sections = [
        ExportSection(title="Keyword Placement Overview", blocks=[_paragraph(payload.overview)])
    ]
    for status in ("missing_supportable", "weak", "unsupported_to_add", "covered"):
        items = groups.get(status, [])
        if not items:
            continue
        blocks = [_paragraph(_keyword_item_text(item), heading=item.keyword) for item in items]
        sections.append(
            ExportSection(
                title=status.replace("_", " ").title(),
                blocks=blocks,
            )
        )
    warnings = [
        f"Unsupported to add: {item.keyword}"
        for item in payload.items
        if item.coverage_status == "unsupported_to_add"
    ]
    return ExportDocument(title="Keyword Placement Plan", warnings=warnings, sections=sections)


def _keyword_item_text(item: KeywordPlacementItem) -> str:
    lines = [
        f"Importance: {item.importance.title()}",
        f"Coverage: {item.coverage_status.replace('_', ' ')}",
        f"Why it matters: {item.why_it_matters}",
        "Recommended sections: "
        + ", ".join(
            target.section if target.reason is None else f"{target.section} ({target.reason})"
            for target in item.recommended_sections
        ),
        f"Suggested direction: {item.suggested_direction}",
    ]
    if item.grounded_evidence:
        lines.append("Grounded evidence: " + " | ".join(item.grounded_evidence))
    if item.caution_note:
        lines.append(f"Caution: {item.caution_note}")
    return "\n".join(lines)


def serialize_story_bank(payload: object) -> ExportDocument:
    """Serialize a story bank into one export document."""

    if not isinstance(payload, StoryBankResult):
        raise TypeError("story_bank exports require StoryBankResult.")

    sections = [ExportSection(title="Story Bank Overview", blocks=[_paragraph(payload.overview)])]
    for card in payload.cards:
        blocks = [
            _paragraph(card.summary, heading="Summary"),
            _bullets(
                [use_case.replace("_", " ") for use_case in card.best_use_cases],
                heading="Best use cases",
            ),
        ]
        if card.skills_supported:
            blocks.append(_bullets(card.skills_supported, heading="Skills supported"))
        if card.requirements_supported:
            blocks.append(_bullets(card.requirements_supported, heading="Requirements supported"))
        star_lines = [
            f"Situation: {card.star.situation}" if card.star.situation else None,
            f"Task: {card.star.task}" if card.star.task else None,
            f"Action: {card.star.action}" if card.star.action else None,
            f"Result: {card.star.result}" if card.star.result else None,
        ]
        if any(star_lines):
            blocks.append(
                _bullets([line for line in star_lines if line is not None], heading="STAR framing")
            )
        blocks.append(
            _bullets(
                [
                    f"{evidence.source_label or evidence.source_type}: {evidence.excerpt}"
                    for evidence in card.source_evidence
                ],
                heading="Evidence anchors",
            )
        )
        if card.confidence_note:
            blocks.append(_paragraph(card.confidence_note, heading="Confidence note"))
        sections.append(ExportSection(title=card.title, blocks=blocks))
    return ExportDocument(title="Story Bank", sections=sections)


def serialize_tailored_cv(payload: object) -> ExportDocument:
    """Serialize a tailored CV draft package into one export document."""

    if not isinstance(payload, TailoredCVDraftPackage):
        raise TypeError("tailored_cv_draft exports require TailoredCVDraftPackage.")

    warnings = []
    if payload.grounding_review.verdict != "pass":
        warnings.append(f"Grounding review: {payload.grounding_review.summary}")
    warnings.extend(_warning_lines_from_review(payload.claim_review))
    sections = [
        ExportSection(
            title="Tailored CV Overview",
            blocks=[
                _paragraph(payload.draft.overview),
                _paragraph(payload.draft.headline, heading="Headline"),
            ],
        )
    ]
    for section in payload.draft.sections:
        blocks: list[ExportBlock] = []
        for block in section.blocks:
            if block.content is not None:
                blocks.append(_paragraph(block.content, heading=block.heading))
            if block.bullets:
                blocks.append(_bullets(block.bullets, heading=block.heading))
        sections.append(ExportSection(title=section.title, blocks=blocks))
    if payload.draft.usage_notes:
        sections.append(
            ExportSection(title="Usage Notes", blocks=[_bullets(payload.draft.usage_notes)])
        )
    if payload.grounding_review.issues:
        sections.append(
            ExportSection(
                title="Grounding Review",
                blocks=[
                    _paragraph(payload.grounding_review.summary),
                    _bullets(
                        _grounding_issue_lines(payload.grounding_review.issues), heading="Issues"
                    ),
                ],
            )
        )
    sections.extend(_claim_review_sections(payload.claim_review, summary_title="Claim Review"))
    metadata = []
    if payload.draft.source_language is not None:
        metadata.append(f"Source language: {payload.draft.source_language}")
    return ExportDocument(
        title="Tailored CV Draft",
        metadata=metadata,
        warnings=warnings,
        sections=sections,
    )


def serialize_run_diff(payload: object) -> ExportDocument:
    """Serialize a run diff into one export document."""

    if not isinstance(payload, AnalysisDiffResult):
        raise TypeError("run_diff exports require AnalysisDiffResult.")

    metric_lines = [format_metric_delta(metric) for metric in payload.metric_deltas] or [
        "No metric deltas."
    ]
    list_lines = [format_list_delta(delta) for delta in payload.list_deltas] or [
        "No structured-list deltas."
    ]
    artifact_lines = [
        f"[{artifact_change_badge(delta)}] {delta.summary}" for delta in payload.artifact_deltas
    ] or ["No artifact deltas."]
    trust_lines = [format_finding_delta(delta) for delta in payload.trust_check_deltas] or [
        "No Trust Check deltas."
    ]

    sections = [
        ExportSection(title="Run Diff Summary", blocks=[_paragraph(payload.summary)]),
        ExportSection(title="Metrics", blocks=[_bullets(metric_lines)]),
        ExportSection(title="Structured Lists", blocks=[_bullets(list_lines)]),
        ExportSection(title="Artifacts", blocks=[_bullets(artifact_lines)]),
        ExportSection(title="Trust Check", blocks=[_bullets(trust_lines)]),
    ]
    warnings = [] if payload.material_change else ["No material rerun change was detected."]
    return ExportDocument(
        title="Run Diff",
        metadata=[f"Base run: {payload.base_run_id}", f"Compare run: {payload.compare_run_id}"],
        warnings=warnings,
        sections=sections,
    )


def _candidate_profile_sections(profile: CandidateProfile) -> list[ExportSection]:
    blocks: list[ExportBlock] = []
    identity = [value for value in (profile.full_name, profile.headline, profile.location) if value]
    if identity:
        blocks.append(_bullets(identity, heading="Candidate"))
    if profile.summary:
        blocks.append(_paragraph(profile.summary, heading="Summary"))
    if profile.skills:
        blocks.append(_bullets(profile.skills, heading="Skills"))
    if profile.experience:
        blocks.append(_bullets(_experience_lines(profile.experience), heading="Experience"))
    if profile.education:
        blocks.append(
            _bullets(
                [
                    education.institution
                    if education.degree is None
                    else f"{education.institution} - {education.degree}"
                    for education in profile.education
                ],
                heading="Education",
            )
        )
    return [
        ExportSection(
            title="Candidate Profile",
            blocks=blocks or [_paragraph("No profile summary available.")],
        )
    ]


def _experience_lines(experience_items: Sequence[ExperienceItem]) -> list[str]:
    lines = []
    for item in experience_items:
        role_line = f"{item.role} at {item.company}"
        achievements = "; ".join(item.achievements[:2])
        if achievements:
            role_line = f"{role_line}: {achievements}"
        lines.append(role_line)
    return lines


def _ats_sections(result: ATSAuditResult) -> list[ExportSection]:
    blocks = [
        _paragraph(result.summary),
        _bullets(
            [
                f"Overall ATS score: {result.overall_ats_score}",
                f"Section clarity: {result.section_clarity_score}",
                f"Keyword coverage: {result.keyword_coverage_score}",
                f"Parseability: {result.parseability_score}",
                f"Experience specificity: {result.experience_specificity_score}",
                f"Format risk: {result.format_risk_score}",
            ],
            heading="Scores",
        ),
    ]
    if result.strengths:
        blocks.append(_bullets(result.strengths, heading="Strengths"))
    if result.issues:
        blocks.append(_bullets(_ats_issue_lines(result.issues), heading="Issues"))
    if result.missing_keywords:
        blocks.append(_bullets(result.missing_keywords, heading="Missing keywords"))
    if result.rewrite_targets:
        blocks.append(
            _bullets(_rewrite_target_lines(result.rewrite_targets), heading="Rewrite targets")
        )
    return [ExportSection(title="ATS Audit", blocks=blocks)]


def _ats_issue_lines(issues: Sequence[ATSIssue]) -> list[str]:
    return [f"[{issue.severity.title()}] {issue.title}: {issue.explanation}" for issue in issues]


def _rewrite_target_lines(targets: Sequence[RewriteTarget]) -> list[str]:
    return [
        f"{target.section}: {target.current_problem} -> {target.suggested_fix}"
        for target in targets
    ]


def _match_sections(result: MatchAnalysisResult) -> list[ExportSection]:
    blocks = [_paragraph(result.fit_summary)]
    blocks.append(_paragraph(f"Overall match score: {result.overall_match_score}", heading="Score"))
    if result.key_fit_points:
        blocks.append(_bullets(result.key_fit_points, heading="Key fit points"))
    if result.strongest_cv_evidence:
        blocks.append(_bullets(result.strongest_cv_evidence, heading="Strongest CV evidence"))
    if result.matched_requirements:
        blocks.append(
            _bullets(
                _requirement_lines(result.matched_requirements), heading="Matched requirements"
            )
        )
    if result.partial_matches:
        blocks.append(
            _bullets(_requirement_lines(result.partial_matches), heading="Partial matches")
        )
    if result.missing_skills:
        blocks.append(_bullets(result.missing_skills, heading="Missing skills"))
    return [ExportSection(title="Role Fit", blocks=blocks)]


def _requirement_lines(requirements: Sequence[RequirementMatch]) -> list[str]:
    lines: list[str] = []
    for requirement in requirements:
        line = f"{requirement.requirement.requirement} ({requirement.match_score})"
        if requirement.explanation:
            line = f"{line}: {requirement.explanation}"
        elif requirement.evidence:
            line = f"{line}: {' | '.join(requirement.evidence)}"
        lines.append(line)
    return lines


EXPORT_DEFINITIONS: dict[str, ArtifactExportDefinition] = {}


def register_export_definition(kind: str, definition: ArtifactExportDefinition) -> None:
    """Register one export definition in the shared export registry."""

    EXPORT_DEFINITIONS[kind] = definition


def get_export_definition(kind: str) -> ArtifactExportDefinition:
    """Return the serializer definition for one artifact kind."""

    try:
        return EXPORT_DEFINITIONS[kind]
    except KeyError as exc:
        raise KeyError(f"No export serializer is registered for '{kind}'.") from exc


def default_export_file_stem(kind: str) -> str:
    """Return the default file stem for one artifact kind."""

    return get_export_definition(kind).default_file_stem


register_export_definition(
    "review_brief",
    ArtifactExportDefinition(
        serializer=serialize_review_brief,
        default_formats=(
            ExportFormat.MARKDOWN,
            ExportFormat.DOCX,
            ExportFormat.PDF,
            ExportFormat.JSON,
        ),
        default_file_stem="career-copilot-review",
    ),
)


register_export_definition(
    "cv_rewrite",
    ArtifactExportDefinition(
        serializer=serialize_cv_rewrite,
        default_formats=(ExportFormat.MARKDOWN, ExportFormat.DOCX, ExportFormat.PDF),
        default_file_stem="rewrite-plan",
    ),
)
register_export_definition(
    "cover_letter",
    ArtifactExportDefinition(
        serializer=serialize_cover_letters,
        default_formats=(
            ExportFormat.TXT,
            ExportFormat.MARKDOWN,
            ExportFormat.DOCX,
            ExportFormat.PDF,
        ),
        default_file_stem="cover-letters",
    ),
)
register_export_definition(
    "trust_check",
    ArtifactExportDefinition(
        serializer=serialize_trust_check,
        default_formats=(ExportFormat.MARKDOWN, ExportFormat.DOCX, ExportFormat.PDF),
        default_file_stem="trust-check",
    ),
)
register_export_definition(
    "interview_prep",
    ArtifactExportDefinition(
        serializer=serialize_interview_prep,
        default_formats=(ExportFormat.MARKDOWN, ExportFormat.DOCX, ExportFormat.PDF),
        default_file_stem="interview-prep",
    ),
)
register_export_definition(
    "keyword_placement_plan",
    ArtifactExportDefinition(
        serializer=serialize_keyword_placement,
        default_formats=(
            ExportFormat.MARKDOWN,
            ExportFormat.DOCX,
            ExportFormat.PDF,
            ExportFormat.JSON,
        ),
        default_file_stem="keyword-placement-plan",
    ),
)
register_export_definition(
    "story_bank",
    ArtifactExportDefinition(
        serializer=serialize_story_bank,
        default_formats=(ExportFormat.MARKDOWN, ExportFormat.DOCX, ExportFormat.PDF),
        default_file_stem="story-bank",
    ),
)
register_export_definition(
    "tailored_cv_draft",
    ArtifactExportDefinition(
        serializer=serialize_tailored_cv,
        default_formats=(ExportFormat.MARKDOWN, ExportFormat.DOCX, ExportFormat.PDF),
        default_file_stem="tailored-cv-draft",
    ),
)
register_export_definition(
    "run_diff",
    ArtifactExportDefinition(
        serializer=serialize_run_diff,
        default_formats=(ExportFormat.MARKDOWN, ExportFormat.DOCX, ExportFormat.PDF),
        default_file_stem="run-diff",
    ),
)


__all__ = [
    "ArtifactExportDefinition",
    "CVRewriteExportPayload",
    "CoverLetterExportPayload",
    "default_export_file_stem",
    "EXPORT_DEFINITIONS",
    "InterviewPrepExportPayload",
    "ReviewBriefExportPayload",
    "get_export_definition",
    "register_export_definition",
    "serialize_cover_letters",
    "serialize_cv_rewrite",
    "serialize_interview_prep",
    "serialize_keyword_placement",
    "serialize_review_brief",
    "serialize_run_diff",
    "serialize_story_bank",
    "serialize_tailored_cv",
    "serialize_trust_check",
]
