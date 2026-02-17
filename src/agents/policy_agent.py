"""
Policy Agent - Compliance checking agent with RAG integration.

Searches policy documents and identifies violations.
"""

import json
import logging
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from src.tools import ToolRegistry
from src.tools.all_tools import *  # noqa: F403, F401

from .base_agent import BaseAgent
from .state import InvestigationState

logger = logging.getLogger(__name__)


class PolicyViolation(BaseModel):
    """Policy violation identified."""

    policy_name: str = Field(..., description="Name of policy violated")
    section: str = Field(..., description="Policy section reference")
    violation_description: str = Field(..., description="Description of violation")
    severity: str = Field(..., description="Severity: low, medium, high, critical")
    citation: str = Field(..., description="Policy citation for evidence")
    confidence: float = Field(..., description="Confidence in violation 0-1", ge=0.0, le=1.0)


class PolicyOutput(BaseModel):
    """Structured output from Policy Agent."""

    violations_found: int = Field(..., description="Number of violations identified")
    violations: List[PolicyViolation] = Field(..., description="List of violations")
    compliance_status: str = Field(..., description="Overall: compliant, minor_issues, major_violations")
    policies_checked: List[str] = Field(..., description="Policies consulted")
    recommendation: str = Field(..., description="Compliance recommendation")


class PolicyAgent(BaseAgent):
    """
    Policy Agent - RAG-powered compliance checker.

    Uses semantic search over policy corpus to:
    1. Find relevant policies
    2. Identify violations
    3. Provide citations
    4. Assess compliance
    """

    def __init__(self):
        """Initialize Policy Agent."""
        # Get policy search tool
        tools = [
            ToolRegistry.create_tool("search_policy"),
        ]

        super().__init__(
            name="PolicyAgent",
            description="Checks compliance against policies using RAG",
            tools=tools,
            temperature=0.0,  # Deterministic compliance decisions
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        """Execute policy compliance check."""
        logger.info(f"[PolicyAgent] Starting compliance check for investigation {state['investigation_id']}")

        try:
            # Step 1: Generate policy queries based on evidence
            queries = self._generate_policy_queries(state)

            # Step 2: Search policy documents
            policy_results = []
            for query in queries:
                results = self._execute_tool(
                    "search_policy",
                    {"query": query, "k": 5, "score_threshold": 0.5}
                )
                policy_results.extend(results)

            # Step 3: Analyze compliance with LLM
            policy_output = self._analyze_compliance(state, policy_results)

            # Step 4: Update state
            new_state = self._update_state_with_execution(
                state, {},
                summary=f"Compliance: {policy_output.violations_found} violation(s) found, status={policy_output.compliance_status}",
            )

            # Record RAG retrieval: what policy docs the vector store returned
            new_state["rag_retrievals"].append({
                "agent": "PolicyAgent",
                "type": "vector_store",
                "label": f"Policy Documents (RAG) — {len(policy_results)} docs from {len(queries)} queries",
                "queries": queries,
                "items": [
                    {
                        "citation": r.get("citation", "Unknown policy"),
                        "relevance": round(float(r.get("score", 0.0)), 3),
                        "snippet": (r.get("text") or "")[:250],
                    }
                    for r in policy_results[:8]
                ],
            })

            # Add violations to accumulator — normalize to UI schema, deduplicate by (policy_name, section)
            seen_violations = set()
            for violation in policy_output.violations:
                key = (violation.policy_name, violation.section)
                if key in seen_violations:
                    continue
                seen_violations.add(key)
                new_state["policy_violations"].append({
                    "violation_type": f"{violation.policy_name} \u2014 {violation.section}",
                    "description": violation.violation_description,
                    "severity": violation.severity,
                    "policy_citation": violation.citation,
                    "confidence": violation.confidence,
                })

            # Add citations to accumulator
            for result in policy_results[:10]:  # Top 10 citations
                citation = {
                    "source": "policy_search",
                    "citation": result.get("citation"),
                    "text": result.get("text"),
                    "score": result.get("score"),
                    "relevance": "high" if result.get("score", 0) > 0.7 else "medium",
                }
                new_state["citations"].append(citation)

            # Add regulatory concerns
            if policy_output.violations_found > 0:
                concern = f"Found {policy_output.violations_found} policy violation(s): {policy_output.compliance_status}"
                new_state["regulatory_concerns"].append(concern)

            logger.info(
                f"[PolicyAgent] Found {policy_output.violations_found} violations, "
                f"status: {policy_output.compliance_status}"
            )

            return new_state

        except Exception as e:
            logger.error(f"[PolicyAgent] Error: {e}")
            return self._make_error_state(state, e)

    def _generate_policy_queries(self, state: InvestigationState) -> List[str]:
        """Generate policy search queries based on evidence."""
        queries = []

        # Query based on investigation type
        inv_type = state.get("investigation_type", "fraud")
        if inv_type == "fraud":
            queries.extend([
                "fraud detection and prevention requirements",
                "suspicious transaction reporting thresholds",
                "transaction monitoring requirements",
            ])
        elif inv_type == "aml":
            queries.extend([
                "anti-money laundering transaction limits",
                "suspicious activity reporting requirements SAR",
                "large transaction reporting thresholds",
            ])
        elif inv_type == "kyc":
            queries.extend([
                "know your customer identification requirements",
                "customer due diligence procedures",
                "enhanced due diligence triggers",
            ])

        # Query based on suspicious patterns
        patterns = state.get("suspicious_patterns", [])
        for pattern in patterns[:3]:  # Top 3 patterns
            pattern_type = pattern.get("pattern_type", "")
            if pattern_type == "high_fraud_rate":
                queries.append("fraud rate thresholds and investigation requirements")
            elif pattern_type == "large_transaction_spike":
                queries.append("large transaction reporting and documentation requirements")
            elif pattern_type == "high_risk_account":
                queries.append("high-risk account monitoring requirements")

        # Query based on account risk
        risk_profile = (state.get("account_profile") or {}).get("account", {}).get("risk_profile")
        if risk_profile == "high":
            queries.append("high-risk customer enhanced due diligence requirements")

        # Deduplicate and limit
        queries = list(set(queries))[:5]  # Max 5 queries

        return queries

    def _analyze_compliance(
        self,
        state: InvestigationState,
        policy_results: List[Dict[str, Any]],
    ) -> PolicyOutput:
        """Analyze compliance using LLM with policy context."""
        # Format policy results
        policies_context = self._format_policy_results(policy_results)

        prompt = f"""You are a compliance officer reviewing a financial investigation for policy violations.

INVESTIGATION CONTEXT:
- Investigation ID: {state['investigation_id']}
- Account ID: {state['account_id']}
- Investigation Type: {state.get('investigation_type')}
- Priority: {state.get('triage_priority')}

EVIDENCE SUMMARY:
- Suspicious Patterns: {len(state.get('suspicious_patterns', []))}
- Evidence Items: {len(state.get('evidence', []))}

SUSPICIOUS PATTERNS:
{json.dumps(state.get('suspicious_patterns', []), indent=2)[:1000]}

RELEVANT POLICIES:
{policies_context}

TASK:
Review the evidence against the policies and identify any violations.

For each violation, provide:
- Policy name and section
- Clear violation description
- Severity (low, medium, high, critical)
- Citation for evidence
- Confidence (0.0-1.0)

RESPOND IN JSON FORMAT:
{{
    "violations_found": <count>,
    "violations": [
        {{
            "policy_name": "Policy Name",
            "section": "Section X.Y",
            "violation_description": "Clear description of what was violated",
            "severity": "low|medium|high|critical",
            "citation": "Policy citation",
            "confidence": 0.0-1.0
        }}
    ],
    "compliance_status": "compliant|minor_issues|major_violations",
    "policies_checked": ["policy1", "policy2"],
    "recommendation": "Brief recommendation"
}}

IMPORTANT:
- Only report violations with confidence >= 0.7
- Be specific about what rule was violated
- Reference policy citations
- Consider severity based on impact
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
            return PolicyOutput(**result_dict)
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Return compliant by default if parsing fails
            return PolicyOutput(
                violations_found=0,
                violations=[],
                compliance_status="compliant",
                policies_checked=[],
                recommendation="Unable to complete compliance check",
            )

    def _format_policy_results(self, results: List[Dict[str, Any]]) -> str:
        """Format policy search results for prompt."""
        if not results:
            return "No relevant policies found."

        formatted = []
        for i, result in enumerate(results[:10], 1):  # Top 10
            formatted.append(
                f"[{i}] {result.get('citation')}\n"
                f"    Relevance: {result.get('score', 0):.2f}\n"
                f"    {result.get('text', '')[:200]}..."
            )

        return "\n\n".join(formatted)
