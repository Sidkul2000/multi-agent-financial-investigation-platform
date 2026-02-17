"""
Initialize SQLite database with tables and seed fraud scenario data.

Run once before starting the API:
    poetry run python init_database.py
"""

import sys
import logging
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def init_database():
    logger.info("=" * 50)
    logger.info("Initializing database...")
    logger.info("=" * 50)

    # ---- imports -------------------------------------------------------
    try:
        from src.data.database import engine, SessionLocal, init_db, DATABASE_URL
        from src.data.models.account import Account
        from src.data.models.transaction import Transaction
    except Exception as e:
        logger.error(f"Import failed: {e}")
        logger.error("Run: poetry install")
        sys.exit(1)

    logger.info(f"Database: {DATABASE_URL}")

    # ---- create tables -------------------------------------------------
    init_db()
    logger.info("✓ Tables ready")

    # ---- seed data -----------------------------------------------------
    db = SessionLocal()
    try:
        if db.query(Account).count() > 0:
            logger.info(f"✓ Already seeded ({db.query(Account).count()} accounts). Done.")
            return

        logger.info("Seeding fraud scenario data...")

        accounts = [
            Account(
                id="ACC001", name="John Martinez", account_type="checking",
                balance=48800.00, risk_profile="high", account_age_days=2500,
                account_metadata={
                    "kyc_status": "verified", "country": "US", "state": "TX",
                    "city": "Houston", "average_monthly_transactions": 45,
                    "scenario": "Structuring / Smurfing",
                },
            ),
            Account(
                id="ACC002", name="Sarah Johnson", account_type="savings",
                balance=68000.00, risk_profile="high", account_age_days=3200,
                account_metadata={
                    "kyc_status": "verified", "country": "US", "state": "CA",
                    "city": "Los Angeles", "average_monthly_transactions": 12,
                    "scenario": "Account Takeover",
                },
            ),
            Account(
                id="ACC003", name="Acme Manufacturing Inc", account_type="business_checking",
                balance=175000.00, risk_profile="medium", account_age_days=4015,
                account_metadata={
                    "kyc_status": "verified", "country": "US", "state": "IL",
                    "city": "Chicago", "average_monthly_transactions": 230,
                    "scenario": "Business Email Compromise",
                },
            ),
            Account(
                id="ACC004", name="Michael Chen", account_type="checking",
                balance=0.00, risk_profile="high", account_age_days=105,
                account_metadata={
                    "kyc_status": "pending_review", "country": "US", "state": "NV",
                    "city": "Las Vegas", "average_monthly_transactions": 156,
                    "scenario": "Rapid Layering",
                },
            ),
            Account(
                id="ACC005", name="Robert Anderson", account_type="credit",
                balance=-50000.00, risk_profile="high", account_age_days=45,
                account_metadata={
                    "kyc_status": "suspicious", "country": "US", "state": "FL",
                    "city": "Miami", "average_monthly_transactions": 2,
                    "scenario": "Synthetic Identity Fraud",
                },
            ),
            Account(
                id="ACC101", name="Demo User One", account_type="checking",
                balance=3500.00, risk_profile="high", account_age_days=2100,
                account_metadata={"kyc_status": "verified", "country": "US",
                                  "city": "New York", "scenario": "Demo - Structuring"},
            ),
            Account(
                id="ACC102", name="Demo User Two", account_type="savings",
                balance=25000.00, risk_profile="high", account_age_days=2800,
                account_metadata={"kyc_status": "verified", "country": "US",
                                  "city": "Seattle", "scenario": "Demo - Account Takeover"},
            ),
            Account(
                id="ACC103", name="Demo Corp LLC", account_type="business_checking",
                balance=45000.00, risk_profile="medium", account_age_days=1700,
                account_metadata={"kyc_status": "verified", "country": "US",
                                  "city": "Boston", "scenario": "Demo - BEC Fraud"},
            ),
        ]
        for acc in accounts:
            db.add(acc)

        now = datetime.utcnow()
        transactions = [
            # ACC001 – Structuring (five deposits just under $10k)
            Transaction(id="TX1001", account_id="ACC001", amount=9800.00,
                        merchant="Branch #142 Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=47),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),
            Transaction(id="TX1002", account_id="ACC001", amount=9500.00,
                        merchant="Branch #089 Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=45),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),
            Transaction(id="TX1003", account_id="ACC001", amount=9900.00,
                        merchant="Branch #201 Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=26),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),
            Transaction(id="TX1004", account_id="ACC001", amount=9750.00,
                        merchant="Branch #315 Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=24),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),
            Transaction(id="TX1005", account_id="ACC001", amount=9850.00,
                        merchant="Branch #142 Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=2),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),

            # ACC002 – Account Takeover
            Transaction(id="TX2001", account_id="ACC002", amount=45000.00,
                        merchant="CryptoExchange Ltd Wire", merchant_category="wire_transfer",
                        category="transfer", timestamp=now - timedelta(hours=3),
                        is_fraud=True, transaction_metadata={"ip": "197.210.70.45", "country": "Nigeria"}),
            Transaction(id="TX2002", account_id="ACC002", amount=12000.00,
                        merchant="International Wire - Personal Account", merchant_category="wire_transfer",
                        category="transfer", timestamp=now - timedelta(hours=2),
                        is_fraud=True, transaction_metadata={"ip": "197.210.70.45", "country": "Nigeria"}),
            Transaction(id="TX2003", account_id="ACC002", amount=5000.00,
                        merchant="ATM Withdrawal Lagos", merchant_category="atm",
                        category="withdrawal", timestamp=now - timedelta(hours=1),
                        is_fraud=True, transaction_metadata={"location": "Lagos, Nigeria"}),

            # ACC003 – Business Email Compromise
            Transaction(id="TX3001", account_id="ACC003", amount=275000.00,
                        merchant="Invoice Settlement Services LLC", merchant_category="wire_transfer",
                        category="transfer", timestamp=now - timedelta(hours=1),
                        is_fraud=True, transaction_metadata={"recipient_bank": "Cayman National Bank", "email_spoof": True}),
            Transaction(id="TX3002", account_id="ACC003", amount=85000.00,
                        merchant="Global Payments Intermediary", merchant_category="wire_transfer",
                        category="transfer", timestamp=now - timedelta(minutes=30),
                        is_fraud=True, transaction_metadata={"note": "Second BEC transfer"}),

            # ACC004 – Rapid Layering
            Transaction(id="TX4001", account_id="ACC004", amount=180000.00,
                        merchant="GoldenPalace Casino Wire", merchant_category="gambling",
                        category="deposit", timestamp=now - timedelta(hours=2),
                        is_fraud=True, transaction_metadata={"source": "Gambling site"}),
            Transaction(id="TX4002", account_id="ACC004", amount=-60000.00,
                        merchant="Tech Innovations LLC", merchant_category="wire_transfer",
                        category="transfer", timestamp=now - timedelta(hours=1, minutes=55),
                        is_fraud=True, transaction_metadata={}),
            Transaction(id="TX4003", account_id="ACC004", amount=-60000.00,
                        merchant="Global Services Corp", merchant_category="wire_transfer",
                        category="transfer", timestamp=now - timedelta(hours=1, minutes=50),
                        is_fraud=True, transaction_metadata={}),
            Transaction(id="TX4004", account_id="ACC004", amount=-60000.00,
                        merchant="Premier Holdings Ltd", merchant_category="wire_transfer",
                        category="transfer", timestamp=now - timedelta(hours=1, minutes=45),
                        is_fraud=True, transaction_metadata={}),

            # ACC005 – Synthetic Identity
            Transaction(id="TX5001", account_id="ACC005", amount=35000.00,
                        merchant="Balance Transfer - Citibank", merchant_category="credit",
                        category="transfer", timestamp=now - timedelta(days=2),
                        is_fraud=True, transaction_metadata={}),
            Transaction(id="TX5002", account_id="ACC005", amount=15000.00,
                        merchant="Cash Advance ATM", merchant_category="atm",
                        category="withdrawal", timestamp=now - timedelta(days=1),
                        is_fraud=True, transaction_metadata={}),

            # Demo accounts
            Transaction(id="TX101", account_id="ACC101", amount=9500.00,
                        merchant="ATM Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=1),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),
            Transaction(id="TX102", account_id="ACC101", amount=9500.00,
                        merchant="ATM Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=5),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),
            Transaction(id="TX103", account_id="ACC101", amount=9500.00,
                        merchant="ATM Cash Deposit", merchant_category="cash",
                        category="deposit", timestamp=now - timedelta(hours=9),
                        is_fraud=True, transaction_metadata={"channel": "branch"}),
        ]
        for tx in transactions:
            db.add(tx)

        db.commit()
        logger.info(f"✓ Seeded {len(accounts)} accounts")
        logger.info(f"✓ Seeded {len(transactions)} transactions")
        logger.info("")
        logger.info("=" * 50)
        logger.info("Done! Now run:")
        logger.info("  poetry run python start_api.py")
        logger.info("=" * 50)

    except Exception as e:
        db.rollback()
        logger.error(f"Seed failed: {e}", exc_info=True)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
