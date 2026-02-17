"""
Risk Agent - Risk scoring and assessment agent.

Calculates comprehensive risk scores based on evidence and violations.
"""

import json
import logging
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from .base_agent import BaseAgent
from .state import InvestigationState

logger = logging.getLogger(__name__)


class RiskFactor(BaseModel):
    """Individual risk factor."""

    factor_name: str = Field(..., description="Name of risk factor")
    category: str = Field(..., description="Category: transaction, account, compliance, behavioral")
    score: float = Field(..., description="Risk contribution 0-1", ge=0.0, le=1.0)
    weight: float = Field(..., description="Weight of this factor", ge=0.0, le=1.0)
    description: str = Field(..., description="Description of risk")


class RiskOutput(BaseModel):
    """Structured output from Risk Agent."""

    overall_risk_score: float = Field(..., description="Overall risk 0-1", ge=0.0, le=1.0)
    risk_level: str = Field(..., description="Level: low, medium, high, critical")
    risk_factors: List[RiskFactor] = Field(..., description="Individual risk factors")
    risk_breakdown: Dict[str, float] = Field(..., description="Risk by category")
    confidence: float = Field(..., description="Confidence in assessment 0-1", ge=0.0, le=1.0)
    rationale: str = Field(..., description="Risk assessment rationale")


class RiskAgent(BaseAgent):
    """
    Risk Agent - Comprehensive risk scorer.

    Calculates risk based on:
    1. Suspicious patterns
    2. Policy violations
    3. Account characteristics
    4. Transaction behavior
    5. Evidence strength
    """

    def __init__(self):
        """Initialize Risk Agent."""
        super().__init__(
            name="RiskAgent",
            description="Calculates comprehensive risk scores",
            tools=[],  # No tools needed - uses state data
            temperature=0.0,  # Deterministic scoring
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        """Execute risk assessment."""
        logger.info(f"[RiskAgent] Starting risk assessment for investigation {state['investigation_id']}")

        try:
            # Step 1: Calculate individual risk factors
            risk_factors = self._calculate_risk_factors(state)

            # Step 2: Compute overall risk with LLM
            risk_output = self._compute_overall_risk(state, risk_factors)

            # Step 3: Update state
            updates = {
                "risk_score": risk_output.overall_risk_score,
                "risk_level": risk_output.risk_level,
                "risk_breakdown": risk_output.risk_breakdown,
            }

            new_state = self._update_state_with_execution(
                state, updates,
                summary=(
                    f"Risk: {risk_output.risk_level.upper()} ({risk_output.overall_risk_score:.2f}) | "
                    f"Confidence: {risk_output.confidence:.0%} | "
                    f"{risk_output.rationale[:100]}"
                ),
            )

            # Add risk factors to accumulator
            for factor in risk_output.risk_factors:
                new_state["risk_factors"].append(factor.model_dump())

            logger.info(
                f"[RiskAgent] Risk score: {risk_output.overall_risk_score:.3f}, "
                f"level: {risk_output.risk_level}"
            )

            return new_state

        except Exception as e:
            logger.error(f"[RiskAgent] Error: {e}")
            error_state = state.copy()
            error_state["errors"].append({
                "agent": self.name,
                "error": str(e),
                "type": type(e).__name__,
            })
            return error_state

    def _calculate_risk_factors(self, state: InvestigationState) -> List[RiskFactor]:
        """Calculate individual risk factors from state."""
        factors = []

        # Factor 1: Suspicious patterns
        patterns = state.get("suspicious_patterns", [])
        if patterns:
            avg_severity = sum(p.get("severity", 0.5) for p in patterns) / len(patterns)
            factors.append(RiskFactor(
                factor_name="Suspicious Patterns",
                category="behavioral",
                score=min(avg_severity * 1.2, 1.0),
                weight=0.25,
                description=f"Found {len(patterns)} suspicious patterns with average severity {avg_severity:.2f}",
            ))

        # Factor 2: Policy violations
        violations = state.get("policy_violations", [])
        if violations:
            # Calculate severity score
            severity_map = {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}
            avg_violation_severity = sum(
                severity_map.get(v.get("severity", "low"), 0.25) for v in violations
            ) / len(violations)

            factors.append(RiskFactor(
                factor_name="Policy Violations",
                category="compliance",
                score=min(avg_violation_severity * 1.3, 1.0),
                weight=0.30,
                description=f"Found {len(violations)} policy violations with average severity {avg_violation_severity:.2f}",
            ))

        # Factor 3: Account risk profile
        account_profile = state.get("account_profile") or {}
        account = account_profile.get("account", {}) or {}
        risk_profile = account.get("risk_profile", "low")

        risk_profile_map = {"low": 0.2, "medium": 0.5, "high": 0.8}
        factors.append(RiskFactor(
            factor_name="Account Risk Profile",
            category="account",
            score=risk_profile_map.get(risk_profile, 0.5),
            weight=0.15,
            description=f"Account has {risk_profile} risk profile",
        ))

        # Factor 4: Fraud history
        transaction_analysis = state.get("transaction_analysis") or {}
        fraud_count = transaction_analysis.get("fraud_count", 0)
        total_txs = transaction_analysis.get("total_transactions", 1)
        fraud_rate = fraud_count / total_txs if total_txs > 0 else 0

        if fraud_rate > 0:
            factors.append(RiskFactor(
                factor_name="Historical Fraud Rate",
                category="transaction",
                score=min(fraud_rate * 10, 1.0),  # Scale up fraud rate
                weight=0.20,
                description=f"Account has {fraud_rate:.2%} fraud rate ({fraud_count}/{total_txs})",
            ))

        # Factor 5: Investigation priority
        priority = state.get("triage_priority", "low")
        priority_map = {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}
        factors.append(RiskFactor(
            factor_name="Investigation Priority",
            category="behavioral",
            score=priority_map.get(priority, 0.5),
            weight=0.10,
            description=f"Triage assigned {priority} priority",
        ))

        return factors

    def _compute_overall_risk(
        self,
        state: InvestigationState,
        risk_factors: List[RiskFactor],
    ) -> RiskOutput:
        """Compute overall risk score using LLM analysis."""
        # Calculate weighted score
        if risk_factors:
            weighted_score = sum(f.score * f.weight for f in risk_factors)
            # Normalize by total weight
            total_weight = sum(f.weight for f in risk_factors)
            overall_score = weighted_score / total_weight if total_weight > 0 else 0.5
        else:
            overall_score = 0.5

        # Calculate breakdown by category
        breakdown = {}
        for factor in risk_factors:
            category = factor.category
            if category not in breakdown:
                breakdown[category] = []
            breakdown[category].append(factor.score)

        # Average by category
        risk_breakdown = {
            category: sum(scores) / len(scores)
            for category, scores in breakdown.items()
        }

        prompt = f"""You are a risk analyst assessing the overall risk for investigation {state['investigation_id']}.

CALCULATED RISK FACTORS:
{json.dumps([f.model_dump() for f in risk_factors], indent=2)}

CALCULATED OVERALL SCORE: {overall_score:.3f}

RISK BREAKDOWN BY CATEGORY:
{json.dumps(risk_breakdown, indent=2)}

INVESTIGATION CONTEXT:
- Suspicious Patterns: {len(state.get('suspicious_patterns', []))}
- Policy Violations: {len(state.get('policy_violations', []))}
- Evidence Items: {len(state.get('evidence', []))}
- Investigation Type: {state.get('investigation_type')}

TASK:
Review the risk factors and provide final risk assessment.

Determine:
1. Overall risk level (low: <0.3, medium: 0.3-0.6, high: 0.6-0.85, critical: >0.85)
2. Confidence in the assessment
3. Clear rationale for the risk score

RESPOND IN JSON FORMAT:
{{
    "overall_risk_score": 0.0-1.0,
    "risk_level": "low|medium|high|critical",
    "risk_factors": {json.dumps([f.model_dump() for f in risk_factors])},
    "risk_breakdown": {json.dumps(risk_breakdown)},
    "confidence": 0.0-1.0,
    "rationale": "Clear explanation of risk assessment"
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
            return RiskOutput(**result_dict)
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Return calculated score as fallback
            risk_level_map = [
                (0.3, "low"),
                (0.6, "medium"),
                (0.85, "high"),
                (1.0, "critical"),
            ]
            risk_level = next((level for threshold, level in risk_level_map if overall_score < threshold), "critical")

            return RiskOutput(
                overall_risk_score=overall_score,
                risk_level=risk_level,
                risk_factors=risk_factors,
                risk_breakdown=risk_breakdown,
                confidence=0.7,
                rationale="Risk calculated from individual factors",
            )
