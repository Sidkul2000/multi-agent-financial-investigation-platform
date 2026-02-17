"""
Report Agent - Final report generation agent.

Synthesizes all investigation findings into a comprehensive audit report.
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from .base_agent import BaseAgent
from .state import InvestigationState

logger = logging.getLogger(__name__)


class InvestigationSummary(BaseModel):
    """Summary section of report."""

    investigation_id: str = Field(..., description="Investigation ID")
    account_id: str = Field(..., description="Account investigated")
    investigation_type: str = Field(..., description="Type of investigation")
    trigger_reason: str = Field(..., description="Why investigation triggered")
    investigation_level: str = Field(..., description="Investigation depth")
    date_initiated: str = Field(..., description="ISO timestamp")


class FindingsSection(BaseModel):
    """Findings section of report."""

    suspicious_patterns: List[Dict[str, Any]] = Field(..., description="Patterns identified")
    policy_violations: List[Dict[str, Any]] = Field(..., description="Violations found")
    compliance_citations: List[Dict[str, Any]] = Field(..., description="Policy citations")
    evidence_summary: str = Field(..., description="Evidence overview")
    key_findings: List[str] = Field(..., description="Top 3-5 key findings")


class RiskAssessment(BaseModel):
    """Risk assessment section."""

    overall_risk_score: float = Field(..., description="Risk score 0-1", ge=0.0, le=1.0)
    risk_level: str = Field(..., description="Risk level")
    risk_breakdown: Dict[str, float] = Field(..., description="Risk by category")
    risk_factors: List[Dict[str, Any]] = Field(..., description="Individual factors")
    risk_rationale: str = Field(..., description="Risk explanation")


class QualityMetrics(BaseModel):
    """Quality and confidence metrics."""

    confidence_score: float = Field(..., description="Confidence 0-1", ge=0.0, le=1.0)
    evidence_quality: str = Field(..., description="Evidence quality")
    guardrail_passed: bool = Field(..., description="Guardrails passed")
    validation_issues: List[str] = Field(..., description="Validation concerns")
    completeness_score: float = Field(..., description="Investigation completeness", ge=0.0, le=1.0)


class ReportOutput(BaseModel):
    """Complete investigation report."""

    summary: InvestigationSummary = Field(..., description="Investigation summary")
    findings: FindingsSection = Field(..., description="Findings section")
    risk_assessment: RiskAssessment = Field(..., description="Risk assessment")
    quality_metrics: QualityMetrics = Field(..., description="Quality metrics")
    recommendations: List[str] = Field(..., description="Action recommendations")
    next_steps: List[str] = Field(..., description="Suggested next steps")
    conclusion: str = Field(..., description="Final conclusion")


class ReportAgent(BaseAgent):
    """
    Report Agent - Final report generation.

    Synthesizes findings from all previous agents into a comprehensive,
    auditable investigation report suitable for compliance review.
    """

    def __init__(self):
        """Initialize Report Agent."""
        super().__init__(
            name="ReportAgent",
            description="Generates comprehensive investigation reports",
            tools=[],  # No tools needed - synthesizes state
            temperature=0.3,  # Some creativity for natural language
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        """Execute report generation."""
        logger.info(f"[ReportAgent] Generating report for investigation {state['investigation_id']}")

        try:
            # Step 1: Build report sections
            summary = self._build_summary(state)
            findings = self._build_findings(state)
            risk_assessment = self._build_risk_assessment(state)
            quality_metrics = self._build_quality_metrics(state)

            # Step 2: Generate recommendations and next steps with LLM
            report_output = self._generate_complete_report(
                state, summary, findings, risk_assessment, quality_metrics
            )

            # Step 3: Update state
            updates = {
                "final_report": report_output.model_dump(),
                "status": "completed",
                "completed_at": datetime.utcnow().isoformat(),
            }

            new_state = self._update_state_with_execution(
                state, updates,
                summary=(
                    f"Report complete — Risk: {risk_assessment.risk_level.upper()} ({risk_assessment.overall_risk_score:.2f}) | "
                    f"Guardrails: {'PASSED' if quality_metrics.guardrail_passed else 'FLAGGED'} | "
                    f"{len(report_output.recommendations)} recommendation(s) generated"
                ),
            )

            # Add recommendations and next steps to accumulators
            for rec in report_output.recommendations:
                if rec not in new_state.get("recommendations", []):
                    new_state["recommendations"].append(rec)

            for step in report_output.next_steps:
                if step not in new_state.get("next_steps", []):
                    new_state["next_steps"].append(step)

            logger.info(
                f"[ReportAgent] Report complete: "
                f"risk={report_output.risk_assessment.risk_level}, "
                f"confidence={report_output.quality_metrics.confidence_score:.3f}"
            )

            return new_state

        except Exception as e:
            logger.error(f"[ReportAgent] Error: {e}")
            return self._make_error_state(state, e, {
                "status": "failed",
                "error_message": str(e),
            })

    def _build_summary(self, state: InvestigationState) -> InvestigationSummary:
        """Build investigation summary section."""
        return InvestigationSummary(
            investigation_id=state["investigation_id"],
            account_id=state["account_id"],
            investigation_type=state.get("investigation_type") or "general",
            trigger_reason=state["trigger_reason"],
            investigation_level=state.get("triage_priority") or "standard",
            date_initiated=state.get("started_at") or datetime.utcnow().isoformat(),
        )

    def _build_findings(self, state: InvestigationState) -> FindingsSection:
        """Build findings section."""
        patterns = state.get("suspicious_patterns", [])
        violations = state.get("policy_violations", [])
        citations = state.get("compliance_citations", [])
        evidence = state.get("evidence", [])

        # Build evidence summary
        evidence_summary = f"Collected {len(evidence)} pieces of evidence across {len(patterns)} suspicious patterns and {len(violations)} policy violations."

        # Extract key findings (top 3-5)
        key_findings = []

        # Add top patterns
        for pattern in patterns[:3]:
            key_findings.append(
                f"{pattern.get('pattern_type', 'Unknown')}: {pattern.get('description', 'No description')}"
            )

        # Add critical violations
        critical_violations = [v for v in violations if v.get("severity") == "critical"]
        for violation in critical_violations[:2]:
            key_findings.append(
                f"CRITICAL: {violation.get('violation_type', 'Unknown')} - {violation.get('description', 'No description')}"
            )

        return FindingsSection(
            suspicious_patterns=patterns,
            policy_violations=violations,
            compliance_citations=citations,
            evidence_summary=evidence_summary,
            key_findings=key_findings,
        )

    def _build_risk_assessment(self, state: InvestigationState) -> RiskAssessment:
        """Build risk assessment section."""
        risk_factors = state.get("risk_factors", [])

        # Build risk rationale from factors
        if risk_factors:
            top_factors = sorted(
                risk_factors,
                key=lambda f: f.get("score", 0.0) * f.get("weight", 0.0),
                reverse=True
            )[:3]
            rationale_parts = [f"{f.get('factor_name')}: {f.get('description')}" for f in top_factors]
            risk_rationale = "; ".join(rationale_parts)
        else:
            risk_rationale = "Risk assessment based on investigation findings."

        # Use `or` fallback — `.get(key, default)` returns None (not default) when key
        # exists but is None (e.g. dismissed cases that never reached the Risk agent)
        return RiskAssessment(
            overall_risk_score=state.get("risk_score") if state.get("risk_score") is not None else 0.0,
            risk_level=state.get("risk_level") or "low",
            risk_breakdown=state.get("risk_breakdown") or {},
            risk_factors=risk_factors,
            risk_rationale=risk_rationale,
        )

    def _build_quality_metrics(self, state: InvestigationState) -> QualityMetrics:
        """Build quality metrics section."""
        guardrail_violations = state.get("guardrail_violations", [])
        validation_issues = [
            f"{v.get('check_name')}: {v.get('message')}"
            for v in guardrail_violations
        ]

        # Get completeness from research
        transaction_analysis = state.get("transaction_analysis", {})
        completeness = transaction_analysis.get("completeness_score", 0.0)

        # For dismissed cases (triage decided no anomaly), default to "clean" metrics
        # since guardrails/risk/research were intentionally skipped
        is_dismissed = (
            state.get("triage_decision") == "dismiss"
            or state.get("triage_priority") == "low"
        )

        return QualityMetrics(
            confidence_score=(
                state.get("confidence_score")
                if state.get("confidence_score") is not None
                else (0.95 if is_dismissed else 0.5)
            ),
            evidence_quality=state.get("evidence_quality") or ("strong" if is_dismissed else "moderate"),
            guardrail_passed=(
                state.get("guardrail_passed")
                if state.get("guardrail_passed") is not None
                else True  # guardrails weren't run = no issues detected
            ),
            validation_issues=validation_issues,
            completeness_score=completeness if completeness else (1.0 if is_dismissed else 0.5),
        )

    def _generate_complete_report(
        self,
        state: InvestigationState,
        summary: InvestigationSummary,
        findings: FindingsSection,
        risk_assessment: RiskAssessment,
        quality_metrics: QualityMetrics,
    ) -> ReportOutput:
        """Generate complete report with LLM."""
        prompt = f"""You are a compliance analyst generating a final investigation report.

INVESTIGATION SUMMARY:
{json.dumps(summary.model_dump(), indent=2)}

FINDINGS:
- Suspicious Patterns: {len(findings.suspicious_patterns)}
- Policy Violations: {len(findings.policy_violations)}
- Compliance Citations: {len(findings.compliance_citations)}

Key Findings:
{chr(10).join(f"- {finding}" for finding in findings.key_findings)}

RISK ASSESSMENT:
- Overall Risk Score: {risk_assessment.overall_risk_score:.3f}
- Risk Level: {risk_assessment.risk_level}
- Risk Rationale: {risk_assessment.risk_rationale}

QUALITY METRICS:
- Confidence Score: {quality_metrics.confidence_score:.3f}
- Evidence Quality: {quality_metrics.evidence_quality}
- Guardrails Passed: {quality_metrics.guardrail_passed}
- Completeness: {quality_metrics.completeness_score:.3f}
{f"- Validation Issues: {chr(10).join(quality_metrics.validation_issues)}" if quality_metrics.validation_issues else ""}

TASK:
Generate final investigation report with:

1. **Recommendations** (3-5 specific, actionable recommendations based on risk level):
   - For CRITICAL/HIGH risk: immediate actions (freeze account, escalate to compliance, file SAR)
   - For MEDIUM risk: monitoring and review actions
   - For LOW risk: baseline monitoring or dismiss

2. **Next Steps** (3-5 concrete next steps for compliance team):
   - Investigation follow-ups
   - Additional data collection
   - Stakeholder notifications
   - Documentation requirements

3. **Conclusion** (2-3 sentence executive summary):
   - Investigation outcome
   - Key risk determination
   - Overall recommendation

RESPOND IN JSON FORMAT:
{{
    "summary": {json.dumps(summary.model_dump())},
    "findings": {json.dumps(findings.model_dump())},
    "risk_assessment": {json.dumps(risk_assessment.model_dump())},
    "quality_metrics": {json.dumps(quality_metrics.model_dump())},
    "recommendations": [
        "Specific recommendation 1 based on findings",
        "Specific recommendation 2 based on risk level",
        "Specific recommendation 3 for compliance"
    ],
    "next_steps": [
        "Concrete next step 1 for investigation team",
        "Concrete next step 2 for compliance",
        "Concrete next step 3 for documentation"
    ],
    "conclusion": "2-3 sentence executive summary of investigation outcome and recommendation"
}}

IMPORTANT:
- Recommendations must be specific to THIS investigation's findings
- Do NOT use generic boilerplate recommendations
- Base recommendations on actual risk level and violations found
- Next steps should be concrete and actionable
- Conclusion should clearly state the investigation outcome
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
            return ReportOutput(**result_dict)
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Return fallback report
            recommendations = self._generate_fallback_recommendations(risk_assessment.risk_level)
            next_steps = self._generate_fallback_next_steps(risk_assessment.risk_level)
            conclusion = self._generate_fallback_conclusion(
                summary.investigation_id,
                risk_assessment.risk_level,
                len(findings.policy_violations),
            )

            return ReportOutput(
                summary=summary,
                findings=findings,
                risk_assessment=risk_assessment,
                quality_metrics=quality_metrics,
                recommendations=recommendations,
                next_steps=next_steps,
                conclusion=conclusion,
            )

    def _generate_fallback_recommendations(self, risk_level: str) -> List[str]:
        """Generate fallback recommendations based on risk level."""
        risk_level = risk_level.lower()

        if risk_level == "critical":
            return [
                "IMMEDIATE: Freeze account pending compliance review",
                "IMMEDIATE: Escalate to senior compliance officer",
                "IMMEDIATE: File Suspicious Activity Report (SAR) within 24 hours",
                "Conduct enhanced due diligence on account holder",
                "Review all related accounts for similar patterns",
            ]
        elif risk_level == "high":
            return [
                "Escalate to compliance team for secondary review",
                "Place account under enhanced monitoring",
                "Conduct transaction-level audit of flagged activity",
                "Prepare preliminary SAR documentation",
                "Review customer profile and update risk rating",
            ]
        elif risk_level == "medium":
            return [
                "Place account under standard monitoring for 30 days",
                "Document findings in compliance management system",
                "Schedule follow-up review in 30 days",
                "Update account risk profile based on findings",
            ]
        else:  # low
            return [
                "Document investigation findings for audit trail",
                "Maintain standard monitoring protocols",
                "No immediate action required",
            ]

    def _generate_fallback_next_steps(self, risk_level: str) -> List[str]:
        """Generate fallback next steps based on risk level."""
        risk_level = risk_level.lower()

        base_steps = [
            "Archive investigation report in compliance database",
            "Update account risk profile in CRM system",
            "Notify account manager of investigation outcome",
        ]

        if risk_level in ["critical", "high"]:
            base_steps.insert(0, "Prepare documentation for regulatory filing")
            base_steps.insert(0, "Obtain secondary compliance review approval")

        return base_steps

    def _generate_fallback_conclusion(
        self,
        investigation_id: str,
        risk_level: str,
        violations_count: int,
    ) -> str:
        """Generate fallback conclusion."""
        if risk_level.lower() in ["critical", "high"]:
            return (
                f"Investigation {investigation_id} identified {violations_count} policy violations "
                f"with {risk_level} risk level. Immediate compliance action required. "
                f"Account flagged for regulatory review and potential SAR filing."
            )
        elif risk_level.lower() == "medium":
            return (
                f"Investigation {investigation_id} found moderate risk indicators requiring "
                f"enhanced monitoring. Compliance team should review findings and determine "
                f"appropriate ongoing monitoring protocols."
            )
        else:
            return (
                f"Investigation {investigation_id} completed with low risk determination. "
                f"No immediate compliance action required. Standard monitoring protocols apply."
            )
