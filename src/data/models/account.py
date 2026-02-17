"""Account model for user account data."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Column, DateTime, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB

from src.data.database import Base


class Account(Base):
    """
    Account model for storing user account profiles.

    Used for baseline comparison in anomaly detection.
    """

    __tablename__ = "accounts"

    # Primary key
    id = Column(String(255), primary_key=True, index=True)

    # Account details
    name = Column(String(500), nullable=False)
    account_type = Column(String(100), nullable=False, index=True)
    balance = Column(Numeric(15, 2), default=Decimal("0.00"), nullable=False)
    risk_profile = Column(String(50), default="low", nullable=False, index=True)

    # Account metadata
    account_age_days = Column(Integer, default=0, nullable=False)
    account_metadata = Column(JSONB, default={}, nullable=False)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "risk_profile IN ('low', 'medium', 'high')", name="accounts_risk_profile_check"
        ),
    )

    def __repr__(self) -> str:
        return f"<Account(id={self.id}, name={self.name}, risk={self.risk_profile})>"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "account_type": self.account_type,
            "balance": float(self.balance) if self.balance else 0.0,
            "risk_profile": self.risk_profile,
            "account_age_days": self.account_age_days,
            "metadata": self.account_metadata,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
