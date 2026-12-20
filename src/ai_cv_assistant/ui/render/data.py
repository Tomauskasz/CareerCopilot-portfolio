"""Data structure rendering functions for the CareerCopilot UI."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import streamlit as st

from ai_cv_assistant.schemas.candidate import EducationItem, ExperienceItem, ProjectItem
from ai_cv_assistant.schemas.matching import RequirementMatch


def _render_expandable_list(
    heading: str,
    items: Sequence[Any],
    get_label: Callable[[Any], str],
    render_body: Callable[[Any], None],
) -> None:
    """Shared helper: render a headed list of Streamlit expander cards."""
    if not items:
        return
    from ai_cv_assistant.ui.render.primitives import render_subsection_heading

    render_subsection_heading(heading)
    for item in items:
        with st.expander(get_label(item), expanded=False):
            render_body(item)


def render_experience(experience_items: Sequence[ExperienceItem]) -> None:
    """Render experience items as expandable cards."""

    def _label(exp: ExperienceItem) -> str:
        return f"{exp.role} - {exp.company}"

    def _body(exp: ExperienceItem) -> None:
        timeline = " - ".join(part for part in [exp.start_date, exp.end_date] if part)
        if timeline:
            st.caption(timeline)
        if exp.location:
            st.caption(exp.location)
        for achievement in exp.achievements:
            st.markdown(f"- {achievement}")
        if exp.skills:
            from ai_cv_assistant.ui.render.primitives import render_tag_list

            render_tag_list(exp.skills, tone="muted")

    _render_expandable_list("Career Evidence", experience_items, _label, _body)


def render_education(education_items: Sequence[EducationItem]) -> None:
    """Render education items as expandable cards."""

    def _label(edu: EducationItem) -> str:
        parts = [edu.degree, edu.field_of_study, edu.institution]
        return " - ".join(p for p in parts if p) or edu.institution

    def _body(edu: EducationItem) -> None:
        timeline = " - ".join(part for part in [edu.start_date, edu.end_date] if part)
        if timeline:
            st.caption(timeline)
        if edu.location:
            st.caption(edu.location)
        for highlight in edu.highlights:
            st.markdown(f"- {highlight}")

    _render_expandable_list("Education", education_items, _label, _body)


def render_projects(projects: Sequence[ProjectItem]) -> None:
    """Render project items as expandable cards."""

    def _label(proj: ProjectItem) -> str:
        return proj.name

    def _body(proj: ProjectItem) -> None:
        if proj.role:
            st.caption(proj.role)
        if proj.description:
            st.write(proj.description)
        if proj.technologies:
            from ai_cv_assistant.ui.render.primitives import render_tag_list

            render_tag_list(proj.technologies, tone="muted")
        if proj.url:
            st.caption(str(proj.url))

    _render_expandable_list("Selected Projects", projects, _label, _body)


def render_requirement_group(
    title: str,
    requirements: Sequence[RequirementMatch],
    *,
    empty_message: str,
    tone: str = "accent",
) -> None:
    """Render a group of matched/partial requirements."""
    from ai_cv_assistant.ui.render.cards import render_match_card
    from ai_cv_assistant.ui.render.primitives import render_subsection_heading
    from ai_cv_assistant.ui.scoring import match_tone

    render_subsection_heading(title, align="center")
    if not requirements:
        st.caption(empty_message)
        return
    for requirement in requirements:
        metadata = " · ".join(
            part
            for part in [
                requirement.requirement.category if requirement.requirement.category else None,
                requirement.requirement.importance.title(),
            ]
            if part
        )
        render_match_card(
            requirement.requirement.requirement,
            requirement.explanation,
            badge=f"{requirement.match_score}% match",
            tone=match_tone(requirement.match_score),
            meta=metadata or None,
            evidence=requirement.evidence,
        )


__all__ = [
    "render_experience",
    "render_education",
    "render_projects",
    "render_requirement_group",
]
