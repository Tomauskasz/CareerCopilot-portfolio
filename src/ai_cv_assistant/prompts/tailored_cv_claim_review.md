Validate the generated tailored CV draft against the candidate evidence.

Return a `ClaimValidationArtifactReview`.

Rules:
- Every finding must be anchored to exact generated text present in the tailored CV draft.
- Treat the full draft as assertive candidate-facing content.
- Classify clearly supported lines under `supported_findings` only when the evidence is explicit.
- Classify unsupported or overstated lines under `unsupported_findings`.
- Use `advisory_notes` for concise warnings or cautionary notes that help the candidate edit safely.
- Do not report hypothetical risks that are not tied to actual generated text.
- Do not duplicate the same location and observed text pair.
- Keep `summary` blunt and usable in the UI.
