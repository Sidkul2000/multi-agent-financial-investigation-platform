"""
Database Connectivity Test Script.

This script tests database connectivity and validates that all models
and repositories are working correctly.

Usage:
    python scripts/test_db_connectivity.py
"""

import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.database import SessionLocal, check_db_health
from src.data.models import Account, Investigation, Transaction
from src.data.repositories import (
    AccountRepository,
    InvestigationRepository,
    TransactionRepository,
)


def test_database_connection():
    """Test basic database connectivity."""
    print("=" * 60)
    print("Testing Database Connection")
    print("=" * 60)

    try:
        is_healthy = check_db_health()
        if is_healthy:
            print("[OK] Database connection successful!")
            return True
        else:
            print("[FAIL] Database connection failed!")
            return False
    except Exception as e:
        print(f"[FAIL] Database connection error: {e}")
        return False


def test_transaction_model():
    """Test Transaction model and repository."""
    print("\n" + "=" * 60)
    print("Testing Transaction Model & Repository")
    print("=" * 60)

    db = SessionLocal()
    try:
        repo = TransactionRepository(db)

        # Create a test transaction
        transaction = Transaction(
            id=str(uuid4()),
            account_id="TEST_ACC_001",
            amount=Decimal("123.45"),
            merchant="Test Merchant",
            merchant_category="test",
            category="testing",
            timestamp=datetime.utcnow(),
            is_fraud=False,
            transaction_metadata={"test": "data"},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        # Test create
        created = repo.create(transaction)
        print(f"[OK] Created transaction: {created.id}")

        # Test find_by_id
        found = repo.find_by_id(created.id)
        if found and found.id == created.id:
            print(f"[OK] Found transaction by ID: {found.id}")
        else:
            print("[FAIL] Failed to find transaction by ID")
            return False

        # Test to_dict
        transaction_dict = found.to_dict()
        print(f"[OK] Transaction to_dict: {len(transaction_dict)} fields")

        # Test delete
        deleted = repo.delete(created.id)
        if deleted:
            print(f"[OK] Deleted transaction: {created.id}")
        else:
            print("[FAIL] Failed to delete transaction")
            return False

        return True

    except Exception as e:
        print(f"[FAIL] Transaction test error: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_account_model():
    """Test Account model and repository."""
    print("\n" + "=" * 60)
    print("Testing Account Model & Repository")
    print("=" * 60)

    db = SessionLocal()
    try:
        repo = AccountRepository(db)

        # Create a test account
        account = Account(
            id="TEST_ACC_002",
            name="Test Account Holder",
            account_type="checking",
            balance=Decimal("5000.00"),
            risk_profile="low",
            account_age_days=365,
            account_metadata={"test": "data"},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        # Test create
        created = repo.create(account)
        print(f"[OK] Created account: {created.id}")

        # Test find_by_id
        found = repo.find_by_id(created.id)
        if found and found.id == created.id:
            print(f"[OK] Found account by ID: {found.id}")
        else:
            print("[FAIL] Failed to find account by ID")
            return False

        # Test find_by_risk_profile
        high_risk = repo.find_by_risk_profile("low", limit=10)
        print(f"[OK] Found {len(high_risk)} low-risk accounts")

        # Test to_dict
        account_dict = found.to_dict()
        print(f"[OK] Account to_dict: {len(account_dict)} fields")

        # Test delete
        deleted = repo.delete(created.id)
        if deleted:
            print(f"[OK] Deleted account: {created.id}")
        else:
            print("[FAIL] Failed to delete account")
            return False

        return True

    except Exception as e:
        print(f"[FAIL] Account test error: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_investigation_model():
    """Test Investigation model and repository."""
    print("\n" + "=" * 60)
    print("Testing Investigation Model & Repository")
    print("=" * 60)

    db = SessionLocal()
    try:
        repo = InvestigationRepository(db)

        # Create a test investigation
        investigation = Investigation(
            id=str(uuid4()),
            account_id="TEST_ACC_003",
            transaction_ids=["tx1", "tx2", "tx3"],
            status="pending",
            triage_output={"anomaly_detected": True},
            evidence=[{"type": "suspicious_pattern", "details": "test"}],
            policy_violations=[],
            risk_score=0.75,
            guardrail_result=None,
            final_report=None,
            agent_history=[],
            tool_calls=[],
            llm_calls=[],
            total_tokens=0,
            total_cost=0.0,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        # Test create
        created = repo.create(investigation)
        print(f"[OK] Created investigation: {created.id}")

        # Test find_by_id
        found = repo.find_by_id(created.id)
        if found and found.id == created.id:
            print(f"[OK] Found investigation by ID: {found.id}")
        else:
            print("[FAIL] Failed to find investigation by ID")
            return False

        # Test find_by_status
        pending = repo.find_by_status("pending", limit=10)
        print(f"[OK] Found {len(pending)} pending investigations")

        # Test find_high_risk
        high_risk = repo.find_high_risk(risk_threshold=0.7, limit=10)
        print(f"[OK] Found {len(high_risk)} high-risk investigations (threshold=0.7)")

        # Test is_high_risk property
        if found.is_high_risk:
            print(f"[OK] Investigation marked as high-risk (score={found.risk_score})")

        # Test to_dict
        investigation_dict = found.to_dict()
        print(f"[OK] Investigation to_dict: {len(investigation_dict)} fields")

        # Test delete
        deleted = repo.delete(created.id)
        if deleted:
            print(f"[OK] Deleted investigation: {created.id}")
        else:
            print("[FAIL] Failed to delete investigation")
            return False

        return True

    except Exception as e:
        print(f"[FAIL] Investigation test error: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def test_repository_queries():
    """Test advanced repository queries."""
    print("\n" + "=" * 60)
    print("Testing Advanced Repository Queries")
    print("=" * 60)

    db = SessionLocal()
    try:
        # Test transaction repository
        tx_repo = TransactionRepository(db)
        tx_count = tx_repo.count()
        print(f"[OK] Total transactions in database: {tx_count}")

        # Test account repository
        acc_repo = AccountRepository(db)
        acc_count = acc_repo.count()
        print(f"[OK] Total accounts in database: {acc_count}")

        if acc_count > 0:
            risk_counts = acc_repo.count_by_risk_profile()
            print(f"[OK] Accounts by risk profile: {risk_counts}")

        # Test investigation repository
        inv_repo = InvestigationRepository(db)
        inv_count = inv_repo.count()
        print(f"[OK] Total investigations in database: {inv_count}")

        if inv_count > 0:
            stats = inv_repo.get_statistics(days=30)
            print(f"[OK] Investigation statistics (30 days): {stats}")

        return True

    except Exception as e:
        print(f"[FAIL] Query test error: {e}")
        return False
    finally:
        db.close()


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("DATABASE CONNECTIVITY & MODEL TESTS")
    print("=" * 60)

    results = []

    # Test database connection
    results.append(("Database Connection", test_database_connection()))

    # Only run model tests if database is connected
    if results[0][1]:
        results.append(("Transaction Model", test_transaction_model()))
        results.append(("Account Model", test_account_model()))
        results.append(("Investigation Model", test_investigation_model()))
        results.append(("Repository Queries", test_repository_queries()))

    # Print summary
    print("\n" + "=" * 60)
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
        print(f"\n[FAIL] {total - passed} test(s) failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()
