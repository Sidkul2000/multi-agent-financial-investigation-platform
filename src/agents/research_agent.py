"""
Research Agent - Evidence collection agent.

Gathers supporting evidence from multiple data sources.
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from src.tools import ToolRegistry
from src.tools.all_tools import *  # noqa: F403, F401

from .base_agent import BaseAgent
from .state import InvestigationState

logger = logging.getLogger(__name__)


class Evidence(BaseModel):
    """Evidence item collected during research."""

    source: str = Field(..., description="Source of evidence (tool name)")
    content: Dict[str, Any] = Field(..., description="Evidence content")
    timestamp: str = Field(..., description="ISO timestamp when collected")
    relevance_score: float = Field(..., description="Relevance to investigation 0-1", ge=0.0, le=1.0)


class ResearchOutput(BaseModel):
    """Structured output from Research Agent."""

    evidence_collected: int = Field(..., description="Number of evidence items collected")
    suspicious_patterns: List[Dict[str, Any]] = Field(..., description="Suspicious patterns identified")
    account_summary: Dict[str, Any] = Field(..., description="Account profile summary")
    transaction_summary: Dict[str, Any] = Field(..., description="Transaction analysis summary")
    completeness_score: float = Field(..., description="Evidence completeness 0-1", ge=0.0, le=1.0)


class ResearchAgent(BaseAgent):
    """
    Research Agent - Systematic evidence collector.

    Gathers facts and context to support or refute anomaly:
    1. Transaction details
    2. Account history
    3. Pattern analysis
    4. Statistical anomalies
    """

    def __init__(self):
        """Initialize Research Agent."""
        # Get all available tools for comprehensive research
        tools = [
            ToolRegistry.create_tool("get_transaction"),
            ToolRegistry.create_tool("get_account"),
            ToolRegistry.create_tool("get_account_transactions"),
            ToolRegistry.create_tool("get_fraud_transactions"),
            ToolRegistry.create_tool("get_merchant_transactions"),
            ToolRegistry.create_tool("get_account_statistics"),
        ]

        super().__init__(
            name="ResearchAgent",
            description="Collects comprehensive evidence from multiple data sources",
            tools=tools,
            temperature=0.0,  # Deterministic research
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        """Execute research and evidence collection."""
        logger.info(f"[ResearchAgent] Starting research for investigation {state['investigation_id']}")

        try:
            # Step 1: Gather comprehensive account data
            account_data = self._gather_account_data(state)

            # Step 2: Analyze transactions in detail
            transaction_analysis = self._analyze_transactions(state)

            # Step 3: Identify suspicious patterns
            patterns = self._identify_patterns(state, account_data, transaction_analysis)

            # Step 4: Collect evidence with LLM analysis
            research_result = self._analyze_evidence(
                state=state,
                account_data=account_data,
                transaction_analysis=transaction_analysis,
                patterns=patterns,
            )

            # Step 5: Update state
            updates = {
                "account_profile": account_data,
                "transaction_analysis": transaction_analysis,
                "historical_context": {
                    "baseline_established": True,
                    "time_period_days": 90,
                    "data_quality": "high",
                },
            }

            # Deduplicate suspicious patterns from both heuristic and LLM sources
            # Use pattern_type as key; keep highest severity per type, cap at 5
            all_patterns = patterns + research_result.suspicious_patterns
            seen: dict = {}
            for p in all_patterns:
                key = p.get("pattern_type", "unknown")
                existing_sev = seen[key].get("severity", 0) if key in seen else -1
                new_sev = p.get("severity", 0)
                # Normalize severity: string "high"/"medium" → float comparison
                if isinstance(existing_sev, str):
                    existing_sev = {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}.get(existing_sev, 0)
                if isinstance(new_sev, str):
                    new_sev = {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}.get(new_sev, 0)
                if key not in seen or new_sev > existing_sev:
                    seen[key] = p
            deduped_patterns = sorted(seen.values(), key=lambda x: (
                {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}.get(str(x.get("severity", 0)), 0)
                if isinstance(x.get("severity"), str) else float(x.get("severity", 0))
            ), reverse=True)[:5]

            new_state = self._update_state_with_execution(
                state, updates,
                summary=(
                    f"Evidence collected: {len(deduped_patterns)} patterns, "
                    f"{transaction_analysis.get('total_transactions', 0)} transactions, "
                    f"{transaction_analysis.get('fraud_count', 0)} flagged as fraud"
                ),
            )

            # Record what was retrieved from database tools
            account = account_data.get("account", {})
            amt = transaction_analysis.get("amount_range", {})
            new_state["rag_retrievals"].append({
                "agent": "ResearchAgent",
                "type": "database",
                "label": "Account & Transaction Data",
                "items": [
                    {
                        "source": "get_account",
                        "label": "Account Profile",
                        "summary": (
                            f"{account.get('account_holder_name', 'Unknown')} — "
                            f"{account.get('account_type', '?')} account, "
                            f"risk={account.get('risk_profile', '?')}, "
                            f"age={account.get('account_age_days', '?')} days"
                        ),
                    },
                    {
                        "source": "get_account_transactions",
                        "label": "Transaction History (30 days)",
                        "summary": (
                            f"{transaction_analysis.get('total_transactions', 0)} transactions, "
                            f"avg=${amt.get('avg', 0):.2f}, "
                            f"max=${amt.get('max', 0):.2f}, "
                            f"{transaction_analysis.get('unique_merchants', 0)} merchant categories"
                        ),
                    },
                    {
                        "source": "get_fraud_transactions",
                        "label": "Fraud Flag History (90 days)",
                        "summary": (
                            f"{transaction_analysis.get('fraud_count', 0)} transaction(s) flagged as fraud "
                            f"({transaction_analysis.get('fraud_count', 0) / max(transaction_analysis.get('total_transactions', 1), 1) * 100:.1f}% rate)"
                        ),
                    },
                    {
                        "source": "get_account_statistics",
                        "label": "Account Statistics",
                        "summary": (
                            f"account_count={account_data.get('transaction_count', 0)}, "
                            f"categories={transaction_analysis.get('top_categories', [])}"
                        ),
                    },
                ],
            })

            # Add deduplicated suspicious patterns to accumulator
            new_state["suspicious_patterns"].extend(deduped_patterns)

            # Add evidence to accumulator (use deduped patterns as evidence items)
            _sev_map = {"low": 0.25, "medium": 0.5, "high": 0.75, "critical": 1.0}
            for pattern in deduped_patterns:
                raw_sev = pattern.get("severity", 0.5)
                sev_score = _sev_map.get(str(raw_sev), raw_sev) if isinstance(raw_sev, str) else float(raw_sev)
                evidence = Evidence(
                    source=self.name,
                    content=pattern,
                    timestamp=datetime.utcnow().isoformat(),
                    relevance_score=min(max(sev_score, 0.0), 1.0),
                )
                new_state["evidence"].append(evidence.model_dump())

            logger.info(
                f"[ResearchAgent] Collected {research_result.evidence_collected} evidence items, "
                f"found {len(research_result.suspicious_patterns)} patterns"
            )

            return new_state

        except Exception as e:
            logger.error(f"[ResearchAgent] Error: {e}")
            return self._make_error_state(state, e)

    def _gather_account_data(self, state: InvestigationState) -> Dict[str, Any]:
        """Gather comprehensive account information."""
        account = self._execute_tool("get_account", {"account_id": state["account_id"]})

        # Get transaction history
        transactions = self._execute_tool(
            "get_account_transactions",
            {"account_id": state["account_id"], "days": 90, "limit": 200}
        )

        # Get statistics
        stats = self._execute_tool(
            "get_account_statistics",
            {"account_id": state["account_id"], "days": 90}
        )

        return {
            "account": account,
            "transaction_count": len(transactions),
            "statistics": stats,
            "risk_profile": account.get("risk_profile"),
            "account_type": account.get("account_type"),
            "account_age_days": account.get("account_age_days"),
        }

    def _analyze_transactions(self, state: InvestigationState) -> Dict[str, Any]:
        """Analyze transaction patterns."""
        # Get recent transactions
        recent_txs = self._execute_tool(
            "get_account_transactions",
            {"account_id": state["account_id"], "days": 30, "limit": 100}
        )

        # Get fraud transactions
        fraud_txs = self._execute_tool(
            "get_fraud_transactions",
            {"account_id": state["account_id"], "days": 90, "limit": 50}
        )

        # Calculate transaction patterns
        if recent_txs:
            amounts = [float(tx.get("amount", 0)) for tx in recent_txs]
            merchants = [tx.get("merchant_category") for tx in recent_txs]

            analysis = {
                "total_transactions": len(recent_txs),
                "fraud_count": len(fraud_txs),
                "amount_range": {
                    "min": min(amounts) if amounts else 0,
                    "max": max(amounts) if amounts else 0,
                    "avg": sum(amounts) / len(amounts) if amounts else 0,
                },
                "unique_merchants": len(set(merchants)),
                "top_categories": list(set(merchants))[:5],
            }
        else:
            analysis = {
                "total_transactions": 0,
                "fraud_count": 0,
                "amount_range": {"min": 0, "max": 0, "avg": 0},
                "unique_merchants": 0,
                "top_categories": [],
            }

        return analysis

    def _identify_patterns(
        self,
        state: InvestigationState,
        account_data: Dict,
        transaction_analysis: Dict,
    ) -> List[Dict[str, Any]]:
        """Identify suspicious patterns."""
        patterns = []

        # Pattern 1: High fraud rate
        fraud_rate = (
            transaction_analysis["fraud_count"] / transaction_analysis["total_transactions"]
            if transaction_analysis["total_transactions"] > 0
            else 0
        )

        if fraud_rate > 0.05:  # More than 5% fraud
            patterns.append({
                "pattern_type": "high_fraud_rate",
                "description": f"Fraud rate of {fraud_rate:.2%} exceeds 5% threshold",
                "severity": min(fraud_rate * 2, 1.0),
                "supporting_data": {
                    "fraud_count": transaction_analysis["fraud_count"],
                    "total_transactions": transaction_analysis["total_transactions"],
                },
            })

        # Pattern 2: High-risk account with unusual activity
        if account_data["risk_profile"] == "high":
            patterns.append({
                "pattern_type": "high_risk_account",
                "description": f"Account has high-risk profile",
                "severity": 0.7,
                "supporting_data": {
                    "risk_profile": account_data["risk_profile"],
                    "account_type": account_data["account_type"],
                },
            })

        # Pattern 3: Large transaction amounts
        stats = account_data.get("statistics", {})
        avg_amount = stats.get("average", 0)
        max_amount = transaction_analysis["amount_range"]["max"]

        if avg_amount > 0 and max_amount > avg_amount * 5:
            patterns.append({
                "pattern_type": "large_transaction_spike",
                "description": f"Maximum transaction ${max_amount:.2f} is {max_amount/avg_amount:.1f}x average ${avg_amount:.2f}",
                "severity": min((max_amount / avg_amount) / 10, 1.0),
                "supporting_data": {
                    "max_amount": max_amount,
                    "average_amount": avg_amount,
                    "multiplier": max_amount / avg_amount,
                },
            })

        return patterns

    def _analyze_evidence(
        self,
        state: InvestigationState,
        account_data: Dict,
        transaction_analysis: Dict,
        patterns: List[Dict],
    ) -> ResearchOutput:
        """Use LLM to analyze collected evidence."""
        prompt = f"""You are a financial investigator analyzing evidence for case {state['investigation_id']}.

ACCOUNT PROFILE:
{json.dumps(account_data, indent=2)}

TRANSACTION ANALYSIS:
{json.dumps(transaction_analysis, indent=2)}

SUSPICIOUS PATTERNS IDENTIFIED:
{json.dumps(patterns, indent=2)}

TRIAGE DECISION:
- Decision: {state.get('triage_decision')}
- Priority: {state.get('triage_priority')}
- Rationale: {state.get('triage_rationale')}

TASK:
Analyze the evidence and provide a research summary.

Assess:
1. Evidence completeness (do we have enough data?)
2. Pattern significance (are patterns truly suspicious?)
3. Account context (does account history support findings?)
4. Investigation readiness (ready for policy/risk analysis?)

RESPOND IN JSON FORMAT:
{{
    "evidence_collected": <count>,
    "suspicious_patterns": [
        {{
            "type": "pattern_type",
            "description": "clear description",
            "severity": 0.0-1.0,
            "confidence": 0.0-1.0
        }}
    ],
    "account_summary": {{
        "risk_assessment": "low|medium|high",
        "behavioral_baseline": "description",
        "notable_characteristics": ["char1", "char2"]
    }},
    "transaction_summary": {{
        "pattern_assessment": "description",
        "anomaly_strength": "weak|moderate|strong",
        "key_findings": ["finding1", "finding2"]
    }},
    "completeness_score": 0.0-1.0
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
            return ResearchOutput(**result_dict)
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Return default output
            return ResearchOutput(
                evidence_collected=len(patterns),
                suspicious_patterns=patterns,
                account_summary={"risk_assessment": "unknown"},
                transaction_summary={"pattern_assessment": "unknown"},
                completeness_score=0.5,
            )
