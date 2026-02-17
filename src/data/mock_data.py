"""
Mock data for testing and demos when database is not available.

Provides realistic fraud scenarios without requiring PostgreSQL.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional

# ============================================================================
# Mock Account Data
# ============================================================================

MOCK_ACCOUNTS = {
    # Structuring / Money Laundering
    "ACC001": {
        "account_id": "ACC001",
        "customer_name": "John Martinez",
        "account_type": "checking",
        "status": "active",
        "risk_score": 0.85,
        "risk_profile": "high",
        "kyc_status": "verified",
        "country": "US",
        "state": "TX",
        "city": "Houston",
        "created_date": "2019-03-15",
        "average_monthly_balance": 15000.00,
        "average_monthly_transactions": 45,
        "last_activity_date": datetime.now().isoformat(),
    },
    # Account Takeover
    "ACC002": {
        "account_id": "ACC002",
        "customer_name": "Sarah Johnson",
        "account_type": "savings",
        "status": "active",
        "risk_score": 0.92,
        "risk_profile": "high",
        "kyc_status": "verified",
        "country": "US",
        "state": "CA",
        "city": "Los Angeles",
        "created_date": "2017-06-20",
        "average_monthly_balance": 125000.00,
        "average_monthly_transactions": 12,
        "last_activity_date": datetime.now().isoformat(),
    },
    # Business Email Compromise
    "ACC003": {
        "account_id": "ACC003",
        "customer_name": "Acme Manufacturing Inc",
        "account_type": "business_checking",
        "status": "active",
        "risk_score": 0.78,
        "risk_profile": "medium",
        "kyc_status": "verified",
        "country": "US",
        "state": "IL",
        "city": "Chicago",
        "created_date": "2015-01-10",
        "average_monthly_balance": 450000.00,
        "average_monthly_transactions": 230,
        "last_activity_date": datetime.now().isoformat(),
    },
    # Rapid Movement / Layering
    "ACC004": {
        "account_id": "ACC004",
        "customer_name": "Michael Chen",
        "account_type": "checking",
        "status": "active",
        "risk_score": 0.95,
        "risk_profile": "critical",
        "kyc_status": "pending_review",
        "country": "US",
        "state": "NV",
        "city": "Las Vegas",
        "created_date": "2023-11-05",
        "average_monthly_balance": 85000.00,
        "average_monthly_transactions": 156,
        "last_activity_date": datetime.now().isoformat(),
    },
    # Synthetic Identity Fraud
    "ACC005": {
        "account_id": "ACC005",
        "customer_name": "Robert Anderson",
        "account_type": "credit",
        "status": "active",
        "risk_score": 0.88,
        "risk_profile": "high",
        "kyc_status": "suspicious",
        "country": "US",
        "state": "FL",
        "city": "Miami",
        "created_date": (datetime.now() - timedelta(days=45)).strftime("%Y-%m-%d"),
        "average_monthly_balance": 0.00,
        "average_monthly_transactions": 2,
        "last_activity_date": datetime.now().isoformat(),
    },
    # Quick Demo Accounts
    "ACC101": {
        "account_id": "ACC101",
        "customer_name": "Demo User One",
        "account_type": "checking",
        "status": "active",
        "risk_score": 0.82,
        "risk_profile": "high",
        "kyc_status": "verified",
        "country": "US",
        "state": "NY",
        "city": "New York",
        "created_date": "2020-05-15",
        "average_monthly_balance": 25000.00,
        "average_monthly_transactions": 35,
        "last_activity_date": datetime.now().isoformat(),
    },
    "ACC102": {
        "account_id": "ACC102",
        "customer_name": "Demo User Two",
        "account_type": "savings",
        "status": "active",
        "risk_score": 0.91,
        "risk_profile": "critical",
        "kyc_status": "verified",
        "country": "US",
        "state": "WA",
        "city": "Seattle",
        "created_date": "2018-03-22",
        "average_monthly_balance": 75000.00,
        "average_monthly_transactions": 8,
        "last_activity_date": datetime.now().isoformat(),
    },
    "ACC103": {
        "account_id": "ACC103",
        "customer_name": "Demo Corp LLC",
        "account_type": "business_checking",
        "status": "active",
        "risk_score": 0.76,
        "risk_profile": "medium",
        "kyc_status": "verified",
        "country": "US",
        "state": "MA",
        "city": "Boston",
        "created_date": "2019-08-10",
        "average_monthly_balance": 320000.00,
        "average_monthly_transactions": 180,
        "last_activity_date": datetime.now().isoformat(),
    },
    # Clean / Normal Account — no fraud, low risk
    "ACC200": {
        "account_id": "ACC200",
        "customer_name": "Emily Clarke",
        "account_type": "checking",
        "status": "active",
        "risk_score": 0.08,
        "risk_profile": "low",
        "kyc_status": "verified",
        "country": "US",
        "state": "OH",
        "city": "Columbus",
        "created_date": "2016-04-12",
        "average_monthly_balance": 4200.00,
        "average_monthly_transactions": 22,
        "last_activity_date": datetime.now().isoformat(),
    },
}

# ============================================================================
# Mock Transaction Data
# ============================================================================

MOCK_TRANSACTIONS = {
    # ACC001 - Structuring
    "TX1001": {
        "transaction_id": "TX1001",
        "account_id": "ACC001",
        "amount": 9800.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=47)).isoformat(),
        "description": "Cash deposit - Branch #142",
        "location": "Houston, TX - Branch 142",
        "channel": "branch",
    },
    "TX1002": {
        "transaction_id": "TX1002",
        "account_id": "ACC001",
        "amount": 9500.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=45)).isoformat(),
        "description": "Cash deposit - Branch #089",
        "location": "Houston, TX - Branch 089",
        "channel": "branch",
    },
    "TX1003": {
        "transaction_id": "TX1003",
        "account_id": "ACC001",
        "amount": 9900.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=26)).isoformat(),
        "description": "Cash deposit - Branch #201",
        "location": "Houston, TX - Branch 201",
        "channel": "branch",
    },
    "TX1004": {
        "transaction_id": "TX1004",
        "account_id": "ACC001",
        "amount": 9750.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=24)).isoformat(),
        "description": "Cash deposit - Branch #315",
        "location": "Houston, TX - Branch 315",
        "channel": "branch",
    },
    "TX1005": {
        "transaction_id": "TX1005",
        "account_id": "ACC001",
        "amount": 9850.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
        "description": "Cash deposit - Branch #142",
        "location": "Houston, TX - Branch 142",
        "channel": "branch",
    },
    # ACC002 - Account Takeover
    "TX2001": {
        "transaction_id": "TX2001",
        "account_id": "ACC002",
        "amount": 45000.00,
        "type": "wire_transfer",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=3)).isoformat(),
        "description": "Wire transfer to CryptoExchange Ltd",
        "location": "Lagos, Nigeria",
        "channel": "online",
        "ip_address": "197.210.70.45",
        "device": "Unknown Device (New)",
    },
    "TX2002": {
        "transaction_id": "TX2002",
        "account_id": "ACC002",
        "amount": 12000.00,
        "type": "wire_transfer",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
        "description": "International wire - Personal account",
        "location": "Lagos, Nigeria",
        "channel": "online",
        "ip_address": "197.210.70.45",
        "device": "Unknown Device (New)",
    },
    # ACC003 - BEC
    "TX3001": {
        "transaction_id": "TX3001",
        "account_id": "ACC003",
        "amount": 275000.00,
        "type": "wire_transfer",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=1)).isoformat(),
        "description": "Invoice Settlement Services LLC - Urgent Payment",
        "location": "International",
        "channel": "online",
        "recipient_account": "Invoice Settlement Services LLC",
        "recipient_bank": "Cayman National Bank",
    },
    # ACC004 - Rapid Movement
    "TX4001": {
        "transaction_id": "TX4001",
        "account_id": "ACC004",
        "amount": 180000.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
        "description": "Transfer from GoldenPalace Casino",
        "channel": "online",
    },
    "TX4002": {
        "transaction_id": "TX4002",
        "account_id": "ACC004",
        "amount": -60000.00,
        "type": "transfer",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=2, minutes=5)).isoformat(),
        "description": "Transfer to Tech Innovations LLC",
        "channel": "online",
    },
    "TX4003": {
        "transaction_id": "TX4003",
        "account_id": "ACC004",
        "amount": -60000.00,
        "type": "transfer",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=2, minutes=10)).isoformat(),
        "description": "Transfer to Global Services Corp",
        "channel": "online",
    },
    "TX4004": {
        "transaction_id": "TX4004",
        "account_id": "ACC004",
        "amount": -60000.00,
        "type": "transfer",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=2, minutes=15)).isoformat(),
        "description": "Transfer to Premier Holdings Ltd",
        "channel": "online",
    },
    # ACC200 - Normal / Clean Account
    "TX2001A": {
        "transaction_id": "TX2001A",
        "account_id": "ACC200",
        "amount": 2450.00,
        "type": "direct_deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=2)).isoformat(),
        "description": "Payroll - Riverside Healthcare",
        "channel": "ach",
    },
    "TX2002A": {
        "transaction_id": "TX2002A",
        "account_id": "ACC200",
        "amount": -1200.00,
        "type": "payment",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=3)).isoformat(),
        "description": "Rent payment - Oakwood Apartments",
        "channel": "online",
    },
    "TX2003A": {
        "transaction_id": "TX2003A",
        "account_id": "ACC200",
        "amount": -85.40,
        "type": "purchase",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=4)).isoformat(),
        "description": "Kroger Grocery Store",
        "channel": "debit_card",
    },
    "TX2004A": {
        "transaction_id": "TX2004A",
        "account_id": "ACC200",
        "amount": -42.00,
        "type": "purchase",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=5)).isoformat(),
        "description": "Netflix / Hulu subscriptions",
        "channel": "debit_card",
    },
    "TX2005A": {
        "transaction_id": "TX2005A",
        "account_id": "ACC200",
        "amount": -320.00,
        "type": "payment",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=6)).isoformat(),
        "description": "Columbus City Utilities",
        "channel": "online",
    },
    "TX2006A": {
        "transaction_id": "TX2006A",
        "account_id": "ACC200",
        "amount": -55.20,
        "type": "purchase",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=8)).isoformat(),
        "description": "Shell Gas Station",
        "channel": "debit_card",
    },
    "TX2007A": {
        "transaction_id": "TX2007A",
        "account_id": "ACC200",
        "amount": 2450.00,
        "type": "direct_deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=16)).isoformat(),
        "description": "Payroll - Riverside Healthcare",
        "channel": "ach",
    },
    "TX2008A": {
        "transaction_id": "TX2008A",
        "account_id": "ACC200",
        "amount": -1200.00,
        "type": "payment",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=17)).isoformat(),
        "description": "Rent payment - Oakwood Apartments",
        "channel": "online",
    },
    "TX2009A": {
        "transaction_id": "TX2009A",
        "account_id": "ACC200",
        "amount": -110.00,
        "type": "purchase",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=19)).isoformat(),
        "description": "Target - Household supplies",
        "channel": "debit_card",
    },
    "TX2010A": {
        "transaction_id": "TX2010A",
        "account_id": "ACC200",
        "amount": -28.50,
        "type": "purchase",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(days=21)).isoformat(),
        "description": "Chipotle Mexican Grill",
        "channel": "debit_card",
    },
    # Demo transactions
    "TX101": {
        "transaction_id": "TX101",
        "account_id": "ACC101",
        "amount": 9500.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": datetime.now().isoformat(),
        "description": "Cash deposit",
        "channel": "branch",
    },
    "TX102": {
        "transaction_id": "TX102",
        "account_id": "ACC101",
        "amount": 9500.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=4)).isoformat(),
        "description": "Cash deposit",
        "channel": "branch",
    },
    "TX103": {
        "transaction_id": "TX103",
        "account_id": "ACC101",
        "amount": 9500.00,
        "type": "deposit",
        "status": "completed",
        "timestamp": (datetime.now() - timedelta(hours=8)).isoformat(),
        "description": "Cash deposit",
        "channel": "branch",
    },
}


# ============================================================================
# Helper Functions
# ============================================================================

def get_mock_account(account_id: str) -> Optional[Dict]:
    """Get mock account data by ID."""
    return MOCK_ACCOUNTS.get(account_id)


def get_mock_transaction(transaction_id: str) -> Optional[Dict]:
    """Get mock transaction data by ID."""
    return MOCK_TRANSACTIONS.get(transaction_id)


def get_mock_transactions_for_account(account_id: str) -> List[Dict]:
    """Get all mock transactions for an account."""
    return [tx for tx in MOCK_TRANSACTIONS.values() if tx["account_id"] == account_id]


def list_mock_accounts() -> List[Dict]:
    """List all mock accounts."""
    return list(MOCK_ACCOUNTS.values())


def list_mock_transactions() -> List[Dict]:
    """List all mock transactions."""
    return list(MOCK_TRANSACTIONS.values())
