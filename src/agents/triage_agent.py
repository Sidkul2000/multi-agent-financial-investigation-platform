"""
Triage Agent - First agent in investigation pipeline.

Determines if anomaly exists and assigns investigation priority.
"""

import json
import logging
from typing import List

from pydantic import BaseModel, Field

from src.tools import ToolRegistry
from src.tools.all_tools import *  # noqa: F403, F401

from .base_agent import BaseAgent
from .state import InvestigationState

logger = logging.getLogger(__name__)


class TriageOutput(BaseModel):
    """Structured output from Triage Agent."""

    anomaly_detected: bool = Field(..., description="Whether anomaly exists")
    investigation_level: str = Field(..., description="Priority: low, medium, high, critical")
    reasons: List[str] = Field(..., description="Specific reasons for decision")
    confidence: float = Field(..., description="Confidence score 0-1", ge=0.0, le=1.0)
    investigation_type: str = Field(..., description="Type: fraud, aml, kyc, other")


class TriageAgent(BaseAgent):
    """
    Triage Agent - Investigation gatekeeper.

    Analyzes transactions to determine:
    1. Is there an anomaly?
    2. What investigation priority?
    3. What type of investigation?
    """

    def __init__(self):
        """Initialize Triage Agent."""
        # Get required tools
        tools = [
            ToolRegistry.create_tool("get_account"),
            ToolRegistry.create_tool("get_account_transactions"),
            ToolRegistry.create_tool("get_account_statistics"),
            ToolRegistry.create_tool("get_fraud_transactions"),
        ]

        super().__init__(
            name="TriageAgent",
            description="Determines if anomaly exists and assigns investigation priority",
            tools=tools,
            temperature=0.0,  # Deterministic decisions
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        """Execute triage analysis."""
        logger.info(f"[TriageAgent] Starting triage for investigation {state['investigation_id']}")

        try:
            # Step 1: Gather account and transaction data
            account_data = self._execute_tool(
                "get_account",
                {"account_id": state["account_id"]}
            )

            transactions = self._execute_tool(
                "get_account_transactions",
                {
                    "account_id": state["account_id"],
                    "days": 90,
                    "limit": 100,
                }
            )

            statistics = self._execute_tool(
                "get_account_statistics",
                {
                    "account_id": state["account_id"],
                    "days": 90,
                }
            )

            # Step 2: Analyze with LLM
            triage_result = self._analyze_anomaly(
                state=state,
                account=account_data,
                transactions=transactions,
                statistics=statistics,
            )

            # Step 3: Update state
            updates = {
                "triage_decision": "investigate" if triage_result.anomaly_detected else "dismiss",
                "triage_priority": triage_result.investigation_level,
                "triage_rationale": "\n".join(triage_result.reasons),
                "investigation_type": triage_result.investigation_type,
                "status": "in_progress" if triage_result.anomaly_detected else "completed",
            }

            # Add evidence
            evidence = {
                "agent": self.name,
                "anomaly_detected": triage_result.anomaly_detected,
                "confidence": triage_result.confidence,
                "reasons": triage_result.reasons,
                "account_summary": {
                    "risk_profile": account_data.get("risk_profile"),
                    "account_type": account_data.get("account_type"),
                    "transaction_count": statistics.get("count", 0),
                    "average_amount": statistics.get("average", 0),
                },
            }

            new_state = self._update_state_with_execution(
                state, updates,
                summary=(
                    f"Decision: {updates['triage_decision'].upper()} | "
                    f"Priority: {updates['triage_priority'].upper()} | "
                    f"Type: {triage_result.investigation_type} | "
                    f"Confidence: {triage_result.confidence:.0%} | "
                    f"{triage_result.reasons[0] if triage_result.reasons else ''}"
                ),
            )
            new_state["evidence"].append(evidence)

            logger.info(
                f"[TriageAgent] Decision: {updates['triage_decision']}, "
                f"Priority: {updates['triage_priority']}, "
                f"Confidence: {triage_result.confidence}"
            )

            return new_state

        except Exception as e:
            logger.error(f"[TriageAgent] Error: {e}")
            return self._make_error_state(state, e, {
                "status": "failed",
                "error_message": f"Triage failed: {str(e)}",
            })

    def _analyze_anomaly(
        self,
        state: InvestigationState,
        account: dict,
        transactions: list,
        statistics: dict,
    ) -> TriageOutput:
        """
        Use LLM to analyze anomaly.

        Args:
            state: Investigation state
            account: Account data
            transactions: Recent transactions
            statistics: Transaction statistics

        Returns:
            TriageOutput with decision
        """
        # Build prompt
        prompt = f"""You are a financial fraud investigator performing triage on an account that has been flagged for review.
Your job is to assess objectively whether an anomaly truly exists — most routine reviews find no anomaly.

ACCOUNT INFORMATION:
- Account ID: {account.get('id')}
- Account Type: {account.get('account_type')}
- Risk Profile: {account.get('risk_profile')}
- Balance: ${account.get('balance', 0)}
- Account Age: {account.get('account_age_days', 0)} days

TRANSACTION STATISTICS (Last 90 days):
- Total Transactions: {statistics.get('count', 0)}
- Average Amount: ${statistics.get('average', 0):.2f}
- Min Amount: ${statistics.get('min', 0):.2f}
- Max Amount: ${statistics.get('max', 0):.2f}
- Std Deviation: ${statistics.get('std_dev', 0):.2f}

RECENT TRANSACTIONS (Last 90 days):
{self._format_transactions(transactions[:10])}

TRIGGER REASON:
{state['trigger_reason']}

TASK:
Analyze whether an anomaly exists that warrants investigation.

Consider:
1. Statistical anomalies (amounts outside normal range)
2. Pattern changes (frequency, merchant types)
3. Risk profile of account
4. Trigger reason context

RESPOND IN JSON FORMAT:
{{
    "anomaly_detected": true/false,
    "investigation_level": "low" | "medium" | "high" | "critical",
    "reasons": ["specific reason 1", "specific reason 2", ...],
    "confidence": 0.0-1.0,
    "investigation_type": "fraud" | "aml" | "kyc" | "other"
}}

REQUIREMENTS:
- Reasons must be SPECIFIC (reference transaction IDs, amounts, merchants)
- NO speculative language ("might", "possibly", "could be")
- Confidence >= 0.7 required to set anomaly_detected=true
- If the account shows normal patterns consistent with its risk profile, set anomaly_detected=false and investigation_level="low"
- Routine compliance reviews on clean accounts should result in anomaly_detected=false
- Investigation level based on severity and risk
"""

        # Call LLM
        response = self._call_llm([{"role": "user", "content": prompt}])

        # Parse JSON response
        try:
            # Extract JSON from response (handle markdown code blocks)
            json_str = response.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.startswith("```"):
                json_str = json_str[3:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            json_str = json_str.strip()

            result_dict = json.loads(json_str)
            return TriageOutput(**result_dict)
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            logger.error(f"Response was: {response}")
            raise ValueError(f"Invalid triage response format: {e}")

    def _format_transactions(self, transactions: list) -> str:
        """Format transactions for prompt."""
        if not transactions:
            return "No recent transactions"

        formatted = []
        for tx in transactions[:10]:  # Show max 10
            formatted.append(
                f"- {tx['id']}: ${tx['amount']} at {tx['merchant']} "
                f"({tx['merchant_category']}) on {tx['timestamp']} "
                f"{'[FRAUD]' if tx.get('is_fraud') else ''}"
            )

        return "\n".join(formatted)
