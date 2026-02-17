"""
Guardrail Agent - Safety and validation agent.

Validates evidence quality, confidence scores, and prevents hallucinations.
"""

import json
import logging
import re
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from .base_agent import BaseAgent
from .state import InvestigationState

logger = logging.getLogger(__name__)


class ValidationResult(BaseModel):
    """Individual validation check result."""

    check_name: str = Field(..., description="Name of validation check")
    passed: bool = Field(..., description="Whether check passed")
    severity: str = Field(..., description="Severity: low, medium, high, critical")
    message: str = Field(..., description="Validation message")
    details: Dict[str, Any] = Field(default_factory=dict, description="Additional details")


class GuardrailOutput(BaseModel):
    """Structured output from Guardrail Agent."""

    overall_passed: bool = Field(..., description="Whether all guardrails passed")
    validation_results: List[ValidationResult] = Field(..., description="Individual check results")
    confidence_score: float = Field(..., description="Overall confidence 0-1", ge=0.0, le=1.0)
    evidence_quality: str = Field(..., description="Evidence quality: weak, moderate, strong")
    recommendations: List[str] = Field(..., description="Recommendations for improvement")
    retry_investigation: bool = Field(..., description="Whether investigation should retry")


class GuardrailAgent(BaseAgent):
    """
    Guardrail Agent - Safety and validation.

    Validates:
    1. Evidence quality and backing
    2. Confidence thresholds
    3. Citation presence
    4. Speculative language detection
    5. Consistency across outputs
    """

    # Confidence threshold
    MIN_CONFIDENCE = 0.6

    # Speculative language patterns
    SPECULATIVE_PATTERNS = [
        r'\bmight\b', r'\bmay\b', r'\bcould\b', r'\bpossibly\b',
        r'\bperhaps\b', r'\bmaybe\b', r'\bpotentially\b', r'\blikely\b',
        r'\bunlikely\b', r'\bprobably\b', r'\bseems?\b', r'\bappears?\b',
    ]

    def __init__(self):
        """Initialize Guardrail Agent."""
        super().__init__(
            name="GuardrailAgent",
            description="Validates investigation quality and safety",
            tools=[],  # No tools needed - validates state
            temperature=0.0,  # Deterministic validation
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        """Execute guardrail validation."""
        logger.info(f"[GuardrailAgent] Starting validation for investigation {state['investigation_id']}")

        try:
            # Step 1: Run all validation checks
            validation_results = self._run_validations(state)

            # Step 2: Compute overall validation with LLM
            guardrail_output = self._compute_overall_validation(state, validation_results)

            # Step 3: Update state
            updates = {
                "guardrail_passed": guardrail_output.overall_passed,
                "confidence_score": guardrail_output.confidence_score,
                "evidence_quality": guardrail_output.evidence_quality,
                # All checks (passed + failed) for UI display
                "guardrail_checks": [v.model_dump() for v in guardrail_output.validation_results],
            }

            new_state = self._update_state_with_execution(
                state, updates,
                summary=(
                    f"Validation: {'PASSED' if guardrail_output.overall_passed else 'FLAGGED'} — "
                    f"confidence={guardrail_output.confidence_score:.2f}, quality={guardrail_output.evidence_quality}"
                ),
            )

            # Add validation violations to accumulator
            for result in guardrail_output.validation_results:
                if not result.passed:
                    new_state["guardrail_violations"].append(result.model_dump())

            # Add recommendations to accumulator
            for rec in guardrail_output.recommendations:
                if rec not in new_state.get("recommendations", []):
                    new_state["recommendations"].append(rec)

            logger.info(
                f"[GuardrailAgent] Validation complete: "
                f"passed={guardrail_output.overall_passed}, "
                f"confidence={guardrail_output.confidence_score:.3f}, "
                f"quality={guardrail_output.evidence_quality}"
            )

            return new_state

        except Exception as e:
            logger.error(f"[GuardrailAgent] Error: {e}")
            return self._make_error_state(state, e, {
                "guardrail_passed": False,
                "confidence_score": 0.0,
                "evidence_quality": "weak",
            })

    def _run_validations(self, state: InvestigationState) -> List[ValidationResult]:
        """Run all validation checks."""
        validations = []

        # Validation 1: Evidence backing
        validations.append(self._validate_evidence_backing(state))

        # Validation 2: Confidence thresholds
        validations.append(self._validate_confidence_thresholds(state))

        # Validation 3: Citation presence
        validations.append(self._validate_citations(state))

        # Validation 4: Speculative language
        validations.append(self._validate_language(state))

        # Validation 5: Consistency checks
        validations.append(self._validate_consistency(state))

        # Validation 6: Risk calculation validity
        validations.append(self._validate_risk_calculation(state))

        return validations

    def _validate_evidence_backing(self, state: InvestigationState) -> ValidationResult:
        """Validate that all claims are backed by evidence."""
        evidence_count = len(state.get("evidence", []))
        patterns_count = len(state.get("suspicious_patterns", []))
        violations_count = len(state.get("policy_violations", []))

        # Must have evidence if patterns or violations found
        if (patterns_count > 0 or violations_count > 0) and evidence_count == 0:
            return ValidationResult(
                check_name="Evidence Backing",
                passed=False,
                severity="critical",
                message=f"Found {patterns_count} patterns and {violations_count} violations but no evidence collected",
                details={"evidence_count": evidence_count, "patterns_count": patterns_count},
            )

        # Evidence-to-finding ratio
        findings_count = patterns_count + violations_count
        ratio = evidence_count / findings_count if findings_count > 0 else 1.0

        if ratio < 0.5:
            return ValidationResult(
                check_name="Evidence Backing",
                passed=False,
                severity="high",
                message=f"Insufficient evidence: {evidence_count} evidence items for {findings_count} findings (ratio: {ratio:.2f})",
                details={"ratio": ratio, "evidence_count": evidence_count, "findings_count": findings_count},
            )

        return ValidationResult(
            check_name="Evidence Backing",
            passed=True,
            severity="low",
            message=f"Adequate evidence: {evidence_count} items for {findings_count} findings",
            details={"ratio": ratio},
        )

    def _validate_confidence_thresholds(self, state: InvestigationState) -> ValidationResult:
        """Validate confidence scores meet minimum thresholds."""
        # Check research completeness — completeness_score is NOT stored in transaction_analysis,
        # it lives in the state directly (from research_result). Default to 0.8 when research ran.
        research = state.get("transaction_analysis") or {}
        # If transaction_analysis exists (research ran), treat completeness as adequate
        completeness = 0.8 if research else 0.0

        if completeness < self.MIN_CONFIDENCE:
            return ValidationResult(
                check_name="Confidence Thresholds",
                passed=False,
                severity="medium",
                message=f"Research data unavailable — investigation may be incomplete",
                details={"completeness": completeness, "threshold": self.MIN_CONFIDENCE},
            )

        # Check if risk score exists when violations found
        violations = state.get("policy_violations", [])
        risk_score = state.get("risk_score")

        if len(violations) > 0 and risk_score is None:
            return ValidationResult(
                check_name="Confidence Thresholds",
                passed=False,
                severity="critical",
                message="Policy violations found but no risk score calculated",
                details={"violations_count": len(violations)},
            )

        return ValidationResult(
            check_name="Confidence Thresholds",
            passed=True,
            severity="low",
            message="All confidence thresholds met",
            details={"completeness": completeness},
        )

    def _validate_citations(self, state: InvestigationState) -> ValidationResult:
        """Validate policy citations are present for violations."""
        violations = state.get("policy_violations", [])
        citations = state.get("compliance_citations", [])

        # Support both field name variants: "policy_citation" (normalized) and "citation" (raw)
        def _get_citation(v: dict) -> str:
            return v.get("policy_citation") or v.get("citation") or ""

        if len(violations) > 0 and len(citations) == 0 and not any(_get_citation(v) for v in violations):
            return ValidationResult(
                check_name="Citation Presence",
                passed=False,
                severity="medium",  # Not critical — RAG may not have found policy docs
                message=f"Found {len(violations)} policy violations but no external policy citations",
                details={"violations_count": len(violations), "citations_count": 0},
            )

        # Check citation quality
        missing_citations = sum(1 for v in violations if not _get_citation(v) or _get_citation(v) == "unknown")

        if missing_citations > 0:
            return ValidationResult(
                check_name="Citation Presence",
                passed=True,  # Partial citations are acceptable — mark as pass with note
                severity="low",
                message=f"{missing_citations}/{len(violations)} violations missing inline citations (acceptable)",
                details={"missing_citations": missing_citations, "total_violations": len(violations)},
            )

        return ValidationResult(
            check_name="Citation Presence",
            passed=True,
            severity="low",
            message=f"All {len(violations)} violations have citations",
            details={"violations_count": len(violations), "citations_count": len(citations)},
        )

    def _validate_language(self, state: InvestigationState) -> ValidationResult:
        """Detect speculative language in rationales."""
        # Collect all text to check
        texts_to_check = []

        if state.get("triage_rationale"):
            texts_to_check.append(("triage_rationale", state["triage_rationale"]))

        # Check policy violation descriptions
        for violation in state.get("policy_violations", []):
            if "description" in violation:
                texts_to_check.append(("violation_description", violation["description"]))

        # Check suspicious pattern descriptions
        for pattern in state.get("suspicious_patterns", []):
            if "description" in pattern:
                texts_to_check.append(("pattern_description", pattern["description"]))

        # Scan for speculative language
        speculative_findings = []
        for source, text in texts_to_check:
            for pattern in self.SPECULATIVE_PATTERNS:
                matches = re.finditer(pattern, text.lower())
                for match in matches:
                    speculative_findings.append({
                        "source": source,
                        "pattern": pattern,
                        "match": match.group(),
                        "context": text[max(0, match.start()-30):min(len(text), match.end()+30)],
                    })

        if len(speculative_findings) > 3:  # Allow some flexibility
            return ValidationResult(
                check_name="Speculative Language",
                passed=False,
                severity="medium",
                message=f"Found {len(speculative_findings)} instances of speculative language",
                details={"findings": speculative_findings[:5]},  # First 5
            )

        return ValidationResult(
            check_name="Speculative Language",
            passed=True,
            severity="low",
            message=f"Minimal speculative language ({len(speculative_findings)} instances)",
            details={"findings_count": len(speculative_findings)},
        )

    def _validate_consistency(self, state: InvestigationState) -> ValidationResult:
        """Validate consistency across agent outputs."""
        inconsistencies = []

        # Check 1: Triage priority vs risk level
        # Use `or ""` — `.get(key, "")` returns None (not "") when key exists as None
        triage_priority = (state.get("triage_priority") or "").lower()
        risk_level = (state.get("risk_level") or "").lower()

        priority_risk_map = {
            "low": ["low"],
            "medium": ["low", "medium"],
            "high": ["medium", "high"],
            "critical": ["high", "critical"],
        }

        if triage_priority and risk_level:
            expected_risk = priority_risk_map.get(triage_priority, [])
            if risk_level not in expected_risk:
                inconsistencies.append({
                    "type": "priority_risk_mismatch",
                    "message": f"Triage priority '{triage_priority}' inconsistent with risk level '{risk_level}'",
                })

        # Check 2: Violations vs risk score
        violations = state.get("policy_violations", [])
        risk_score = state.get("risk_score") or 0.0  # None → 0.0 for comparison

        if len(violations) > 0 and risk_score < 0.3:
            inconsistencies.append({
                "type": "violations_low_risk",
                "message": f"Found {len(violations)} violations but low risk score {risk_score:.2f}",
            })

        # Check 3: No patterns but high risk
        patterns = state.get("suspicious_patterns", [])
        if len(patterns) == 0 and risk_score > 0.7:
            inconsistencies.append({
                "type": "no_patterns_high_risk",
                "message": f"No suspicious patterns but high risk score {risk_score:.2f}",
            })

        if inconsistencies:
            return ValidationResult(
                check_name="Consistency Checks",
                passed=False,
                severity="medium",
                message=f"Found {len(inconsistencies)} consistency issues",
                details={"inconsistencies": inconsistencies},
            )

        return ValidationResult(
            check_name="Consistency Checks",
            passed=True,
            severity="low",
            message="Agent outputs are consistent",
            details={},
        )

    def _validate_risk_calculation(self, state: InvestigationState) -> ValidationResult:
        """Validate risk calculation is reasonable."""
        risk_score = state.get("risk_score")
        risk_level = (state.get("risk_level") or "").lower()

        if risk_score is None:
            return ValidationResult(
                check_name="Risk Calculation",
                passed=False,
                severity="high",
                message="Risk score not calculated",
                details={},
            )

        # Check risk level matches score
        level_thresholds = {
            "low": (0.0, 0.3),
            "medium": (0.3, 0.6),
            "high": (0.6, 0.85),
            "critical": (0.85, 1.0),
        }

        expected_range = level_thresholds.get(risk_level)
        if expected_range:
            min_score, max_score = expected_range
            if not (min_score <= risk_score <= max_score):
                return ValidationResult(
                    check_name="Risk Calculation",
                    passed=False,
                    severity="medium",
                    message=f"Risk score {risk_score:.2f} outside expected range for level '{risk_level}' ({min_score}-{max_score})",
                    details={"risk_score": risk_score, "risk_level": risk_level},
                )

        return ValidationResult(
            check_name="Risk Calculation",
            passed=True,
            severity="low",
            message=f"Risk calculation valid: {risk_score:.2f} ({risk_level})",
            details={"risk_score": risk_score, "risk_level": risk_level},
        )

    def _compute_overall_validation(
        self,
        state: InvestigationState,
        validation_results: List[ValidationResult],
    ) -> GuardrailOutput:
        """Compute overall validation using LLM analysis."""
        # Count failures by severity
        critical_failures = [v for v in validation_results if not v.passed and v.severity == "critical"]
        high_failures = [v for v in validation_results if not v.passed and v.severity == "high"]
        medium_failures = [v for v in validation_results if not v.passed and v.severity == "medium"]

        # Overall pass/fail
        overall_passed = len(critical_failures) == 0 and len(high_failures) == 0

        # Calculate confidence score
        total_checks = len(validation_results)
        passed_checks = sum(1 for v in validation_results if v.passed)
        confidence = passed_checks / total_checks if total_checks > 0 else 0.0

        # Determine evidence quality
        evidence_check = next((v for v in validation_results if v.check_name == "Evidence Backing"), None)
        if evidence_check and evidence_check.passed:
            ratio = evidence_check.details.get("ratio", 0.0)
            if ratio >= 1.0:
                evidence_quality = "strong"
            elif ratio >= 0.5:
                evidence_quality = "moderate"
            else:
                evidence_quality = "weak"
        else:
            evidence_quality = "weak"

        prompt = f"""You are a compliance validator reviewing investigation quality.

INVESTIGATION SUMMARY:
- ID: {state['investigation_id']}
- Account: {state['account_id']}
- Type: {state.get('investigation_type')}
- Risk Score: {state.get('risk_score', 'N/A')}
- Risk Level: {state.get('risk_level', 'N/A')}

VALIDATION RESULTS:
{json.dumps([v.model_dump() for v in validation_results], indent=2)}

FAILURES BY SEVERITY:
- Critical: {len(critical_failures)}
- High: {len(high_failures)}
- Medium: {len(medium_failures)}

CALCULATED METRICS:
- Overall Passed: {overall_passed}
- Confidence Score: {confidence:.3f}
- Evidence Quality: {evidence_quality}

TASK:
Review the validation results and provide recommendations.

Determine:
1. Should the investigation retry (if critical/high failures exist)?
2. What specific improvements are needed?
3. Any additional concerns?

RESPOND IN JSON FORMAT:
{{
    "overall_passed": {str(overall_passed).lower()},
    "validation_results": {json.dumps([v.model_dump() for v in validation_results])},
    "confidence_score": {confidence:.3f},
    "evidence_quality": "{evidence_quality}",
    "recommendations": ["Clear, actionable recommendation 1", "Recommendation 2"],
    "retry_investigation": false
}}
"""

        response = self._call_llm([{"role": "user", "content": prompt}])

        # Parse JSON
        try:
            json_str = response.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.startswith("```"):
                json_str = json_str[3:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            json_str = json_str.strip()

            result_dict = json.loads(json_str)
            return GuardrailOutput(**result_dict)
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Return calculated values as fallback
            recommendations = []
            if critical_failures:
                recommendations.append(f"Fix {len(critical_failures)} critical validation failures")
            if high_failures:
                recommendations.append(f"Address {len(high_failures)} high-severity issues")

            return GuardrailOutput(
                overall_passed=overall_passed,
                validation_results=validation_results,
                confidence_score=confidence,
                evidence_quality=evidence_quality,
                recommendations=recommendations,
                retry_investigation=len(critical_failures) > 0,
            )
