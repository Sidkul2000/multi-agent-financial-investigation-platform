"""
LangGraph state schema for investigation pipeline.

Uses TypedDict with operator.add for accumulator fields.
All agent outputs flow through this shared state.
"""

import operator
from typing import Annotated, Any, Dict, List, Optional

from typing_extensions import TypedDict


class InvestigationState(TypedDict):
    """
    Shared state for multi-agent investigation pipeline.

    Uses Annotated with operator.add for accumulator fields that
    aggregate results across agents.
    """

    # ========================================================================
    # Input Data
    # ========================================================================
    investigation_id: str  # Unique investigation ID
    account_id: str  # Account being investigated
    transaction_ids: List[str]  # Transaction IDs to investigate
    trigger_reason: str  # Why investigation was triggered

    # ========================================================================
    # Agent Outputs
    # ========================================================================

    # Triage Agent Output
    triage_decision: Optional[str]  # "investigate", "escalate", or "dismiss"
    triage_priority: Optional[str]  # "low", "medium", "high", "critical"
    triage_rationale: Optional[str]  # Why this decision was made
    investigation_type: Optional[str]  # Type of investigation (fraud, AML, etc.)

    # Research Agent Output
    account_profile: Optional[Dict[str, Any]]  # Account details and history
    transaction_analysis: Optional[Dict[str, Any]]  # Transaction patterns and anomalies
    historical_context: Optional[Dict[str, Any]]  # Historical baseline and trends
    suspicious_patterns: Annotated[List[Dict[str, Any]], operator.add]  # Patterns found

    # Policy Agent Output
    policy_violations: Annotated[List[Dict[str, Any]], operator.add]  # Violations found
    compliance_citations: Annotated[List[Dict[str, Any]], operator.add]  # Policy references
    regulatory_concerns: Annotated[List[str], operator.add]  # Regulatory issues

    # Risk Agent Output
    risk_score: Optional[float]  # Overall risk score (0-1)
    risk_factors: Annotated[List[Dict[str, Any]], operator.add]  # Individual risk factors
    risk_level: Optional[str]  # "low", "medium", "high", "critical"
    risk_breakdown: Optional[Dict[str, Any]]  # Detailed risk analysis

    # Guardrail Agent Output
    guardrail_passed: Optional[bool]  # Whether guardrails passed
    guardrail_violations: Annotated[List[Dict[str, Any]], operator.add]  # Failed checks
    guardrail_checks: Optional[List[Dict[str, Any]]]  # ALL check results (pass + fail)
    confidence_score: Optional[float]  # Confidence in conclusions (0-1)
    evidence_quality: Optional[str]  # "weak", "moderate", "strong"

    # Report Agent Output
    final_report: Optional[Dict[str, Any]]  # Complete investigation report
    recommendations: Annotated[List[str], operator.add]  # Action recommendations
    next_steps: Annotated[List[str], operator.add]  # Suggested next steps

    # ========================================================================
    # Execution Metadata
    # ========================================================================

    # Agent execution tracking
    agent_history: Annotated[List[Dict[str, Any]], operator.add]  # Agent execution log
    tool_calls: Annotated[List[Dict[str, Any]], operator.add]  # Tools executed
    llm_calls: Annotated[List[Dict[str, Any]], operator.add]  # LLM invocations
    errors: Annotated[List[Dict[str, Any]], operator.add]  # Errors encountered

    # Evidence and citations
    evidence: Annotated[List[Dict[str, Any]], operator.add]  # Evidence gathered
    citations: Annotated[List[Dict[str, Any]], operator.add]  # Policy citations

    # RAG / data retrieval audit trail (what each agent fetched)
    rag_retrievals: Annotated[List[Dict[str, Any]], operator.add]

    # Current execution state
    current_agent: Optional[str]  # Current agent executing
    status: str  # "pending", "in_progress", "completed", "failed"
    error_message: Optional[str]  # Error if failed

    # Timestamps
    started_at: Optional[str]  # ISO timestamp when investigation started
    completed_at: Optional[str]  # ISO timestamp when investigation completed

    # Costs and usage
    total_tokens: int  # Total tokens used
    total_cost: float  # Total cost in USD


def create_initial_state(
    investigation_id: str,
    account_id: str,
    transaction_ids: List[str],
    trigger_reason: str,
) -> InvestigationState:
    """
    Create initial investigation state.

    Args:
        investigation_id: Unique investigation ID
        account_id: Account to investigate
        transaction_ids: Transactions to investigate
        trigger_reason: Why investigation was triggered

    Returns:
        Initial InvestigationState
    """
    return InvestigationState(
        # Input data
        investigation_id=investigation_id,
        account_id=account_id,
        transaction_ids=transaction_ids,
        trigger_reason=trigger_reason,
        # Triage outputs
        triage_decision=None,
        triage_priority=None,
        triage_rationale=None,
        investigation_type=None,
        # Research outputs
        account_profile=None,
        transaction_analysis=None,
        historical_context=None,
        suspicious_patterns=[],
        # Policy outputs
        policy_violations=[],
        compliance_citations=[],
        regulatory_concerns=[],
        # Risk outputs
        risk_score=None,
        risk_factors=[],
        risk_level=None,
        risk_breakdown=None,
        # Guardrail outputs
        guardrail_passed=None,
        guardrail_violations=[],
        guardrail_checks=None,
        confidence_score=None,
        evidence_quality=None,
        # Report outputs
        final_report=None,
        recommendations=[],
        next_steps=[],
        # Metadata
        agent_history=[],
        tool_calls=[],
        llm_calls=[],
        errors=[],
        evidence=[],
        citations=[],
        rag_retrievals=[],
        current_agent=None,
        status="pending",
        error_message=None,
        started_at=None,
        completed_at=None,
        total_tokens=0,
        total_cost=0.0,
    )
