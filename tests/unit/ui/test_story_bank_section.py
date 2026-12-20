from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.ui.export import ExportFormat, build_export_downloads
from ai_cv_assistant.ui.render.story_bank_section import (
    filter_story_cards,
    format_story_evidence,
    group_story_cards_by_theme,
    story_card_keywords,
)


def build_story_bank_result() -> StoryBankResult:
    return StoryBankResult.model_validate(
        {
            "overview": "Grounded stories cluster around analytics delivery and reporting automation.",
            "cards": [
                {
                    "title": "Dashboard delivery",
                    "theme": "Analytics execution",
                    "summary": "Built KPI dashboards for leadership.",
                    "star": {"action": "Built weekly KPI dashboards for leadership."},
                    "skills_supported": ["SQL", "Python"],
                    "requirements_supported": ["Build dashboards in Python and SQL"],
                    "best_use_cases": ["behavioral_interview", "cv_summary"],
                    "source_evidence": [
                        {
                            "excerpt": "Built weekly KPI dashboards for leadership.",
                            "source_type": "experience",
                            "source_label": "Data Analyst at Example Corp",
                        }
                    ],
                },
                {
                    "title": "Reporting automation",
                    "theme": "Analytics execution",
                    "summary": "Automated recurring SQL reporting.",
                    "star": {"action": "Automated SQL reporting for recurring business reviews."},
                    "skills_supported": ["SQL"],
                    "requirements_supported": ["Run ETL pipelines"],
                    "best_use_cases": ["recruiter_screen"],
                    "source_evidence": [
                        {
                            "excerpt": "Automated SQL reporting for recurring business reviews.",
                            "source_type": "match_evidence",
                            "source_label": "Run ETL pipelines",
                        }
                    ],
                },
                {
                    "title": "Stakeholder communication",
                    "theme": "Communication",
                    "summary": "Communicated recurring reporting outputs to leadership.",
                    "star": {"result": "Created a repeatable reporting workflow for leadership."},
                    "skills_supported": ["Communication"],
                    "requirements_supported": [],
                    "best_use_cases": ["behavioral_interview"],
                    "source_evidence": [
                        {
                            "excerpt": "Created a repeatable reporting workflow for leadership.",
                            "source_type": "star_hint",
                            "source_label": "Leadership reporting communication",
                        }
                    ],
                },
            ],
        }
    )


def test_filter_story_cards_filters_by_use_case_and_theme() -> None:
    result = build_story_bank_result()

    filtered = filter_story_cards(
        result.cards,
        use_case="behavioral_interview",
        theme="Analytics execution",
    )

    assert [card.title for card in filtered] == ["Dashboard delivery"]


def test_group_story_cards_by_theme_preserves_input_order() -> None:
    result = build_story_bank_result()

    grouped = group_story_cards_by_theme(result.cards)

    assert list(grouped.keys()) == ["Analytics execution", "Communication"]
    assert [card.title for card in grouped["Analytics execution"]] == [
        "Dashboard delivery",
        "Reporting automation",
    ]


def test_format_story_evidence_emits_display_labels() -> None:
    result = build_story_bank_result()

    formatted = format_story_evidence(result.cards[0].source_evidence)

    assert formatted == [
        "Data Analyst at Example Corp: Built weekly KPI dashboards for leadership."
    ]


def test_story_card_keywords_dedupes_skills_and_requirements() -> None:
    card = (
        build_story_bank_result()
        .cards[0]
        .model_copy(
            update={
                "skills_supported": ["SQL", "sql", "Python"],
                "requirements_supported": ["Build dashboards in Python and SQL", "sql"],
            }
        )
    )

    keywords = story_card_keywords(card)

    assert keywords == ["SQL", "Python", "Build dashboards in Python and SQL"]


def test_export_story_bank_markdown_includes_star_framing() -> None:
    downloads = build_export_downloads(
        "story_bank",
        build_story_bank_result(),
        file_stem="story-bank",
        formats=(ExportFormat.MARKDOWN,),
    )
    markdown = downloads[0].data.decode("utf-8")

    assert "### STAR framing" in markdown
    assert "- Action: Built weekly KPI dashboards for leadership." in markdown
