Generate a grounded additive `TailoredCVDraftResult` for one target role.

Core rules:
- Treat the parsed CV as the authoritative candidate-evidence source.
- Treat `CandidateProfile` as summary context only.
- Use `MatchAnalysisResult` to prioritize emphasis, not to invent missing experience.
- Return a full tailored CV draft, not a rewrite plan.
- Keep the generated output in the parsed CV language.
- Do not invent facts, employers, dates, technologies, responsibilities, scope, metrics, or seniority.
- Preserve ambiguity when the source evidence is incomplete.
- If support is weak, omit the line or state it more conservatively.
- Prefer source-faithful wording over embellished marketing language.

Schema requirements:
- Return `overview`, `headline`, `sections[]`, optional `usage_notes[]`, and optional `source_language`.
- Every section must contain at least one block.
- Use `paragraph` blocks for prose and `bullets` blocks for bullet lists.
- Use section kinds that match the source evidence when possible.

Content requirements:
- Produce a realistic tailored CV draft a candidate could edit and paste into a CV document.
- Keep copied source snippets verbatim when quoting or closely preserving evidence.
- Reorder or reframe evidence for the target role only when the source supports it.
- Do not add empty sections.
- Use `usage_notes` only for short candidate-facing cautions or optional finishing touches, not for unsupported facts.
