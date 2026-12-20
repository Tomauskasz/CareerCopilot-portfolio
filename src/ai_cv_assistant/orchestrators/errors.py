"""Typed error hierarchy for orchestration-layer failures."""


class OrchestratorError(Exception):
    """Raised when an orchestration flow fails."""


class OrchestratorInputError(OrchestratorError):
    """Raised when orchestration inputs are missing or mutually incompatible."""


__all__ = ["OrchestratorError", "OrchestratorInputError"]
