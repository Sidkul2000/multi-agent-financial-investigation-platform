"""
Main Guardrail Validator.

Orchestrates all validation checks including hallucination detection,
citation validation, and confidence scoring.
"""

import logging
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from .citation_checker import CitationChecker, CitationReport
from .hallucination_detector import HallucinationDetector, HallucinationReport

logger = logging.getLogger(__name__)


class ValidationReport(BaseModel):
    """Complete validation report."""

    hallucination_report: HallucinationReport = Field(..., description="Hallucination detection")
    citation_report: CitationReport = Field(..., description="Citation validation")
    overall_passed: bool = Field(..., description="Whether validation passed")
    confidence_score: float = Field(..., description="Overall confidence", ge=0.0, le=1.0)
    evidence_quality: str = Field(..., description="Evidence quality: weak, moderate, strong")
    critical_issues: List[str] = Field(..., description="Critical issues found")
    recommendations: List[str] = Field(..., description="All recommendations")


class GuardrailValidator:
    """
    Main guardrail validator.

    Orchestrates all validation checks:
    - Hallucination detection
    - Citation validation
    - Confidence scoring
    - Evidence quality assessment
    """

    def __init__(self):
        """Initialize validator."""
        self.hallucination_detector = HallucinationDetector()
        self.citation_checker = CitationChecker()

    def validate(
        self,
        state: Dict[str, Any],
    ) -> ValidationReport:
        """
        Run complete validation on investigation state.

        Args:
            state: Investigation state to validate

        Returns:
            ValidationReport with all validation results
        """
        logger.info(f"[GuardrailValidator] Starting validation for {state.get('investigation_id')}")

        # Run hallucination detection
        hallucination_report = self.hallucination_detector.detect_hallucinations(
            outputs=state,
            evidence=state.get("evidence", []),
            tool_results=state.get("tool_calls", []),
        )

        # Run citation validation
        citation_report = self.citation_checker.check_citations(
            policy_violations=state.get("policy_violations", []),
            compliance_citations=state.get("compliance_citations", []),
        )

        # Calculate overall confidence
        confidence_score = self._calculate_confidence(
            state, hallucination_report, citation_report
        )

        # Assess evidence quality
        evidence_quality = self._assess_evidence_quality(
            state, hallucination_report
        )

        # Determine if passed
        overall_passed = (
            hallucination_report.is_safe and
            citation_report.passed and
            confidence_score >= 0.6
        )

        # Collect critical issues
        critical_issues = self._collect_critical_issues(
            hallucination_report, citation_report
        )

        # Merge recommendations
        recommendations = (
            hallucination_report.recommendations +
            [f"Improve citation quality (current: {citation_report.average_quality:.2f})"]
            if citation_report.average_quality < 0.8 else []
        )

        report = ValidationReport(
            hallucination_report=hallucination_report,
            citation_report=citation_report,
            overall_passed=overall_passed,
            confidence_score=confidence_score,
            evidence_quality=evidence_quality,
            critical_issues=critical_issues,
            recommendations=recommendations,
        )

        logger.info(
            f"[GuardrailValidator] Complete: passed={overall_passed}, "
            f"confidence={confidence_score:.3f}, quality={evidence_quality}"
        )

        return report

    def _calculate_confidence(
        self,
        state: Dict[str, Any],
        hallucination_report: HallucinationReport,
        citation_report: CitationReport,
    ) -> float:
        """Calculate overall confidence score."""
        # Base confidence from research completeness
        transaction_analysis = state.get("transaction_analysis", {})
        research_completeness = transaction_analysis.get("completeness_score", 0.5)

        # Factor in hallucination score (inverse - lower is better)
        hallucination_penalty = hallucination_report.hallucination_score

        # Factor in citation quality
        citation_quality = citation_report.average_quality

        # Weighted average
        confidence = (
            research_completeness * 0.4 +
            (1.0 - hallucination_penalty) * 0.4 +
            citation_quality * 0.2
        )

        return min(max(confidence, 0.0), 1.0)

    def _assess_evidence_quality(
        self,
        state: Dict[str, Any],
        hallucination_report: HallucinationReport,
    ) -> str:
        """Assess overall evidence quality."""
        evidence = state.get("evidence", [])
        patterns = state.get("suspicious_patterns", [])
        violations = state.get("policy_violations", [])

        # Count evidence items
        evidence_count = len(evidence)
        findings_count = len(patterns) + len(violations)

        # Calculate evidence-to-findings ratio
        if findings_count > 0:
            ratio = evidence_count / findings_count
        else:
            ratio = 1.0 if evidence_count > 0 else 0.0

        # Factor in hallucination score
        hallucination_score = hallucination_report.hallucination_score

        # Determine quality
        if ratio >= 1.0 and hallucination_score < 0.2:
            return "strong"
        elif ratio >= 0.5 and hallucination_score < 0.5:
            return "moderate"
        else:
            return "weak"

    def _collect_critical_issues(
        self,
        hallucination_report: HallucinationReport,
        citation_report: CitationReport,
    ) -> List[str]:
        """Collect all critical issues."""
        issues = []

        # Critical hallucination checks
        for check in hallucination_report.checks:
            if not check.passed and check.severity == "critical":
                issues.append(f"Hallucination: {check.message}")

        # Invalid citations
        for validation in citation_report.validations:
            if not validation.is_valid and validation.issues:
                issues.append(
                    f"Citation for '{validation.violation_type}': {', '.join(validation.issues)}"
                )

        return issues
