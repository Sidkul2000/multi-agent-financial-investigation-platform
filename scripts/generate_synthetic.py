"""
Synthetic Account Data Generation Script.

This script generates synthetic account data to match the transactions in the database.
It creates realistic account profiles with varying risk levels, balances, and account types.

Usage:
    python scripts/generate_synthetic.py
    python scripts/generate_synthetic.py --num-accounts 1000
    python scripts/generate_synthetic.py --seed 42
"""

import argparse
import random
import sys
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import List

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import settings
from src.data.database import SessionLocal
from src.data.models.account import Account
from src.data.repositories.account_repository import AccountRepository


# Synthetic data configuration
FIRST_NAMES = [
    "James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda",
    "William", "Barbara", "David", "Elizabeth", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Charles", "Karen", "Christopher", "Nancy", "Daniel", "Lisa",
    "Matthew", "Margaret", "Anthony", "Betty", "Mark", "Sandra", "Donald", "Ashley",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Thompson", "White",
    "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
]

ACCOUNT_TYPES = [
    "checking",
    "savings",
    "credit",
    "investment",
    "money_market",
]

# Risk profile distribution (low: 70%, medium: 25%, high: 5%)
RISK_PROFILES = ["low"] * 70 + ["medium"] * 25 + ["high"] * 5


def generate_account_name(index: int) -> str:
    """Generate a realistic account holder name."""
    first = random.choice(FIRST_NAMES)
    last = random.choice(LAST_NAMES)
    return f"{first} {last}"


def generate_balance(account_type: str, risk_profile: str) -> Decimal:
    """Generate a realistic balance based on account type and risk profile."""
    base_ranges = {
        "checking": (100, 15000),
        "savings": (500, 50000),
        "credit": (0, 25000),
        "investment": (1000, 100000),
        "money_market": (5000, 75000),
    }

    min_bal, max_bal = base_ranges.get(account_type, (100, 10000))

    # Adjust for risk profile
    if risk_profile == "high":
        # High-risk accounts tend to have lower balances or higher credit usage
        if account_type == "credit":
            balance = random.uniform(max_bal * 0.7, max_bal)
        else:
            balance = random.uniform(min_bal, max_bal * 0.4)
    elif risk_profile == "medium":
        balance = random.uniform(min_bal, max_bal * 0.7)
    else:  # low risk
        balance = random.uniform(min_bal * 1.5, max_bal)

    return Decimal(f"{balance:.2f}")


def generate_account_age() -> int:
    """Generate realistic account age in days (between 30 days and 10 years)."""
    return random.randint(30, 3650)


def generate_account_metadata(account_type: str, risk_profile: str) -> dict:
    """Generate metadata for an account."""
    metadata = {
        "kyc_verified": random.choice([True, True, True, False]),  # 75% verified
        "country": random.choice(["USA", "USA", "USA", "UK", "CA", "AU"]),  # Mostly USA
        "account_status": "active",
        "last_activity_days_ago": random.randint(0, 90),
    }

    # Add risk indicators for high-risk accounts
    if risk_profile == "high":
        metadata.update({
            "velocity_alerts": random.randint(1, 5),
            "suspicious_patterns": random.choice([True, False]),
            "large_transaction_count": random.randint(5, 15),
        })
    elif risk_profile == "medium":
        metadata.update({
            "velocity_alerts": random.randint(0, 2),
            "large_transaction_count": random.randint(1, 5),
        })

    return metadata


def generate_synthetic_accounts(num_accounts: int, seed: int = None) -> None:
    """
    Generate synthetic account data.

    Args:
        num_accounts: Number of accounts to generate
        seed: Random seed for reproducibility
    """
    if seed is not None:
        random.seed(seed)
        print(f"Using random seed: {seed}")

    print(f"Generating {num_accounts} synthetic accounts...")

    # Create database session
    db = SessionLocal()
    try:
        repo = AccountRepository(db)

        # Generate accounts in batches
        batch_size = 100
        batch: List[Account] = []
        total_created = 0

        risk_counts = {"low": 0, "medium": 0, "high": 0}

        for i in range(num_accounts):
            # Generate account ID (matching transaction ingestion format)
            account_id = f"ACC{i:04d}"

            # Generate account attributes
            name = generate_account_name(i)
            account_type = random.choice(ACCOUNT_TYPES)
            risk_profile = random.choice(RISK_PROFILES)
            balance = generate_balance(account_type, risk_profile)
            account_age_days = generate_account_age()
            account_metadata = generate_account_metadata(account_type, risk_profile)

            # Create account
            account = Account(
                id=account_id,
                name=name,
                account_type=account_type,
                balance=balance,
                risk_profile=risk_profile,
                account_age_days=account_age_days,
                account_metadata=account_metadata,
                created_at=datetime.utcnow() - timedelta(days=account_age_days),
                updated_at=datetime.utcnow(),
            )

            batch.append(account)
            total_created += 1
            risk_counts[risk_profile] += 1

            # Insert batch when full
            if len(batch) >= batch_size:
                repo.create_batch(batch)
                print(f"Created {total_created} accounts...")
                batch = []

        # Insert remaining batch
        if batch:
            repo.create_batch(batch)

        print("\nSynthetic account generation complete!")
        print(f"Total accounts created: {total_created}")
        print(f"Risk profile distribution:")
        for risk, count in risk_counts.items():
            percentage = (count / total_created) * 100
            print(f"  {risk.capitalize()}: {count} ({percentage:.1f}%)")

        # Show account type distribution
        type_counts = {}
        for account in db.query(Account).all():
            type_counts[account.account_type] = type_counts.get(account.account_type, 0) + 1

        print(f"\nAccount type distribution:")
        for acc_type, count in type_counts.items():
            percentage = (count / total_created) * 100
            print(f"  {acc_type.capitalize()}: {count} ({percentage:.1f}%)")

    except Exception as e:
        print(f"Error during account generation: {e}")
        db.rollback()
        raise
    finally:
        db.close()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Generate synthetic account data"
    )
    parser.add_argument(
        "--num-accounts",
        type=int,
        default=1000,
        help="Number of accounts to generate (default: 1000)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility (default: None)",
    )

    args = parser.parse_args()

    generate_synthetic_accounts(
        num_accounts=args.num_accounts,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
