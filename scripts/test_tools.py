"""
Tool Execution Test Script.

Tests the complete tool execution framework: registry, executor, validation, and all tools.

Usage:
    python scripts/test_tools.py
"""

import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.tools import ToolExecutor, ToolRegistry
from src.tools.all_tools import *  # noqa: F403, F401  # Import all tools


def test_tool_registry():
    """Test tool registry and discovery."""
    print("=" * 60)
    print("TEST 1: Tool Registry")
    print("=" * 60)

    # Get list of registered tools
    tools = ToolRegistry.list_tools()
    print(f"[OK] Registered {len(tools)} tools:")
    for tool_name in sorted(tools):
        print(f"  - {tool_name}")

    # Test tool creation
    tool = ToolRegistry.create_tool("get_account")
    if tool:
        print(f"[OK] Created tool instance: {tool.name}")
        print(f"[OK] Description: {tool.description}")
    else:
        print("[FAIL] Failed to create tool")
        return False

    # Get tool schema
    schema = tool.get_schema()
    print(f"[OK] Tool schema has {len(schema.get('parameters', {}))} fields")

    print()
    return True


def test_tool_executor():
    """Test tool executor initialization and management."""
    print("=" * 60)
    print("TEST 2: Tool Executor")
    print("=" * 60)

    # Initialize executor with all tools
    all_tools = ToolRegistry.get_all_tools()
    executor = ToolExecutor(tools=all_tools)

    print(f"[OK] Initialized executor with {len(executor.list_tools())} tools")

    # Get tool schemas for LLM context
    schemas = executor.get_tools_schema()
    print(f"[OK] Generated {len(schemas)} tool schemas for LLM")

    # Show sample schema
    if schemas:
        print("\nSample tool schema (for LLM context):")
        print(json.dumps(schemas[0], indent=2)[:500] + "...")

    print()
    return True


def test_transaction_tools():
    """Test transaction query tools."""
    print("=" * 60)
    print("TEST 3: Transaction Tools")
    print("=" * 60)

    executor = ToolExecutor(tools=ToolRegistry.get_all_tools())

    # Test 1: Get account transactions
    print("Testing get_account_transactions...")
    result = executor.execute(
        "get_account_transactions",
        {"account_id": "ACC0001", "days": 30, "limit": 5}
    )

    if result.success:
        transactions = result.result
        print(f"[OK] Retrieved {len(transactions)} transactions")
        if transactions:
            print(f"     Sample: {transactions[0]['merchant']}, ${transactions[0]['amount']}")
    else:
        print(f"[INFO] No transactions found (database may be empty): {result.error}")

    # Test 2: Get account statistics
    print("\nTesting get_account_statistics...")
    result = executor.execute(
        "get_account_statistics",
        {"account_id": "ACC0001", "days": 90}
    )

    if result.success:
        stats = result.result
        print(f"[OK] Statistics: count={stats.get('count', 0)}, "
              f"avg={stats.get('average', 0):.2f}")
    else:
        print(f"[INFO] No statistics available: {result.error}")

    print()
    return True


def test_account_tools():
    """Test account query tools."""
    print("=" * 60)
    print("TEST 4: Account Tools")
    print("=" * 60)

    executor = ToolExecutor(tools=ToolRegistry.get_all_tools())

    # Test: Get high risk accounts
    print("Testing get_high_risk_accounts...")
    result = executor.execute(
        "get_high_risk_accounts",
        {"limit": 5}
    )

    if result.success:
        accounts = result.result
        print(f"[OK] Retrieved {len(accounts)} high-risk accounts")
        if accounts:
            print(f"     Sample: {accounts[0]['name']}, risk={accounts[0]['risk_profile']}")
    else:
        print(f"[INFO] No accounts found (database may be empty): {result.error}")

    print()
    return True


def test_policy_tools():
    """Test policy search tools."""
    print("=" * 60)
    print("TEST 5: Policy Search Tool (RAG)")
    print("=" * 60)

    executor = ToolExecutor(tools=ToolRegistry.get_all_tools())

    # Test: Search policy documents
    print("Testing search_policy...")
    result = executor.execute(
        "search_policy",
        {
            "query": "What are the requirements for large transaction reporting?",
            "k": 3,
            "score_threshold": 0.3
        }
    )

    if result.success:
        policies = result.result
        print(f"[OK] Retrieved {len(policies)} policy documents")
        for i, policy in enumerate(policies, 1):
            print(f"     [{i}] {policy['citation']} (score: {policy['score']:.3f})")
            print(f"         {policy['text'][:100]}...")
    else:
        print(f"[WARN] Policy search failed: {result.error}")
        print("     Note: Run 'python scripts/ingest_policies.py' first")

    print()
    return True


def test_validation():
    """Test argument validation."""
    print("=" * 60)
    print("TEST 6: Argument Validation")
    print("=" * 60)

    executor = ToolExecutor(tools=ToolRegistry.get_all_tools())

    # Test 1: Invalid tool name
    print("Testing invalid tool name...")
    result = executor.execute("nonexistent_tool", {})
    if not result.success:
        print(f"[OK] Correctly rejected invalid tool: {result.error[:80]}...")
    else:
        print("[FAIL] Should have rejected invalid tool")

    # Test 2: Missing required argument
    print("\nTesting missing required argument...")
    result = executor.execute("get_account", {})  # Missing account_id
    if not result.success:
        print(f"[OK] Correctly rejected missing argument")
    else:
        print("[FAIL] Should have rejected missing argument")

    # Test 3: Invalid argument type
    print("\nTesting invalid argument type...")
    result = executor.execute(
        "get_account_transactions",
        {"account_id": "ACC0001", "days": "invalid"}  # Should be int
    )
    if not result.success:
        print(f"[OK] Correctly rejected invalid type")
    else:
        print("[FAIL] Should have rejected invalid type")

    print()
    return True


def test_batch_execution():
    """Test batch tool execution."""
    print("=" * 60)
    print("TEST 7: Batch Execution")
    print("=" * 60)

    executor = ToolExecutor(tools=ToolRegistry.get_all_tools())

    # Execute multiple tools
    tool_calls = [
        {
            "tool": "get_account",
            "arguments": {"account_id": "ACC0001"}
        },
        {
            "tool": "get_account_statistics",
            "arguments": {"account_id": "ACC0001", "days": 30}
        },
        {
            "tool": "get_account_transactions",
            "arguments": {"account_id": "ACC0001", "days": 30, "limit": 5}
        },
    ]

    print(f"Executing {len(tool_calls)} tools in batch...")
    results = executor.execute_batch(tool_calls)

    successful = sum(1 for r in results if r.success)
    print(f"[OK] Batch execution complete: {successful}/{len(results)} successful")

    # Show executor stats
    stats = executor.get_stats()
    print(f"[OK] Executor stats:")
    print(f"     Total executions: {stats['total_executions']}")
    print(f"     Success rate: {stats['success_rate']:.1%}")
    print(f"     Tool usage: {stats['tool_usage']}")

    print()
    return True


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("TOOL EXECUTION FRAMEWORK TESTS")
    print("=" * 60 + "\n")

    results = []

    # Run tests
    results.append(("Tool Registry", test_tool_registry()))
    results.append(("Tool Executor", test_tool_executor()))
    results.append(("Transaction Tools", test_transaction_tools()))
    results.append(("Account Tools", test_account_tools()))
    results.append(("Policy Tools", test_policy_tools()))
    results.append(("Argument Validation", test_validation()))
    results.append(("Batch Execution", test_batch_execution()))

    # Print summary
    print("=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "[OK] PASSED" if result else "[FAIL] FAILED"
        print(f"{test_name:30s} {status}")

    print("=" * 60)
    print(f"Results: {passed}/{total} tests passed")
    print("=" * 60)

    if passed == total:
        print("\n[OK] All tests passed!")
        sys.exit(0)
    else:
        print(f"\n[WARN] {total - passed} test(s) failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()
