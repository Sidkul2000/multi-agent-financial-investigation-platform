"""Repository for Investigation model operations."""

from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy import and_, desc, func
from sqlalchemy.orm import Session

from src.data.models.investigation import Investigation


class InvestigationRepository:
    """Repository for investigation data access."""

    def __init__(self, db: Session):
        """
        Initialize repository with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    def find_by_id(self, investigation_id: str) -> Optional[Investigation]:
        """
        Find investigation by ID.

        Args:
            investigation_id: Investigation ID

        Returns:
            Investigation if found, None otherwise
        """
        return self.db.query(Investigation).filter(Investigation.id == investigation_id).first()

    def find_all(
        self, limit: int = 100, offset: int = 0, status: Optional[str] = None
    ) -> List[Investigation]:
        """
        Find all investigations with optional status filter.

        Args:
            limit: Maximum number of results
            offset: Number of results to skip
            status: Filter by status (optional)

        Returns:
            List of investigations
        """
        query = self.db.query(Investigation)

        if status:
            query = query.filter(Investigation.status == status)

        return query.order_by(desc(Investigation.created_at)).limit(limit).offset(offset).all()

    def find_by_account(
        self, account_id: str, limit: int = 100, offset: int = 0
    ) -> List[Investigation]:
        """
        Find investigations by account ID.

        Args:
            account_id: Account ID
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of investigations
        """
        return (
            self.db.query(Investigation)
            .filter(Investigation.account_id == account_id)
            .order_by(desc(Investigation.created_at))
            .limit(limit)
            .offset(offset)
            .all()
        )

    def find_by_status(self, status: str, limit: int = 100) -> List[Investigation]:
        """
        Find investigations by status.

        Args:
            status: Investigation status (pending, in_progress, completed, failed)
            limit: Maximum number of results

        Returns:
            List of investigations
        """
        return (
            self.db.query(Investigation)
            .filter(Investigation.status == status)
            .order_by(desc(Investigation.created_at))
            .limit(limit)
            .all()
        )

    def find_high_risk(
        self, risk_threshold: float = 0.8, limit: int = 100
    ) -> List[Investigation]:
        """
        Find high-risk investigations.

        Args:
            risk_threshold: Minimum risk score
            limit: Maximum number of results

        Returns:
            List of high-risk investigations
        """
        return (
            self.db.query(Investigation)
            .filter(
                and_(
                    Investigation.risk_score >= risk_threshold,
                    Investigation.status == "completed",
                )
            )
            .order_by(desc(Investigation.risk_score))
            .limit(limit)
            .all()
        )

    def find_recent(self, days: int = 7, limit: int = 100) -> List[Investigation]:
        """
        Find recent investigations.

        Args:
            days: Number of days to look back
            limit: Maximum number of results

        Returns:
            List of recent investigations
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        return (
            self.db.query(Investigation)
            .filter(Investigation.created_at >= cutoff_date)
            .order_by(desc(Investigation.created_at))
            .limit(limit)
            .all()
        )

    def find_failed(self, limit: int = 100) -> List[Investigation]:
        """
        Find failed investigations.

        Args:
            limit: Maximum number of results

        Returns:
            List of failed investigations
        """
        return self.find_by_status("failed", limit=limit)

    def find_pending(self, limit: int = 100) -> List[Investigation]:
        """
        Find pending investigations.

        Args:
            limit: Maximum number of results

        Returns:
            List of pending investigations
        """
        return self.find_by_status("pending", limit=limit)

    def create(self, investigation: Investigation) -> Investigation:
        """
        Create a new investigation.

        Args:
            investigation: Investigation to create

        Returns:
            Created investigation
        """
        self.db.add(investigation)
        self.db.commit()
        self.db.refresh(investigation)
        return investigation

    def update(self, investigation: Investigation) -> Investigation:
        """
        Update an investigation.

        Args:
            investigation: Investigation to update

        Returns:
            Updated investigation
        """
        self.db.commit()
        self.db.refresh(investigation)
        return investigation

    def delete(self, investigation_id: str) -> bool:
        """
        Delete an investigation by ID.

        Args:
            investigation_id: Investigation ID

        Returns:
            True if deleted, False if not found
        """
        investigation = self.find_by_id(investigation_id)
        if investigation:
            self.db.delete(investigation)
            self.db.commit()
            return True
        return False

    def count(self, status: Optional[str] = None) -> int:
        """
        Count investigations with optional status filter.

        Args:
            status: Filter by status (optional)

        Returns:
            Total count
        """
        query = self.db.query(Investigation)
        if status:
            query = query.filter(Investigation.status == status)
        return query.count()

    def get_statistics(self, days: int = 30) -> dict:
        """
        Get investigation statistics for the past N days.

        Args:
            days: Number of days to analyze

        Returns:
            Dictionary with statistics
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)

        total = (
            self.db.query(func.count(Investigation.id))
            .filter(Investigation.created_at >= cutoff_date)
            .scalar()
        )

        by_status = (
            self.db.query(Investigation.status, func.count(Investigation.id))
            .filter(Investigation.created_at >= cutoff_date)
            .group_by(Investigation.status)
            .all()
        )

        high_risk_count = (
            self.db.query(func.count(Investigation.id))
            .filter(
                and_(
                    Investigation.created_at >= cutoff_date,
                    Investigation.risk_score >= 0.8,
                )
            )
            .scalar()
        )

        avg_risk_score = (
            self.db.query(func.avg(Investigation.risk_score))
            .filter(
                and_(
                    Investigation.created_at >= cutoff_date,
                    Investigation.risk_score.isnot(None),
                )
            )
            .scalar()
        )

        return {
            "total": total or 0,
            "by_status": {status: count for status, count in by_status},
            "high_risk_count": high_risk_count or 0,
            "average_risk_score": float(avg_risk_score) if avg_risk_score else 0.0,
        }
