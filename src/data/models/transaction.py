"""Transaction model for financial transaction data."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, Column, DateTime, Index, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB

from src.data.database import Base


class Transaction(Base):
    """
    Transaction model for storing financial transaction data.

    Used by Triage and Research agents for anomaly detection.
    """

    __tablename__ = "transactions"

    # Primary key
    id = Column(String(255), primary_key=True, index=True)

    # Transaction details
    account_id = Column(String(255), nullable=False, index=True)
    amount = Column(Numeric(15, 2), nullable=False, index=True)
    merchant = Column(String(500), nullable=False)
    merchant_category = Column(String(100), index=True)
    category = Column(String(100), nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)

    # Fraud detection
    is_fraud = Column(Boolean, default=False, index=True)

    # Metadata (flexible JSONB for additional data)
    transaction_metadata = Column(JSONB, default={}, nullable=False)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Indexes
    __table_args__ = (
        Index("idx_tx_account_timestamp", "account_id", "timestamp"),
        Index("idx_tx_amount_category", "amount", "category"),
    )

    def __repr__(self) -> str:
        return f"<Transaction(id={self.id}, account={self.account_id}, amount={self.amount})>"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "account_id": self.account_id,
            "amount": float(self.amount) if self.amount else 0.0,
            "merchant": self.merchant,
            "merchant_category": self.merchant_category,
            "category": self.category,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "is_fraud": self.is_fraud,
            "metadata": self.transaction_metadata,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
