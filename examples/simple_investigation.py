"""
Simple Investigation Example.

Demonstrates how to use the multi-agent investigation system.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agents import run_investigation


def main():
    """Run a simple investigation."""
    print("Running Financial Investigation...")
    print("-" * 60)

    # Define investigation parameters
    investigation_id = "INV-EXAMPLE-001"
    account_id = "ACC0001"
    transaction_ids = ["TX001", "TX002", "TX003"]
    trigger_reason = "Large transaction spike detected"

    print(f"Investigation ID: {investigation_id}")
    print(f"Account: {account_id}")
    print(f"Trigger: {trigger_reason}")
    print("\nExecuting 6-agent pipeline...")
    print("  1. Triage → Assess anomaly")
    print("  2. Research → Collect evidence")
    print("  3. Policy → Check compliance")
    print("  4. Risk → Calculate scores")
    print("  5. Guardrail → Validate quality")
    print("  6. Report → Generate findings")
    print()

    # Run investigation
    final_state = run_investigation(
        investigation_id=investigation_id,
        account_id=account_id,
        transaction_ids=transaction_ids,
        trigger_reason=trigger_reason,
        with_checkpointer=False,  # Set to True for PostgreSQL persistence
    )

    # Print results
    print("\n" + "=" * 60)
    print("INVESTIGATION RESULTS")
    print("=" * 60)

    print(f"\nStatus: {final_state.get('status', 'unknown').upper()}")
    print(f"Risk Level: {final_state.get('risk_level', 'N/A').upper()}")
    print(f"Risk Score: {final_state.get('risk_score', 0.0):.3f}")
    print(f"Confidence: {final_state.get('confidence_score', 0.0):.3f}")

    # Violations
    violations = final_state.get("policy_violations", [])
    print(f"\nPolicy Violations: {len(violations)}")
    for i, violation in enumerate(violations[:3], 1):
        print(f"  [{i}] {violation.get('violation_type', 'Unknown')}: {violation.get('severity', 'N/A')}")

    # Patterns
    patterns = final_state.get("suspicious_patterns", [])
    print(f"\nSuspicious Patterns: {len(patterns)}")
    for i, pattern in enumerate(patterns[:3], 1):
        print(f"  [{i}] {pattern.get('pattern_type', 'Unknown')}")

    # Recommendations
    final_report = final_state.get("final_report", {})
    if final_report:
        recommendations = final_report.get("recommendations", [])
        print(f"\nRecommendations: {len(recommendations)}")
        for i, rec in enumerate(recommendations, 1):
            print(f"  [{i}] {rec}")

        # Conclusion
        conclusion = final_report.get("conclusion", "")
        if conclusion:
            print(f"\nConclusion:")
            print(f"  {conclusion}")

    print("\n" + "=" * 60)
    print("Investigation Complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
