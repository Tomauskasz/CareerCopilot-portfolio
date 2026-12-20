"""Shared multilingual language-policy and text-normalization helpers."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from lingua import LanguageDetectorBuilder

from ai_cv_assistant.schemas.document import ParsedDocument

DEFAULT_OUTPUT_LANGUAGE: str | None = None


@dataclass(frozen=True, slots=True)
class LanguagePolicy:
    """Derived language policy for a single analysis run."""

    cv_language: str | None
    job_language: str | None
    output_language: str | None


@lru_cache(maxsize=1)
def _get_language_detector() -> Any:
    return LanguageDetectorBuilder.from_all_languages().build()


def _language_code_from_detection(text: str) -> tuple[str | None, float | None]:
    normalized = " ".join(text.split())
    if len(normalized) < 30:
        return None, None

    detector = _get_language_detector()
    language = detector.detect_language_of(normalized)
    if language is None:
        return None, None

    confidence = None
    for confidence_value in detector.compute_language_confidence_values(normalized):
        if confidence_value.language == language:
            confidence = float(confidence_value.value)
            break

    iso_code = getattr(language, "iso_code_639_1", None)
    if iso_code is not None:
        code_name = getattr(iso_code, "name", None)
        if isinstance(code_name, str) and code_name:
            return code_name.lower(), confidence

    language_name = getattr(language, "name", None)
    if isinstance(language_name, str) and language_name:
        return language_name.lower(), confidence
    return None, confidence


def detect_language(text: str) -> tuple[str | None, float | None]:
    """Detect the dominant language for a text snippet."""

    try:
        return _language_code_from_detection(text)
    except Exception:
        return None, None


def determine_language_policy(
    *,
    parsed_cv: ParsedDocument,
    job_description: ParsedDocument | None,
) -> LanguagePolicy:
    """Choose user-visible output language from the parsed CV language."""

    cv_language, _ = detect_language(parsed_cv.raw_text)
    job_language, _ = (
        detect_language(job_description.raw_text) if job_description is not None else (None, None)
    )
    output_language = cv_language or DEFAULT_OUTPUT_LANGUAGE
    return LanguagePolicy(
        cv_language=cv_language,
        job_language=job_language,
        output_language=output_language,
    )


def build_cv_language_instruction(
    *, parsed_cv: ParsedDocument, job_description: ParsedDocument | None
) -> str:
    """Build a consistent instruction for CV-language user-visible output."""

    policy = determine_language_policy(parsed_cv=parsed_cv, job_description=job_description)
    cv_language = policy.cv_language or "unknown"
    job_language = policy.job_language or "unknown"
    if policy.output_language is None:
        return (
            "Write all generated user-visible commentary in the dominant language of the parsed CV "
            f"when it is clear (detected CV language: `{cv_language}`, detected job-description language: `{job_language}`). "
            "The parsed CV language is uncertain, so preserve the language of the parsed CV text and do not translate "
            "source-derived content or quoted snippets."
        )
    return (
        "Write all generated user-visible commentary in the dominant language of the parsed CV "
        f"(detected CV language: `{cv_language}`, detected job-description language: `{job_language}`, "
        f"required output language: `{policy.output_language}`)."
    )


def normalize_unicode_text(text: str) -> str:
    """Normalize text for comparison without translating or dropping Unicode content."""

    return " ".join(
        unicodedata.normalize("NFC", unicodedata.normalize("NFKC", text)).casefold().split()
    )


def extract_unicode_tokens(text: str, *, min_length: int = 2) -> set[str]:
    """Extract broad Unicode-aware tokens suitable for lightweight overlap checks."""

    normalized = normalize_unicode_text(text)
    return {
        token
        for token in re.findall(r"[^\W\d_][\w+/#.-]*", normalized, flags=re.UNICODE)
        if len(token) >= min_length
    }


__all__ = [
    "DEFAULT_OUTPUT_LANGUAGE",
    "LanguagePolicy",
    "build_cv_language_instruction",
    "detect_language",
    "determine_language_policy",
    "extract_unicode_tokens",
    "normalize_unicode_text",
]
