"""Repository for Transaction model operations."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import and_, desc, func
from sqlalchemy.orm import Session

from src.data.models.transaction import Transaction


class TransactionRepository:
    """Repository for transaction data access."""

    def __init__(self, db: Session):
        """
        Initialize repository with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    def find_by_id(self, transaction_id: str) -> Optional[Transaction]:
        """
        Find transaction by ID.

        Args:
            transaction_id: Transaction ID

        Returns:
            Transaction if found, None otherwise
        """
        return self.db.query(Transaction).filter(Transaction.id == transaction_id).first()

    def find_by_ids(self, transaction_ids: List[str]) -> List[Transaction]:
        """
        Find transactions by list of IDs.

        Args:
            transaction_ids: List of transaction IDs

        Returns:
            List of transactions
        """
        return self.db.query(Transaction).filter(Transaction.id.in_(transaction_ids)).all()

    def find_by_account(
        self,
        account_id: str,
        limit: int = 100,
        offset: int = 0,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Transaction]:
        """
        Find transactions by account ID with optional date range.

        Args:
            account_id: Account ID
            limit: Maximum number of results
            offset: Number of results to skip
            start_date: Filter transactions after this date
            end_date: Filter transactions before this date

        Returns:
            List of transactions
        """
        query = self.db.query(Transaction).filter(Transaction.account_id == account_id)

        if start_date:
            query = query.filter(Transaction.timestamp >= start_date)
        if end_date:
            query = query.filter(Transaction.timestamp <= end_date)

        return query.order_by(desc(Transaction.timestamp)).limit(limit).offset(offset).all()

    def find_recent_by_account(self, account_id: str, days: int = 30, limit: int = 100) -> List[Transaction]:
        """
        Find recent transactions for an account.

        Args:
            account_id: Account ID
            days: Number of days to look back
            limit: Maximum number of results

        Returns:
            List of recent transactions
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        return (
            self.db.query(Transaction)
            .filter(
                and_(
                    Transaction.account_id == account_id,
                    Transaction.timestamp >= cutoff_date,
                )
            )
            .order_by(desc(Transaction.timestamp))
            .limit(limit)
            .all()
        )

    def find_by_merchant_category(
        self,
        merchant_category: str,
        account_id: Optional[str] = None,
        days: int = 90,
        limit: int = 100,
    ) -> List[Transaction]:
        """
        Find transactions by merchant category.

        Args:
            merchant_category: Merchant category
            account_id: Optional account ID filter
            days: Number of days to look back
            limit: Maximum number of results

        Returns:
            List of transactions
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        query = (
            self.db.query(Transaction)
            .filter(Transaction.merchant_category == merchant_category)
            .filter(Transaction.timestamp >= cutoff_date)
        )
        if account_id:
            query = query.filter(Transaction.account_id == account_id)
        return query.order_by(desc(Transaction.timestamp)).limit(limit).all()

    def find_fraud_transactions(
        self,
        account_id: Optional[str] = None,
        days: int = 90,
        limit: int = 100,
    ) -> List[Transaction]:
        """
        Find transactions marked as fraud.

        Args:
            account_id: Optional account ID filter
            days: Number of days to look back
            limit: Maximum number of results

        Returns:
            List of fraud transactions
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        query = (
            self.db.query(Transaction)
            .filter(Transaction.is_fraud == True)
            .filter(Transaction.timestamp >= cutoff_date)
        )
        if account_id:
            query = query.filter(Transaction.account_id == account_id)
        return query.order_by(desc(Transaction.timestamp)).limit(limit).all()

    def get_account_statistics(self, account_id: str, days: int = 90) -> dict:
        """
        Get statistical summary for account transactions.

        Args:
            account_id: Account ID
            days: Number of days to analyze

        Returns:
            Dictionary with statistics (average, count, std_dev, etc.)
        """
        import math

        cutoff_date = datetime.utcnow() - timedelta(days=days)

        # Fetch count/avg/min/max via SQL (all databases support these)
        stats = (
            self.db.query(
                func.count(Transaction.id).label("count"),
                func.avg(Transaction.amount).label("average"),
                func.min(Transaction.amount).label("min"),
                func.max(Transaction.amount).label("max"),
            )
            .filter(
                and_(
                    Transaction.account_id == account_id,
                    Transaction.timestamp >= cutoff_date,
                )
            )
            .first()
        )

        count = stats.count or 0
        average = float(stats.average) if stats.average else 0.0

        # Compute std_dev in Python (SQLite has no stddev function)
        std_dev = 0.0
        if count > 1:
            amounts = [
                float(tx.amount)
                for tx in self.db.query(Transaction.amount)
                .filter(
                    and_(
                        Transaction.account_id == account_id,
                        Transaction.timestamp >= cutoff_date,
                    )
                )
                .all()
            ]
            variance = sum((x - average) ** 2 for x in amounts) / (len(amounts) - 1)
            std_dev = math.sqrt(variance)

        return {
            "count": count,
            "average": average,
            "min": float(stats.min) if stats.min else 0.0,
            "max": float(stats.max) if stats.max else 0.0,
            "std_dev": std_dev,
        }

    def create(self, transaction: Transaction) -> Transaction:
        """
        Create a new transaction.

        Args:
            transaction: Transaction to create

        Returns:
            Created transaction
        """
        self.db.add(transaction)
        self.db.commit()
        self.db.refresh(transaction)
        return transaction

    def create_batch(self, transactions: List[Transaction]) -> List[Transaction]:
        """
        Create multiple transactions in batch.

        Args:
            transactions: List of transactions to create

        Returns:
            Created transactions
        """
        self.db.add_all(transactions)
        self.db.commit()
        for tx in transactions:
            self.db.refresh(tx)
        return transactions

    def update(self, transaction: Transaction) -> Transaction:
        """
        Update a transaction.

        Args:
            transaction: Transaction to update

        Returns:
            Updated transaction
        """
        self.db.commit()
        self.db.refresh(transaction)
        return transaction

    def delete(self, transaction_id: str) -> bool:
        """
        Delete a transaction by ID.

        Args:
            transaction_id: Transaction ID

        Returns:
            True if deleted, False if not found
        """
        transaction = self.find_by_id(transaction_id)
        if transaction:
            self.db.delete(transaction)
            self.db.commit()
            return True
        return False

    def count(self, account_id: str = None) -> int:
        """
        Count transactions with optional account filter.

        Args:
            account_id: Filter by account ID (optional)

        Returns:
            Total count
        """
        query = self.db.query(Transaction)
        if account_id:
            query = query.filter(Transaction.account_id == account_id)
        return query.count()


# Import for timedelta
from datetime import timedelta
