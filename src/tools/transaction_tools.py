"""
Transaction query and analysis tools.

Tools for retrieving and analyzing transaction data.
"""

from datetime import datetime, timedelta
from typing import List, Optional

from pydantic import BaseModel, Field

from src.data.database import SessionLocal
from src.data.repositories import TransactionRepository

from .base import BaseTool, ToolResult
from .registry import register_tool


# Pydantic schemas for tool arguments
class GetTransactionArgs(BaseModel):
    """Arguments for getting a single transaction."""

    transaction_id: str = Field(..., description="Transaction ID to retrieve")


class GetAccountTransactionsArgs(BaseModel):
    """Arguments for getting transactions for an account."""

    account_id: str = Field(..., description="Account ID")
    days: int = Field(default=90, description="Number of days to look back", ge=1, le=365)
    limit: int = Field(default=100, description="Maximum number of transactions", ge=1, le=1000)


class GetFraudTransactionsArgs(BaseModel):
    """Arguments for getting fraud transactions."""

    account_id: Optional[str] = Field(None, description="Optional account ID filter")
    days: int = Field(default=90, description="Number of days to look back", ge=1, le=365)
    limit: int = Field(default=50, description="Maximum number of transactions", ge=1, le=500)


class GetMerchantTransactionsArgs(BaseModel):
    """Arguments for getting transactions by merchant category."""

    merchant_category: str = Field(..., description="Merchant category to filter by")
    account_id: Optional[str] = Field(None, description="Optional account ID filter")
    days: int = Field(default=90, description="Number of days to look back", ge=1, le=365)
    limit: int = Field(default=100, description="Maximum number of transactions", ge=1, le=1000)


class GetAccountStatisticsArgs(BaseModel):
    """Arguments for getting account transaction statistics."""

    account_id: str = Field(..., description="Account ID")
    days: int = Field(default=90, description="Number of days to analyze", ge=1, le=365)


@register_tool
class GetTransactionTool(BaseTool):
    """Retrieve a single transaction by ID."""

    name = "get_transaction"
    description = "Get detailed information about a specific transaction by its ID"
    args_schema = GetTransactionArgs

    def _execute(self, transaction_id: str) -> ToolResult:
        """Execute the tool."""
        db = SessionLocal()
        try:
            repo = TransactionRepository(db)
            transaction = repo.find_by_id(transaction_id)

            if not transaction:
                return ToolResult(
                    success=False,
                    error=f"Transaction {transaction_id} not found",
                )

            return ToolResult(
                success=True,
                result=transaction.to_dict(),
                metadata={"transaction_id": transaction_id},
            )

        finally:
            db.close()


@register_tool
class GetAccountTransactionsTool(BaseTool):
    """Retrieve recent transactions for an account."""

    name = "get_account_transactions"
    description = "Get recent transactions for a specific account within a time window"
    args_schema = GetAccountTransactionsArgs
    category = "transaction_query"

    def _execute(self, account_id: str, days: int = 90, limit: int = 100) -> ToolResult:
        """Execute the tool."""
        db = SessionLocal()
        try:
            repo = TransactionRepository(db)
            transactions = repo.find_recent_by_account(
                account_id=account_id,
                days=days,
                limit=limit,
            )

            return ToolResult(
                success=True,
                result=[tx.to_dict() for tx in transactions],
                metadata={
                    "account_id": account_id,
                    "days": days,
                    "count": len(transactions),
                },
            )

        finally:
            db.close()


@register_tool
class GetFraudTransactionsTool(BaseTool):
    """Retrieve fraud transactions."""

    name = "get_fraud_transactions"
    description = "Get transactions flagged as fraudulent, optionally filtered by account"
    args_schema = GetFraudTransactionsArgs
    category = "transaction_query"

    def _execute(
        self,
        account_id: Optional[str] = None,
        days: int = 90,
        limit: int = 50,
    ) -> ToolResult:
        """Execute the tool."""
        db = SessionLocal()
        try:
            repo = TransactionRepository(db)
            transactions = repo.find_fraud_transactions(
                account_id=account_id,
                days=days,
                limit=limit,
            )

            return ToolResult(
                success=True,
                result=[tx.to_dict() for tx in transactions],
                metadata={
                    "account_id": account_id,
                    "days": days,
                    "count": len(transactions),
                    "fraud_count": len(transactions),
                },
            )

        finally:
            db.close()


@register_tool
class GetMerchantTransactionsTool(BaseTool):
    """Retrieve transactions by merchant category."""

    name = "get_merchant_transactions"
    description = "Get transactions for a specific merchant category"
    args_schema = GetMerchantTransactionsArgs
    category = "transaction_query"

    def _execute(
        self,
        merchant_category: str,
        account_id: Optional[str] = None,
        days: int = 90,
        limit: int = 100,
    ) -> ToolResult:
        """Execute the tool."""
        db = SessionLocal()
        try:
            repo = TransactionRepository(db)
            transactions = repo.find_by_merchant_category(
                merchant_category=merchant_category,
                account_id=account_id,
                days=days,
                limit=limit,
            )

            return ToolResult(
                success=True,
                result=[tx.to_dict() for tx in transactions],
                metadata={
                    "merchant_category": merchant_category,
                    "account_id": account_id,
                    "days": days,
                    "count": len(transactions),
                },
            )

        finally:
            db.close()


@register_tool
class GetAccountStatisticsTool(BaseTool):
    """Get statistical summary of account transactions."""

    name = "get_account_statistics"
    description = "Get statistical summary (count, average, min, max, std dev) of account transactions"
    args_schema = GetAccountStatisticsArgs
    category = "analysis"

    def _execute(self, account_id: str, days: int = 90) -> ToolResult:
        """Execute the tool."""
        db = SessionLocal()
        try:
            repo = TransactionRepository(db)
            stats = repo.get_account_statistics(account_id=account_id, days=days)

            return ToolResult(
                success=True,
                result=stats,
                metadata={
                    "account_id": account_id,
                    "days": days,
                },
            )

        finally:
            db.close()
