from __future__ import annotations

from ai_cv_assistant.schemas.keyword_planner import (
    KeywordCoverageStatus,
    KeywordImportance,
    KeywordPlacementItem,
    KeywordPlacementPlanResult,
    KeywordPlacementTarget,
)
from ai_cv_assistant.ui.render.keyword_placement_section import (
    build_keyword_placement_warning,
    filter_keyword_placement_items,
    group_keyword_placement_items,
    render_keyword_placement_section,
    sort_keyword_placement_items,
    visible_keyword_placement_groups,
)


def _item(
    keyword: str,
    status: KeywordCoverageStatus,
    importance: KeywordImportance,
    *,
    caution_note: str | None = None,
) -> KeywordPlacementItem:
    return KeywordPlacementItem(
        keyword=keyword,
        importance=importance,
        coverage_status=status,
        why_it_matters="Role-relevant keyword.",
        recommended_sections=[KeywordPlacementTarget(section="Experience")],
        grounded_evidence=[],
        suggested_direction="Use carefully.",
        caution_note=caution_note,
    )


def test_sort_keyword_placement_items_prioritizes_risk_then_importance() -> None:
    items = [
        _item("SQL", "covered", "high"),
        _item("A/B testing", "unsupported_to_add", "medium", caution_note="Do not add."),
        _item("ETL", "missing_supportable", "high"),
        _item("Python", "weak", "high"),
    ]

    ordered = sort_keyword_placement_items(items)

    assert [item.keyword for item in ordered] == ["A/B testing", "ETL", "Python", "SQL"]


def test_filter_keyword_placement_items_can_hide_covered_items() -> None:
    items = [
        _item("SQL", "covered", "high"),
        _item("ETL", "missing_supportable", "high"),
    ]

    filtered = filter_keyword_placement_items(items, include_covered=False)

    assert [item.keyword for item in filtered] == ["ETL"]


def test_group_keyword_placement_items_preserves_display_order() -> None:
    items = [
        _item("SQL", "covered", "high"),
        _item("ETL", "missing_supportable", "high"),
        _item("Python", "weak", "medium"),
    ]

    groups = group_keyword_placement_items(items)

    assert list(groups) == [
        "unsupported_to_add",
        "missing_supportable",
        "weak",
        "covered",
    ]
    assert [item.keyword for item in groups["covered"]] == ["SQL"]


def test_visible_keyword_placement_groups_skips_empty_groups() -> None:
    items = [_item("ETL", "missing_supportable", "high")]

    groups = visible_keyword_placement_groups(items)

    assert groups == [("missing_supportable", "Supportable Gaps", items)]


def test_build_keyword_placement_warning_prefers_unsafe_additions() -> None:
    plan = KeywordPlacementPlanResult(
        overview="Plan overview.",
        items=[
            _item("A/B testing", "unsupported_to_add", "medium", caution_note="Do not add."),
            _item("ETL", "missing_supportable", "high"),
        ],
    )

    warning = build_keyword_placement_warning(plan)

    assert warning == "1 keyword should stay out unless the CV can prove it with real evidence."


def test_render_keyword_placement_section_uses_match_cards(monkeypatch) -> None:
    plan = KeywordPlacementPlanResult(
        overview="Plan overview.",
        items=[
            _item("ETL", "missing_supportable", "high", caution_note="Anchor this to evidence."),
        ],
    )
    card_markdown_calls: list[str] = []
    intro_calls: list[tuple[str, str | None]] = []
    warning_calls: list[str] = []
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.keyword_placement_section.render_section_intro",
        lambda title, subtitle=None, eyebrow=None: intro_calls.append((title, subtitle)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.cards.st.markdown",
        lambda body, unsafe_allow_html=False: card_markdown_calls.append(body),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.keyword_placement_section.st.warning",
        lambda body: warning_calls.append(body),
    )

    render_keyword_placement_section(plan, include_covered=False)

    assert warning_calls == [
        "1 keyword look supportable, but they still need evidence-first wording."
    ]
    assert intro_calls == [("Keyword Planner", "Plan overview.")]
    assert any('<article class="cc-match-card">' in call for call in card_markdown_calls)
    assert any("cc-match-card__badge" in call for call in card_markdown_calls)
