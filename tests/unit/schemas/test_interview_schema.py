import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint


def test_interview_prep_result_validates_questions_and_star_hints() -> None:
    result = InterviewPrepResult(
        questions=[
            InterviewQuestion(question="Tell me about a time you automated reporting."),
            InterviewQuestion(question="How do you validate dashboard accuracy?"),
            InterviewQuestion(question="Describe a SQL optimization you made."),
            InterviewQuestion(question="What analytics project are you most proud of?"),
            InterviewQuestion(question="How would you close a tooling skill gap quickly?"),
        ],
        weak_areas=["Experimentation vocabulary"],
        star_hints=[
            StarHint(
                topic="Dashboard automation",
                situation="Manual reporting took hours each week.",
                task="Reduce reporting overhead.",
                action="Built SQL dashboards and automated refreshes.",
                result="Saved the team several hours every week.",
            ),
            StarHint(topic="Stakeholder reporting"),
            StarHint(topic="Query tuning"),
        ],
        prep_summary="Prepare one STAR example and review experimentation terminology.",
    )

    assert len(result.questions) == 5
    assert result.star_hints[0].topic == "Dashboard automation"


def test_interview_question_rejects_invalid_category() -> None:
    with pytest.raises(ValidationError):
        InterviewQuestion.model_validate(
            {
                "question": "What are your salary expectations?",
                "category": "hr",
            }
        )


def test_interview_prep_json_schema_contains_summary() -> None:
    schema = InterviewPrepResult.model_json_schema()

    assert "prep_summary" in schema["required"]
    assert schema["properties"]["questions"]["minItems"] == 1
    assert schema["properties"]["weak_areas"]["minItems"] == 1
    assert schema["properties"]["star_hints"]["minItems"] == 3
    assert schema["properties"]["star_hints"]["maxItems"] == 3


def test_interview_prep_result_rejects_incomplete_outputs() -> None:
    with pytest.raises(ValidationError):
        InterviewPrepResult.model_validate(
            {
                "questions": [{"question": "Only one question"}] * 4,
                "star_hints": [{"topic": "Only one hint"}] * 2,
                "prep_summary": "Too short on required items.",
            }
        )


def test_interview_prep_result_allows_more_than_eight_questions() -> None:
    result = InterviewPrepResult.model_validate(
        {
            "questions": [{"question": f"Question {index}"} for index in range(9)],
            "weak_areas": ["ETL gaps"],
            "star_hints": [{"topic": f"Topic {index}"} for index in range(3)],
            "prep_summary": "Prepare grounded STAR examples.",
        }
    )

    assert len(result.questions) == 9


def test_interview_prep_result_rejects_non_exact_star_hint_count() -> None:
    with pytest.raises(ValidationError):
        InterviewPrepResult.model_validate(
            {
                "questions": [{"question": f"Question {index}"} for index in range(3)],
                "weak_areas": ["ETL gaps"],
                "star_hints": [{"topic": f"Topic {index}"} for index in range(2)],
                "prep_summary": "Prepare grounded STAR examples.",
            }
        )

    with pytest.raises(ValidationError):
        InterviewPrepResult.model_validate(
            {
                "questions": [{"question": f"Question {index}"} for index in range(3)],
                "weak_areas": ["ETL gaps"],
                "star_hints": [{"topic": f"Topic {index}"} for index in range(4)],
                "prep_summary": "Prepare grounded STAR examples.",
            }
        )


def test_interview_prep_result_rejects_blank_question_topic_and_weak_area() -> None:
    with pytest.raises(ValidationError):
        InterviewPrepResult.model_validate(
            {
                "questions": [
                    {"question": "Valid question"},
                    {"question": "Another question"},
                    {"question": "Third question"},
                    {"question": "Fourth question"},
                    {"question": "   "},
                ],
                "weak_areas": ["   "],
                "star_hints": [
                    {"topic": "Grounded topic"},
                    {"topic": "Another topic"},
                    {"topic": "   "},
                ],
                "prep_summary": "Prepare grounded STAR examples.",
            }
        )
