"""
Multi-Agent Pipeline Test Script.

Tests the complete LangGraph investigation pipeline with all 6 agents.

Usage:
    python scripts/test_agents.py
"""

import json
import sys
import uuid
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agents import create_initial_state, run_investigation


def print_section(title: str):
    """Print formatted section header."""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def print_state_summary(state: dict):
    """Print investigation state summary."""
    print(f"\n[Investigation {state['investigation_id']}]")
    print(f"Status: {state.get('status', 'unknown')}")
    print(f"Account: {state['account_id']}")
    print(f"Trigger: {state['trigger_reason']}")


def print_triage_results(state: dict):
    """Print triage agent results."""
    print_section("TRIAGE RESULTS")
    print(f"Decision: {state.get('triage_decision', 'N/A')}")
    print(f"Priority: {state.get('triage_priority', 'N/A')}")
    print(f"Investigation Type: {state.get('investigation_type', 'N/A')}")
    print(f"Rationale: {state.get('triage_rationale', 'N/A')}")


def print_research_results(state: dict):
    """Print research agent results."""
    print_section("RESEARCH RESULTS")

    account_profile = state.get("account_profile", {})
    if account_profile:
        account = account_profile.get("account", {})
        print(f"Account Name: {account.get('name', 'N/A')}")
        print(f"Risk Profile: {account.get('risk_profile', 'N/A')}")
        print(f"KYC Status: {account.get('kyc_status', 'N/A')}")

    transaction_analysis = state.get("transaction_analysis", {})
    if transaction_analysis:
        print(f"\nTransactions Analyzed: {transaction_analysis.get('total_transactions', 0)}")
        print(f"Total Volume: ${transaction_analysis.get('total_volume', 0):,.2f}")
        print(f"Average Amount: ${transaction_analysis.get('average_amount', 0):,.2f}")
        print(f"Fraud Count: {transaction_analysis.get('fraud_count', 0)}")

    patterns = state.get("suspicious_patterns", [])
    print(f"\nSuspicious Patterns: {len(patterns)}")
    for i, pattern in enumerate(patterns[:3], 1):
        print(f"  [{i}] {pattern.get('pattern_type', 'Unknown')}: {pattern.get('description', 'N/A')[:80]}...")


def print_policy_results(state: dict):
    """Print policy agent results."""
    print_section("POLICY RESULTS")

    violations = state.get("policy_violations", [])
    print(f"Policy Violations: {len(violations)}")

    for i, violation in enumerate(violations[:5], 1):
        print(f"\n[{i}] {violation.get('violation_type', 'Unknown')}")
        print(f"    Severity: {violation.get('severity', 'N/A')}")
        print(f"    Description: {violation.get('description', 'N/A')[:100]}...")
        print(f"    Citation: {violation.get('policy_citation', 'N/A')}")

    citations = state.get("compliance_citations", [])
    print(f"\nTotal Citations: {len(citations)}")


def print_risk_results(state: dict):
    """Print risk agent results."""
    print_section("RISK ASSESSMENT")

    print(f"Overall Risk Score: {state.get('risk_score', 0.0):.3f}")
    print(f"Risk Level: {state.get('risk_level', 'N/A').upper()}")

    breakdown = state.get("risk_breakdown", {})
    if breakdown:
        print("\nRisk Breakdown by Category:")
        for category, score in breakdown.items():
            print(f"  - {category.capitalize()}: {score:.3f}")

    factors = state.get("risk_factors", [])
    print(f"\nRisk Factors: {len(factors)}")
    for i, factor in enumerate(factors[:5], 1):
        print(f"  [{i}] {factor.get('factor_name', 'Unknown')}: {factor.get('description', 'N/A')[:60]}...")


def print_guardrail_results(state: dict):
    """Print guardrail agent results."""
    print_section("GUARDRAIL VALIDATION")

    print(f"Guardrails Passed: {state.get('guardrail_passed', False)}")
    print(f"Confidence Score: {state.get('confidence_score', 0.0):.3f}")
    print(f"Evidence Quality: {state.get('evidence_quality', 'N/A')}")

    violations = state.get("guardrail_violations", [])
    if violations:
        print(f"\nValidation Issues: {len(violations)}")
        for i, violation in enumerate(violations[:3], 1):
            print(f"  [{i}] {violation.get('check_name', 'Unknown')}: {violation.get('message', 'N/A')}")


def print_report_results(state: dict):
    """Print report agent results."""
    print_section("FINAL REPORT")

    final_report = state.get("final_report", {})
    if not final_report:
        print("No report generated")
        return

    # Summary
    summary = final_report.get("summary", {})
    print(f"Investigation ID: {summary.get('investigation_id', 'N/A')}")
    print(f"Investigation Type: {summary.get('investigation_type', 'N/A')}")
    print(f"Date Initiated: {summary.get('date_initiated', 'N/A')}")

    # Risk
    risk = final_report.get("risk_assessment", {})
    print(f"\nRisk Level: {risk.get('risk_level', 'N/A').upper()}")
    print(f"Risk Score: {risk.get('overall_risk_score', 0.0):.3f}")

    # Recommendations
    recommendations = final_report.get("recommendations", [])
    print(f"\nRecommendations: {len(recommendations)}")
    for i, rec in enumerate(recommendations, 1):
        print(f"  [{i}] {rec}")

    # Next Steps
    next_steps = final_report.get("next_steps", [])
    print(f"\nNext Steps: {len(next_steps)}")
    for i, step in enumerate(next_steps, 1):
        print(f"  [{i}] {step}")

    # Conclusion
    conclusion = final_report.get("conclusion", "")
    if conclusion:
        print(f"\nConclusion:")
        print(f"  {conclusion}")


def print_execution_stats(state: dict):
    """Print execution statistics."""
    print_section("EXECUTION STATISTICS")

    agent_history = state.get("agent_history", [])
    print(f"Agents Executed: {len(agent_history)}")

    for entry in agent_history:
        print(f"  - {entry.get('agent', 'Unknown')}: {entry.get('action', 'N/A')}")

    errors = state.get("errors", [])
    if errors:
        print(f"\nErrors: {len(errors)}")
        for error in errors:
            print(f"  - [{error.get('agent', 'Unknown')}] {error.get('error', 'N/A')}")

    print(f"\nTotal Tokens: {state.get('total_tokens', 0):,}")
    print(f"Total Cost: ${state.get('total_cost', 0.0):.4f}")

    started_at = state.get("started_at")
    completed_at = state.get("completed_at")
    if started_at and completed_at:
        from datetime import datetime
        start = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        end = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
        duration = (end - start).total_seconds()
        print(f"Duration: {duration:.2f} seconds")


def test_high_risk_investigation():
    """Test high-risk fraud investigation."""
    print_section("TEST 1: High-Risk Fraud Investigation")

    investigation_id = f"INV-{uuid.uuid4().hex[:8]}"

    print(f"\nRunning investigation {investigation_id}...")
    print("Account: ACC0001 (existing high-risk account)")
    print("Trigger: Large transaction spike detected")

    # Run investigation
    final_state = run_investigation(
        investigation_id=investigation_id,
        account_id="ACC0001",
        transaction_ids=["TX001", "TX002", "TX003"],
        trigger_reason="Large transaction spike detected in 24h window exceeding normal baseline by 300%",
        with_checkpointer=False,  # In-memory for testing
    )

    # Print results
    print_state_summary(final_state)
    print_triage_results(final_state)
    print_research_results(final_state)
    print_policy_results(final_state)
    print_risk_results(final_state)
    print_guardrail_results(final_state)
    print_report_results(final_state)
    print_execution_stats(final_state)

    return final_state


def test_low_risk_investigation():
    """Test low-risk investigation (should be dismissed)."""
    print_section("TEST 2: Low-Risk Investigation (Expected Dismissal)")

    investigation_id = f"INV-{uuid.uuid4().hex[:8]}"

    print(f"\nRunning investigation {investigation_id}...")
    print("Account: ACC9999 (non-existent, low risk)")
    print("Trigger: Minor anomaly")

    # Run investigation
    final_state = run_investigation(
        investigation_id=investigation_id,
        account_id="ACC9999",
        transaction_ids=["TX999"],
        trigger_reason="Minor statistical anomaly, likely false positive",
        with_checkpointer=False,
    )

    # Print results
    print_state_summary(final_state)
    print_triage_results(final_state)
    print_report_results(final_state)
    print_execution_stats(final_state)

    return final_state


def save_investigation_trace(state: dict, filename: str):
    """Save investigation trace to file."""
    trace_path = Path(__file__).parent.parent / "data" / "traces" / filename

    # Create directory if it doesn't exist
    trace_path.parent.mkdir(parents=True, exist_ok=True)

    # Write trace
    with open(trace_path, "w") as f:
        json.dump(state, f, indent=2, default=str)

    print(f"\n[OK] Investigation trace saved to: {trace_path}")


def main():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("  MULTI-AGENT INVESTIGATION PIPELINE TESTS")
    print("=" * 80)
    print("\nThis test will run the complete 6-agent investigation pipeline:")
    print("  1. Triage Agent - Detect anomalies and prioritize")
    print("  2. Research Agent - Collect evidence using tools")
    print("  3. Policy Agent - Check compliance violations via RAG")
    print("  4. Risk Agent - Calculate risk scores")
    print("  5. Guardrail Agent - Validate evidence quality")
    print("  6. Report Agent - Generate final report")

    try:
        # Test 1: High-risk investigation
        state1 = test_high_risk_investigation()
        save_investigation_trace(state1, f"{state1['investigation_id']}_trace.json")

        # Test 2: Low-risk investigation
        state2 = test_low_risk_investigation()
        save_investigation_trace(state2, f"{state2['investigation_id']}_trace.json")

        # Summary
        print_section("TEST SUMMARY")
        print(f"\n[OK] Test 1 (High-Risk): {state1.get('status', 'unknown').upper()}")
        print(f"     Risk Level: {state1.get('risk_level', 'N/A')}")
        print(f"     Guardrails: {'PASSED' if state1.get('guardrail_passed') else 'FAILED'}")

        print(f"\n[OK] Test 2 (Low-Risk): {state2.get('status', 'unknown').upper()}")
        print(f"     Triage Decision: {state2.get('triage_decision', 'N/A')}")

        print("\n" + "=" * 80)
        print("[OK] All tests completed successfully!")
        print("=" * 80)

        sys.exit(0)

    except Exception as e:
        print(f"\n[FAIL] Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
