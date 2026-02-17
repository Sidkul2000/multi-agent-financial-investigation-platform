"""
Hallucination Detection Module.

Detects unsupported claims and hallucinations in agent outputs.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class HallucinationCheck(BaseModel):
    """Individual hallucination check result."""

    check_type: str = Field(..., description="Type of hallucination check")
    passed: bool = Field(..., description="Whether check passed")
    severity: str = Field(..., description="Severity: low, medium, high, critical")
    claim: str = Field(..., description="Claim being validated")
    evidence: Optional[str] = Field(None, description="Evidence supporting or refuting claim")
    confidence: float = Field(..., description="Confidence in check result 0-1", ge=0.0, le=1.0)
    message: str = Field(..., description="Explanation of result")


class HallucinationReport(BaseModel):
    """Complete hallucination detection report."""

    total_checks: int = Field(..., description="Total checks performed")
    passed_checks: int = Field(..., description="Checks that passed")
    failed_checks: int = Field(..., description="Checks that failed")
    hallucination_score: float = Field(
        ..., description="Overall hallucination risk 0-1", ge=0.0, le=1.0
    )
    checks: List[HallucinationCheck] = Field(..., description="Individual check results")
    is_safe: bool = Field(..., description="Whether output is safe to use")
    recommendations: List[str] = Field(..., description="Recommendations to fix issues")


class HallucinationDetector:
    """
    Detects hallucinations in agent outputs.

    Validates that all claims are supported by evidence from tools.
    """

    # Patterns that suggest unsupported claims
    UNSUPPORTED_PATTERNS = [
        r'\b(?:appears|seems|looks like|suggests that)\b',
        r'\b(?:likely|probably|possibly|potentially|may|might|could)\b',
        r'\b(?:indicates|implies|hints at)\b',
        r'\b(?:presumably|supposedly|allegedly)\b',
        r'\b(?:I think|I believe|in my opinion)\b',
    ]

    # Numeric patterns that need evidence
    NUMERIC_CLAIM_PATTERNS = [
        r'\$[\d,]+(?:\.\d{2})?',  # Dollar amounts
        r'\b\d+\s*(?:transactions?|accounts?|violations?|patterns?)\b',  # Counts
        r'\b\d+(?:\.\d+)?%\b',  # Percentages
        r'\b(?:increased|decreased|rose|fell) by \d+',  # Changes
    ]

    # Entity patterns that need evidence
    ENTITY_PATTERNS = [
        r'\b[A-Z]{2,}\d+\b',  # Account/Transaction IDs (e.g., ACC0001, TX123)
        r'\$[\d,]+(?:\.\d{2})?',  # Specific dollar amounts
        r'\b\d{4}-\d{2}-\d{2}\b',  # Dates
    ]

    def __init__(self):
        """Initialize hallucination detector."""
        self.compiled_unsupported = [re.compile(p, re.IGNORECASE) for p in self.UNSUPPORTED_PATTERNS]
        self.compiled_numeric = [re.compile(p) for p in self.NUMERIC_CLAIM_PATTERNS]
        self.compiled_entity = [re.compile(p) for p in self.ENTITY_PATTERNS]

    def detect_hallucinations(
        self,
        outputs: Dict[str, Any],
        evidence: List[Dict[str, Any]],
        tool_results: List[Dict[str, Any]],
    ) -> HallucinationReport:
        """
        Detect hallucinations in agent outputs.

        Args:
            outputs: Agent outputs to validate
            evidence: Evidence collected during investigation
            tool_results: Results from tool executions

        Returns:
            HallucinationReport with validation results
        """
        logger.info("[HallucinationDetector] Starting hallucination detection")

        checks = []

        # Check 1: Validate numeric claims
        checks.extend(self._validate_numeric_claims(outputs, tool_results))

        # Check 2: Validate entity references
        checks.extend(self._validate_entity_references(outputs, evidence, tool_results))

        # Check 3: Validate policy citations
        checks.extend(self._validate_policy_citations(outputs))

        # Check 4: Detect unsupported language
        checks.extend(self._detect_unsupported_language(outputs))

        # Check 5: Validate risk calculations
        checks.extend(self._validate_risk_calculations(outputs, evidence))

        # Calculate metrics
        total_checks = len(checks)
        passed_checks = sum(1 for c in checks if c.passed)
        failed_checks = total_checks - passed_checks

        # Calculate hallucination score (higher = more likely hallucination)
        if total_checks > 0:
            # Weight by severity
            severity_weights = {"low": 0.1, "medium": 0.3, "high": 0.6, "critical": 1.0}
            weighted_failures = sum(
                severity_weights.get(c.severity, 0.5) for c in checks if not c.passed
            )
            hallucination_score = min(weighted_failures / total_checks, 1.0)
        else:
            hallucination_score = 0.0

        # Determine if safe
        critical_failures = [c for c in checks if not c.passed and c.severity == "critical"]
        high_failures = [c for c in checks if not c.passed and c.severity == "high"]
        is_safe = len(critical_failures) == 0 and len(high_failures) < 2

        # Generate recommendations
        recommendations = self._generate_recommendations(checks)

        report = HallucinationReport(
            total_checks=total_checks,
            passed_checks=passed_checks,
            failed_checks=failed_checks,
            hallucination_score=hallucination_score,
            checks=checks,
            is_safe=is_safe,
            recommendations=recommendations,
        )

        logger.info(
            f"[HallucinationDetector] Complete: "
            f"score={hallucination_score:.3f}, safe={is_safe}, "
            f"passed={passed_checks}/{total_checks}"
        )

        return report

    def _validate_numeric_claims(
        self,
        outputs: Dict[str, Any],
        tool_results: List[Dict[str, Any]],
    ) -> List[HallucinationCheck]:
        """Validate that numeric claims are supported by tool results."""
        checks = []

        # Extract all text from outputs
        text = self._extract_text_from_outputs(outputs)

        # Find all numeric claims
        numeric_claims = set()
        for pattern in self.compiled_numeric:
            numeric_claims.update(pattern.findall(text))

        # Validate each claim
        for claim in numeric_claims:
            # Search for claim in tool results
            claim_found = self._search_in_tool_results(claim, tool_results)

            if claim_found:
                checks.append(HallucinationCheck(
                    check_type="numeric_claim",
                    passed=True,
                    severity="low",
                    claim=claim,
                    evidence=f"Found in tool results: {claim_found}",
                    confidence=0.9,
                    message=f"Numeric claim '{claim}' verified in tool results",
                ))
            else:
                checks.append(HallucinationCheck(
                    check_type="numeric_claim",
                    passed=False,
                    severity="high",
                    claim=claim,
                    evidence=None,
                    confidence=0.8,
                    message=f"Numeric claim '{claim}' not found in tool results",
                ))

        return checks

    def _validate_entity_references(
        self,
        outputs: Dict[str, Any],
        evidence: List[Dict[str, Any]],
        tool_results: List[Dict[str, Any]],
    ) -> List[HallucinationCheck]:
        """Validate that entity references (IDs, amounts) are supported."""
        checks = []

        # Extract text
        text = self._extract_text_from_outputs(outputs)

        # Find entity references
        entities = set()
        for pattern in self.compiled_entity:
            entities.update(pattern.findall(text))

        # Validate each entity
        for entity in entities:
            # Search in evidence and tool results
            found_in_evidence = any(entity in str(e) for e in evidence)
            found_in_tools = self._search_in_tool_results(entity, tool_results)

            if found_in_evidence or found_in_tools:
                checks.append(HallucinationCheck(
                    check_type="entity_reference",
                    passed=True,
                    severity="low",
                    claim=entity,
                    evidence=f"Found in {'evidence' if found_in_evidence else 'tool results'}",
                    confidence=0.95,
                    message=f"Entity '{entity}' verified",
                ))
            else:
                checks.append(HallucinationCheck(
                    check_type="entity_reference",
                    passed=False,
                    severity="critical",
                    claim=entity,
                    evidence=None,
                    confidence=0.9,
                    message=f"Entity '{entity}' not found in evidence or tool results",
                ))

        return checks

    def _validate_policy_citations(self, outputs: Dict[str, Any]) -> List[HallucinationCheck]:
        """Validate that policy violations have citations."""
        checks = []

        violations = outputs.get("policy_violations", [])

        for violation in violations:
            citation = violation.get("policy_citation", "")
            violation_type = violation.get("violation_type", "Unknown")

            if citation and citation != "unknown" and len(citation) > 10:
                checks.append(HallucinationCheck(
                    check_type="policy_citation",
                    passed=True,
                    severity="low",
                    claim=violation_type,
                    evidence=citation,
                    confidence=0.9,
                    message=f"Violation '{violation_type}' has citation",
                ))
            else:
                checks.append(HallucinationCheck(
                    check_type="policy_citation",
                    passed=False,
                    severity="critical",
                    claim=violation_type,
                    evidence=citation,
                    confidence=0.95,
                    message=f"Violation '{violation_type}' missing proper citation",
                ))

        return checks

    def _detect_unsupported_language(self, outputs: Dict[str, Any]) -> List[HallucinationCheck]:
        """Detect language suggesting unsupported claims."""
        checks = []

        # Extract text
        text = self._extract_text_from_outputs(outputs)

        # Check for unsupported patterns
        for i, pattern in enumerate(self.compiled_unsupported):
            matches = list(pattern.finditer(text))

            for match in matches:
                # Get context around match
                start = max(0, match.start() - 50)
                end = min(len(text), match.end() + 50)
                context = text[start:end]

                checks.append(HallucinationCheck(
                    check_type="unsupported_language",
                    passed=False,
                    severity="medium",
                    claim=match.group(),
                    evidence=context,
                    confidence=0.7,
                    message=f"Speculative language detected: '{match.group()}'",
                ))

        return checks

    def _validate_risk_calculations(
        self,
        outputs: Dict[str, Any],
        evidence: List[Dict[str, Any]],
    ) -> List[HallucinationCheck]:
        """Validate that risk scores are reasonable given evidence."""
        checks = []

        risk_score = outputs.get("risk_score")
        risk_level = outputs.get("risk_level", "").lower()
        violations = outputs.get("policy_violations", [])
        patterns = outputs.get("suspicious_patterns", [])

        if risk_score is not None:
            # Check risk level matches score
            expected_levels = {
                "low": (0.0, 0.3),
                "medium": (0.3, 0.6),
                "high": (0.6, 0.85),
                "critical": (0.85, 1.0),
            }

            expected_range = expected_levels.get(risk_level)
            if expected_range:
                min_score, max_score = expected_range
                if min_score <= risk_score <= max_score:
                    checks.append(HallucinationCheck(
                        check_type="risk_calculation",
                        passed=True,
                        severity="low",
                        claim=f"Risk {risk_level} with score {risk_score:.2f}",
                        evidence=f"Score in expected range {min_score}-{max_score}",
                        confidence=0.9,
                        message="Risk level matches score",
                    ))
                else:
                    checks.append(HallucinationCheck(
                        check_type="risk_calculation",
                        passed=False,
                        severity="high",
                        claim=f"Risk {risk_level} with score {risk_score:.2f}",
                        evidence=f"Expected range {min_score}-{max_score}",
                        confidence=0.95,
                        message=f"Risk level '{risk_level}' inconsistent with score {risk_score:.2f}",
                    ))

            # Check risk score is reasonable given violations
            if len(violations) > 0 and risk_score < 0.3:
                checks.append(HallucinationCheck(
                    check_type="risk_calculation",
                    passed=False,
                    severity="high",
                    claim=f"{len(violations)} violations with low risk {risk_score:.2f}",
                    evidence=f"Violations: {violations}",
                    confidence=0.8,
                    message="Low risk score despite policy violations",
                ))

        return checks

    def _extract_text_from_outputs(self, outputs: Dict[str, Any]) -> str:
        """Extract all text from outputs for analysis."""
        text_parts = []

        # Add rationales
        if "triage_rationale" in outputs:
            text_parts.append(outputs["triage_rationale"])

        # Add violation descriptions
        for violation in outputs.get("policy_violations", []):
            if "description" in violation:
                text_parts.append(violation["description"])

        # Add pattern descriptions
        for pattern in outputs.get("suspicious_patterns", []):
            if "description" in pattern:
                text_parts.append(pattern["description"])

        # Add risk factors
        for factor in outputs.get("risk_factors", []):
            if "description" in factor:
                text_parts.append(factor["description"])

        # Add report conclusion
        final_report = outputs.get("final_report", {})
        if "conclusion" in final_report:
            text_parts.append(final_report["conclusion"])

        return " ".join(text_parts)

    def _search_in_tool_results(
        self,
        claim: str,
        tool_results: List[Dict[str, Any]],
    ) -> Optional[str]:
        """Search for claim in tool results."""
        for result in tool_results:
            result_str = str(result.get("result", ""))
            if claim in result_str:
                # Return snippet of context
                idx = result_str.find(claim)
                start = max(0, idx - 50)
                end = min(len(result_str), idx + len(claim) + 50)
                return result_str[start:end]
        return None

    def _generate_recommendations(
        self,
        checks: List[HallucinationCheck],
    ) -> List[str]:
        """Generate recommendations based on failed checks."""
        recommendations = []

        # Group failures by type
        failures_by_type = {}
        for check in checks:
            if not check.passed:
                check_type = check.check_type
                if check_type not in failures_by_type:
                    failures_by_type[check_type] = []
                failures_by_type[check_type].append(check)

        # Generate type-specific recommendations
        if "numeric_claim" in failures_by_type:
            count = len(failures_by_type["numeric_claim"])
            recommendations.append(
                f"Verify {count} numeric claim(s) against original data sources"
            )

        if "entity_reference" in failures_by_type:
            count = len(failures_by_type["entity_reference"])
            recommendations.append(
                f"Validate {count} entity reference(s) (IDs, amounts) with tool results"
            )

        if "policy_citation" in failures_by_type:
            count = len(failures_by_type["policy_citation"])
            recommendations.append(
                f"Add proper citations for {count} policy violation(s)"
            )

        if "unsupported_language" in failures_by_type:
            recommendations.append(
                "Replace speculative language with evidence-based statements"
            )

        if "risk_calculation" in failures_by_type:
            recommendations.append(
                "Recalculate risk score to match evidence and violations"
            )

        # Add general recommendation if many failures
        total_failures = sum(len(checks) for checks in failures_by_type.values())
        if total_failures > 5:
            recommendations.append(
                "Consider re-running investigation with more comprehensive evidence collection"
            )

        return recommendations
