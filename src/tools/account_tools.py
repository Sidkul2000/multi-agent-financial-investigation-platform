"""
Account query and analysis tools.

Tools for retrieving and analyzing account data.
"""

import logging
from typing import Optional

from pydantic import BaseModel, Field

from src.data.database import SessionLocal
from src.data.repositories import AccountRepository
from src.data.mock_data import get_mock_account, list_mock_accounts

from .base import BaseTool, ToolResult
from .registry import register_tool

logger = logging.getLogger(__name__)


# Pydantic schemas
class GetAccountArgs(BaseModel):
    """Arguments for getting account information."""

    account_id: str = Field(..., description="Account ID to retrieve")


class GetHighRiskAccountsArgs(BaseModel):
    """Arguments for getting high-risk accounts."""

    limit: int = Field(default=50, description="Maximum number of accounts", ge=1, le=500)


class GetAccountsByRiskArgs(BaseModel):
    """Arguments for getting accounts by risk profile."""

    risk_profile: str = Field(..., description="Risk profile: low, medium, or high")
    limit: int = Field(default=100, description="Maximum number of accounts", ge=1, le=1000)


@register_tool
class GetAccountTool(BaseTool):
    """Retrieve account information."""

    name = "get_account"
    description = "Get detailed information about a specific account by ID"
    args_schema = GetAccountArgs
    category = "account_query"

    def _execute(self, account_id: str) -> ToolResult:
        """Execute the tool."""
        # Try database first
        try:
            db = SessionLocal()
            try:
                repo = AccountRepository(db)
                account = repo.find_by_id(account_id)

                if account:
                    return ToolResult(
                        success=True,
                        result=account.to_dict(),
                        metadata={"account_id": account_id, "source": "database"},
                    )
            finally:
                db.close()
        except Exception as e:
            logger.warning(f"Database not available, using mock data: {e}")

        # Fallback to mock data
        mock_account = get_mock_account(account_id)
        if mock_account:
            return ToolResult(
                success=True,
                result=mock_account,
                metadata={"account_id": account_id, "source": "mock"},
            )

        return ToolResult(
            success=False,
            error=f"Account {account_id} not found in database or mock data",
        )


@register_tool
class GetHighRiskAccountsTool(BaseTool):
    """Retrieve high-risk accounts."""

    name = "get_high_risk_accounts"
    description = "Get accounts classified as high-risk based on risk profile"
    args_schema = GetHighRiskAccountsArgs
    category = "account_query"

    def _execute(self, limit: int = 50) -> ToolResult:
        """Execute the tool."""
        try:
            db = SessionLocal()
            try:
                repo = AccountRepository(db)
                accounts = repo.find_high_risk(limit=limit)
                return ToolResult(
                    success=True,
                    result=[acc.to_dict() for acc in accounts],
                    metadata={"count": len(accounts), "risk_profile": "high"},
                )
            finally:
                db.close()
        except Exception as e:
            logger.warning(f"Database not available, using mock data: {e}")
            mock = [a for a in list_mock_accounts() if a.get("risk_profile") in ("high", "critical")]
            return ToolResult(
                success=True,
                result=mock[:limit],
                metadata={"count": len(mock), "risk_profile": "high", "source": "mock"},
            )


@register_tool
class GetAccountsByRiskProfileTool(BaseTool):
    """Retrieve accounts by risk profile."""

    name = "get_accounts_by_risk"
    description = "Get accounts filtered by risk profile (low, medium, high)"
    args_schema = GetAccountsByRiskArgs
    category = "account_query"

    def _execute(self, risk_profile: str, limit: int = 100) -> ToolResult:
        """Execute the tool."""
        # Validate risk_profile
        valid_profiles = ["low", "medium", "high"]
        if risk_profile not in valid_profiles:
            return ToolResult(
                success=False,
                error=f"Invalid risk_profile. Must be one of: {valid_profiles}",
            )

        try:
            db = SessionLocal()
            try:
                repo = AccountRepository(db)
                accounts = repo.find_by_risk_profile(risk_profile=risk_profile, limit=limit)
                return ToolResult(
                    success=True,
                    result=[acc.to_dict() for acc in accounts],
                    metadata={"risk_profile": risk_profile, "count": len(accounts)},
                )
            finally:
                db.close()
        except Exception as e:
            logger.warning(f"Database not available, using mock data: {e}")
            mock = [a for a in list_mock_accounts() if a.get("risk_profile") == risk_profile]
            return ToolResult(
                success=True,
                result=mock[:limit],
                metadata={"risk_profile": risk_profile, "count": len(mock), "source": "mock"},
            )
