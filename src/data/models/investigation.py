"""Investigation model for storing complete investigation records."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Column, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB

from src.data.database import Base


class Investigation(Base):
    """
    Investigation model for storing complete investigation records.

    Stores the full investigation state including all agent outputs,
    tool calls, and LLM calls for audit compliance.
    """

    __tablename__ = "investigations"

    # Primary key
    id = Column(String(255), primary_key=True, index=True)

    # Input data
    account_id = Column(String(255), nullable=False, index=True)
    transaction_ids = Column(JSONB, nullable=False)

    # Agent outputs (JSONB for structured data)
    triage_output = Column(JSONB, nullable=True)
    evidence = Column(JSONB, default=[], nullable=False)
    policy_violations = Column(JSONB, default=[], nullable=False)
    risk_score = Column(Float, nullable=True, index=True)
    guardrail_result = Column(JSONB, nullable=True)
    final_report = Column(JSONB, nullable=True)

    # Execution metadata
    agent_history = Column(JSONB, default=[], nullable=False)
    tool_calls = Column(JSONB, default=[], nullable=False)
    llm_calls = Column(JSONB, default=[], nullable=False)
    total_tokens = Column(Integer, nullable=True)
    total_cost = Column(Float, nullable=True)

    # Status tracking
    status = Column(String(50), default="pending", nullable=False, index=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True, index=True)

    # Indexes for performance
    __table_args__ = (
        # Composite indexes
        Index("idx_inv_account_status", "account_id", "status"),
        Index("idx_inv_risk_created", "risk_score", "created_at"),
        # GIN indexes for JSONB columns (fast containment queries)
        Index("idx_inv_transaction_ids", "transaction_ids", postgresql_using="gin"),
        Index("idx_inv_evidence", "evidence", postgresql_using="gin"),
        Index("idx_inv_policy_violations", "policy_violations", postgresql_using="gin"),
        # Check constraint for status
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'failed')",
            name="investigations_status_check",
        ),
    )

    def __repr__(self) -> str:
        return f"<Investigation(id={self.id}, account={self.account_id}, status={self.status})>"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "account_id": self.account_id,
            "transaction_ids": self.transaction_ids,
            "triage_output": self.triage_output,
            "evidence": self.evidence,
            "policy_violations": self.policy_violations,
            "risk_score": self.risk_score,
            "guardrail_result": self.guardrail_result,
            "final_report": self.final_report,
            "agent_history": self.agent_history,
            "tool_calls": self.tool_calls,
            "llm_calls": self.llm_calls,
            "status": self.status,
            "error_message": self.error_message,
            "retry_count": self.retry_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    @property
    def is_completed(self) -> bool:
        """Check if investigation is completed."""
        return self.status == "completed"

    @property
    def is_failed(self) -> bool:
        """Check if investigation failed."""
        return self.status == "failed"

    @property
    def is_high_risk(self) -> bool:
        """Check if investigation is high risk (score >= 0.8)."""
        return self.risk_score is not None and self.risk_score >= 0.8

    @property
    def duration_seconds(self) -> float | None:
        """Calculate investigation duration in seconds."""
        if self.completed_at and self.created_at:
            return (self.completed_at - self.created_at).total_seconds()
        return None
