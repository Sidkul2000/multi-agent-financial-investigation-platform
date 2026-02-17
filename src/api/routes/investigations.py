"""
Investigation Management Endpoints.

CRUD operations for financial investigations.
"""

import logging
import uuid
from datetime import datetime
from typing import Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import BaseModel, Field

from src.agents import run_investigation

logger = logging.getLogger(__name__)

router = APIRouter()

# In-memory storage (replace with database in production)
_investigations_store: Dict[str, Dict] = {}


# Request/Response Models
class CreateInvestigationRequest(BaseModel):
    """Request to create new investigation."""

    account_id: str = Field(..., description="Account ID to investigate")
    transaction_ids: List[str] = Field(..., description="Transaction IDs to investigate")
    trigger_reason: str = Field(..., description="Reason investigation was triggered")
    investigation_type: Optional[str] = Field(None, description="Type of investigation")


class InvestigationResponse(BaseModel):
    """Investigation response."""

    investigation_id: str = Field(..., description="Investigation ID")
    account_id: str = Field(..., description="Account ID")
    transaction_ids: List[str] = Field(..., description="Transaction IDs")
    trigger_reason: str = Field(..., description="Trigger reason")
    status: str = Field(..., description="Investigation status")
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: Optional[str] = Field(None, description="Update timestamp")
    completed_at: Optional[str] = Field(None, description="Completion timestamp")
    risk_level: Optional[str] = Field(None, description="Risk level")
    risk_score: Optional[float] = Field(None, description="Risk score 0-1")


class InvestigationListResponse(BaseModel):
    """List of investigations."""

    investigations: List[InvestigationResponse] = Field(..., description="Investigations")
    total: int = Field(..., description="Total count")
    page: int = Field(..., description="Current page")
    page_size: int = Field(..., description="Page size")


class ComplianceActionRequest(BaseModel):
    """Request to record a compliance decision on an investigation."""

    action_type: str = Field(
        ...,
        description="One of: file_sar, freeze_account, close_no_action, escalate, request_info",
    )
    notes: str = Field(default="", description="Officer notes")
    officer_name: str = Field(default="", description="Name of officer recording the decision")


class InvestigationDetailResponse(InvestigationResponse):
    """Detailed investigation response."""

    triage_decision: Optional[str] = None
    triage_priority: Optional[str] = None
    suspicious_patterns: Optional[List[Dict]] = None
    policy_violations: Optional[List[Dict]] = None
    guardrail_passed: Optional[bool] = None
    guardrail_checks: Optional[List[Dict]] = None  # All 6 validation check results
    confidence_score: Optional[float] = None
    evidence_quality: Optional[str] = None
    investigation_type: Optional[str] = None
    final_report: Optional[Dict] = None
    error_message: Optional[str] = None
    compliance_action: Optional[Dict] = None
    # Execution metrics
    total_tokens: Optional[int] = None
    total_cost: Optional[float] = None
    # Agent execution details for workflow viewer
    agent_history: Optional[List[Dict]] = None
    llm_calls: Optional[List[Dict]] = None
    tool_calls: Optional[List[Dict]] = None
    rag_retrievals: Optional[List[Dict]] = None


# Background task to run investigation
def run_investigation_background(
    investigation_id: str,
    account_id: str,
    transaction_ids: List[str],
    trigger_reason: str,
):
    """
    Background task to run investigation.

    Args:
        investigation_id: Investigation ID
        account_id: Account ID
        transaction_ids: Transaction IDs
        trigger_reason: Trigger reason
    """
    try:
        logger.info(f"[API] Starting background investigation: {investigation_id}")

        # Update status to running
        if investigation_id in _investigations_store:
            _investigations_store[investigation_id]["status"] = "running"
            _investigations_store[investigation_id]["updated_at"] = datetime.utcnow().isoformat()

        # Run investigation
        final_state = run_investigation(
            investigation_id=investigation_id,
            account_id=account_id,
            transaction_ids=transaction_ids,
            trigger_reason=trigger_reason,
            with_checkpointer=False,
        )

        # Update stored investigation with results
        if investigation_id in _investigations_store:
            completed_at = final_state.get("completed_at") or datetime.utcnow().isoformat()
            _investigations_store[investigation_id].update({
                "status": final_state.get("status", "completed"),
                "updated_at": datetime.utcnow().isoformat(),
                "completed_at": completed_at,
                "risk_level": final_state.get("risk_level"),
                "risk_score": final_state.get("risk_score"),
                "triage_decision": final_state.get("triage_decision"),
                "triage_priority": final_state.get("triage_priority"),
                "investigation_type": final_state.get("investigation_type"),
                "suspicious_patterns": final_state.get("suspicious_patterns", []),
                "policy_violations": final_state.get("policy_violations", []),
                "guardrail_passed": final_state.get("guardrail_passed"),
                "guardrail_checks": final_state.get("guardrail_checks"),
                "confidence_score": final_state.get("confidence_score"),
                "evidence_quality": final_state.get("evidence_quality"),
                "final_report": final_state.get("final_report"),
                "error_message": final_state.get("error_message"),
                "total_tokens": final_state.get("total_tokens", 0),
                "total_cost": final_state.get("total_cost", 0.0),
                # Agent execution details for workflow viewer
                "agent_history": final_state.get("agent_history", []),
                "llm_calls": final_state.get("llm_calls", []),
                "tool_calls": final_state.get("tool_calls", []),
                "rag_retrievals": final_state.get("rag_retrievals", []),
                "full_state": final_state,
            })

        logger.info(
            f"[API] Background investigation complete: {investigation_id}, "
            f"status={final_state.get('status')}"
        )

    except Exception as e:
        logger.error(f"[API] Background investigation failed: {investigation_id}, error={e}")

        # Update status to failed
        if investigation_id in _investigations_store:
            _investigations_store[investigation_id].update({
                "status": "failed",
                "updated_at": datetime.utcnow().isoformat(),
                "error_message": str(e),
            })


@router.post("/investigations", response_model=InvestigationResponse, status_code=201)
async def create_investigation(
    request: CreateInvestigationRequest,
    background_tasks: BackgroundTasks,
) -> InvestigationResponse:
    """
    Create new investigation.

    Args:
        request: Investigation request
        background_tasks: FastAPI background tasks

    Returns:
        Investigation response
    """
    # Generate investigation ID
    investigation_id = f"INV-{uuid.uuid4().hex[:8].upper()}"

    logger.info(
        f"[API] Creating investigation: {investigation_id}, "
        f"account={request.account_id}"
    )

    # Create investigation record
    now = datetime.utcnow().isoformat()
    investigation = {
        "investigation_id": investigation_id,
        "account_id": request.account_id,
        "transaction_ids": request.transaction_ids,
        "trigger_reason": request.trigger_reason,
        "investigation_type": request.investigation_type,
        "status": "pending",
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
        "risk_level": None,
        "risk_score": None,
    }

    # Store investigation
    _investigations_store[investigation_id] = investigation

    # Start background investigation
    background_tasks.add_task(
        run_investigation_background,
        investigation_id=investigation_id,
        account_id=request.account_id,
        transaction_ids=request.transaction_ids,
        trigger_reason=request.trigger_reason,
    )

    return InvestigationResponse(**investigation)


@router.get("/investigations", response_model=InvestigationListResponse)
async def list_investigations(
    status: Optional[str] = Query(None, description="Filter by status"),
    risk_level: Optional[str] = Query(None, description="Filter by risk level"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
) -> InvestigationListResponse:
    """
    List investigations with filters.

    Args:
        status: Filter by status
        risk_level: Filter by risk level
        page: Page number
        page_size: Page size

    Returns:
        List of investigations
    """
    # Get all investigations
    investigations = list(_investigations_store.values())

    # Apply filters
    if status:
        investigations = [inv for inv in investigations if inv["status"] == status]
    if risk_level:
        investigations = [inv for inv in investigations if inv.get("risk_level") == risk_level]

    # Sort by created_at (newest first)
    investigations.sort(key=lambda x: x["created_at"], reverse=True)

    # Pagination
    total = len(investigations)
    start = (page - 1) * page_size
    end = start + page_size
    investigations_page = investigations[start:end]

    return InvestigationListResponse(
        investigations=[InvestigationResponse(**inv) for inv in investigations_page],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/investigations/{investigation_id}", response_model=InvestigationDetailResponse)
async def get_investigation(investigation_id: str) -> InvestigationDetailResponse:
    """
    Get investigation by ID.

    Args:
        investigation_id: Investigation ID

    Returns:
        Investigation details

    Raises:
        HTTPException: If investigation not found
    """
    if investigation_id not in _investigations_store:
        raise HTTPException(status_code=404, detail=f"Investigation {investigation_id} not found")

    investigation = _investigations_store[investigation_id]

    return InvestigationDetailResponse(**investigation)


@router.get("/investigations/{investigation_id}/trace")
async def get_investigation_trace(investigation_id: str) -> Dict:
    """
    Get investigation execution trace.

    Args:
        investigation_id: Investigation ID

    Returns:
        Complete investigation trace

    Raises:
        HTTPException: If investigation not found
    """
    if investigation_id not in _investigations_store:
        raise HTTPException(status_code=404, detail=f"Investigation {investigation_id} not found")

    investigation = _investigations_store[investigation_id]

    # Return full state if available
    if "full_state" in investigation:
        return investigation["full_state"]

    # Otherwise return basic info
    return {
        "investigation_id": investigation_id,
        "status": investigation["status"],
        "message": "Investigation not yet completed or trace not available",
    }


@router.delete("/investigations/{investigation_id}", status_code=204)
async def delete_investigation(investigation_id: str):
    """
    Delete investigation.

    Args:
        investigation_id: Investigation ID

    Raises:
        HTTPException: If investigation not found
    """
    if investigation_id not in _investigations_store:
        raise HTTPException(status_code=404, detail=f"Investigation {investigation_id} not found")

    del _investigations_store[investigation_id]

    logger.info(f"[API] Deleted investigation: {investigation_id}")


@router.post("/investigations/{investigation_id}/actions", response_model=InvestigationDetailResponse)
async def record_compliance_action(
    investigation_id: str,
    request: ComplianceActionRequest,
) -> InvestigationDetailResponse:
    """
    Record a compliance officer decision on a completed investigation.

    Stores the action (file SAR, freeze account, close case, etc.) as part of
    the investigation audit trail.

    Args:
        investigation_id: Investigation ID
        request: Compliance action details

    Returns:
        Updated investigation with action recorded

    Raises:
        HTTPException: If investigation not found or not completed
    """
    if investigation_id not in _investigations_store:
        raise HTTPException(status_code=404, detail=f"Investigation {investigation_id} not found")

    investigation = _investigations_store[investigation_id]

    valid_actions = {"file_sar", "freeze_account", "close_no_action", "escalate", "request_info"}
    if request.action_type not in valid_actions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid action_type. Must be one of: {sorted(valid_actions)}",
        )

    # Record the compliance action
    action_record = {
        "action_type": request.action_type,
        "notes": request.notes,
        "officer_name": request.officer_name,
        "recorded_at": datetime.utcnow().isoformat(),
    }

    investigation["compliance_action"] = action_record
    investigation["updated_at"] = datetime.utcnow().isoformat()

    logger.info(
        f"[API] Compliance action recorded: {investigation_id}, "
        f"action={request.action_type}, officer={request.officer_name}"
    )

    return InvestigationDetailResponse(**investigation)
