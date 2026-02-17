"""
Guardrails Module.

Multi-layer validation to prevent hallucinations and ensure evidence quality.
"""

from .citation_checker import CitationChecker, CitationReport, CitationValidation
from .hallucination_detector import (
    HallucinationCheck,
    HallucinationDetector,
    HallucinationReport,
)
from .validator import GuardrailValidator, ValidationReport

__all__ = [
    # Main validator
    "GuardrailValidator",
    "ValidationReport",
    # Hallucination detection
    "HallucinationDetector",
    "HallucinationReport",
    "HallucinationCheck",
    # Citation checking
    "CitationChecker",
    "CitationReport",
    "CitationValidation",
]
