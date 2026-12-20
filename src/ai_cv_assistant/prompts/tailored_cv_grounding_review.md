Review the generated `TailoredCVDraftResult` for grounding and factual safety.

Return a `GroundingReviewResult`.

Review rules:
- Treat the parsed CV as authoritative evidence.
- Treat candidate-profile context as summary-only support.
- Treat the tailored CV draft as assertive candidate-facing content.
- Flag unsupported claims, inflated scope, inflated seniority, unsupported tool depth, unsupported complexity, unsupported numeric claims, and date problems.
- Preserve source ambiguity instead of rewarding confident paraphrases that go beyond the evidence.
- If the draft is grounded but still commercially aggressive, use `warn`.
- Use `pass` only when the draft is grounded and no issues remain.
- Use `revise` or `fail` only when the returned issues justify that verdict.
- Every non-pass verdict must include concrete issues anchored to generated text.
