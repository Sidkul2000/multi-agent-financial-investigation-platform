"""Repository for Account model operations."""

from typing import List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from src.data.models.account import Account


class AccountRepository:
    """Repository for account data access."""

    def __init__(self, db: Session):
        """
        Initialize repository with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    def find_by_id(self, account_id: str) -> Optional[Account]:
        """
        Find account by ID.

        Args:
            account_id: Account ID

        Returns:
            Account if found, None otherwise
        """
        return self.db.query(Account).filter(Account.id == account_id).first()

    def find_all(self, limit: int = 100, offset: int = 0) -> List[Account]:
        """
        Find all accounts with pagination.

        Args:
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of accounts
        """
        return self.db.query(Account).limit(limit).offset(offset).all()

    def find_by_risk_profile(self, risk_profile: str, limit: int = 100) -> List[Account]:
        """
        Find accounts by risk profile.

        Args:
            risk_profile: Risk profile (low, medium, high)
            limit: Maximum number of results

        Returns:
            List of accounts
        """
        return (
            self.db.query(Account)
            .filter(Account.risk_profile == risk_profile)
            .limit(limit)
            .all()
        )

    def find_by_account_type(self, account_type: str, limit: int = 100) -> List[Account]:
        """
        Find accounts by account type.

        Args:
            account_type: Account type (checking, savings, etc.)
            limit: Maximum number of results

        Returns:
            List of accounts
        """
        return (
            self.db.query(Account)
            .filter(Account.account_type == account_type)
            .limit(limit)
            .all()
        )

    def find_high_risk(self, limit: int = 100) -> List[Account]:
        """
        Find high-risk accounts.

        Args:
            limit: Maximum number of results

        Returns:
            List of high-risk accounts
        """
        return self.find_by_risk_profile("high", limit=limit)

    def create(self, account: Account) -> Account:
        """
        Create a new account.

        Args:
            account: Account to create

        Returns:
            Created account
        """
        self.db.add(account)
        self.db.commit()
        self.db.refresh(account)
        return account

    def create_batch(self, accounts: List[Account]) -> List[Account]:
        """
        Create multiple accounts in batch.

        Args:
            accounts: List of accounts to create

        Returns:
            Created accounts
        """
        self.db.add_all(accounts)
        self.db.commit()
        for account in accounts:
            self.db.refresh(account)
        return accounts

    def update(self, account: Account) -> Account:
        """
        Update an account.

        Args:
            account: Account to update

        Returns:
            Updated account
        """
        self.db.commit()
        self.db.refresh(account)
        return account

    def delete(self, account_id: str) -> bool:
        """
        Delete an account by ID.

        Args:
            account_id: Account ID

        Returns:
            True if deleted, False if not found
        """
        account = self.find_by_id(account_id)
        if account:
            self.db.delete(account)
            self.db.commit()
            return True
        return False

    def count(self) -> int:
        """
        Get total number of accounts.

        Returns:
            Total count
        """
        return self.db.query(Account).count()

    def count_by_risk_profile(self) -> dict:
        """
        Count accounts by risk profile.

        Returns:
            Dictionary with counts per risk profile
        """
        from sqlalchemy import func

        results = (
            self.db.query(Account.risk_profile, func.count(Account.id))
            .group_by(Account.risk_profile)
            .all()
        )

        return {risk_profile: count for risk_profile, count in results}
