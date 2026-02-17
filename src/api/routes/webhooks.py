"""
Webhook Endpoints for n8n Integration.

Handles webhook callbacks from n8n workflows.
"""

import logging
from typing import Dict, List

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from src.agents import run_investigation

logger = logging.getLogger(__name__)

router = APIRouter()


class WebhookInvestigationRequest(BaseModel):
    """Webhook investigation request from n8n."""

    investigation_id: str = Field(..., description="Investigation ID")
    account_id: str = Field(..., description="Account ID")
    transaction_ids: List[str] = Field(..., description="Transaction IDs")
    trigger_reason: str = Field(..., description="Trigger reason")
    callback_url: str = Field(None, description="Callback URL for results")


@router.post("/investigate")
async def investigate_webhook(
    request: WebhookInvestigationRequest,
    background_tasks: BackgroundTasks,
) -> Dict:
    """
    Webhook endpoint for triggering investigations from n8n.

    This endpoint is called by n8n workflows to start investigations.

    Args:
        request: Investigation request
        background_tasks: FastAPI background tasks

    Returns:
        Acknowledgment response
    """
    logger.info(
        f"[Webhook] Received investigation request: {request.investigation_id}, "
        f"account={request.account_id}"
    )

    # Validate request
    if not request.account_id or not request.transaction_ids:
        raise HTTPException(
            status_code=400,
            detail="account_id and transaction_ids are required",
        )

    # Start background investigation
    background_tasks.add_task(
        _run_investigation_with_callback,
        investigation_id=request.investigation_id,
        account_id=request.account_id,
        transaction_ids=request.transaction_ids,
        trigger_reason=request.trigger_reason,
        callback_url=request.callback_url,
    )

    return {
        "status": "accepted",
        "investigation_id": request.investigation_id,
        "message": "Investigation started",
    }


async def _run_investigation_with_callback(
    investigation_id: str,
    account_id: str,
    transaction_ids: List[str],
    trigger_reason: str,
    callback_url: str = None,
):
    """
    Run investigation and send results to callback URL.

    Args:
        investigation_id: Investigation ID
        account_id: Account ID
        transaction_ids: Transaction IDs
        trigger_reason: Trigger reason
        callback_url: Optional callback URL
    """
    try:
        logger.info(f"[Webhook] Running investigation: {investigation_id}")

        # Run investigation
        final_state = run_investigation(
            investigation_id=investigation_id,
            account_id=account_id,
            transaction_ids=transaction_ids,
            trigger_reason=trigger_reason,
            with_checkpointer=False,
        )

        # Prepare callback payload
        payload = {
            "investigation_id": investigation_id,
            "status": final_state.get("status"),
            "risk_level": final_state.get("risk_level"),
            "risk_score": final_state.get("risk_score"),
            "triage_decision": final_state.get("triage_decision"),
            "violations_count": len(final_state.get("policy_violations", [])),
            "patterns_count": len(final_state.get("suspicious_patterns", [])),
            "guardrail_passed": final_state.get("guardrail_passed"),
            "confidence_score": final_state.get("confidence_score"),
            "completed_at": final_state.get("completed_at"),
        }

        # Send callback if URL provided
        if callback_url:
            import httpx

            async with httpx.AsyncClient() as client:
                try:
                    response = await client.post(callback_url, json=payload, timeout=10.0)
                    logger.info(
                        f"[Webhook] Callback sent: {callback_url}, "
                        f"status={response.status_code}"
                    )
                except Exception as e:
                    logger.error(f"[Webhook] Callback failed: {e}")

        logger.info(
            f"[Webhook] Investigation complete: {investigation_id}, "
            f"status={final_state.get('status')}"
        )

    except Exception as e:
        logger.error(f"[Webhook] Investigation failed: {investigation_id}, error={e}")

        # Send error callback if URL provided
        if callback_url:
            import httpx

            error_payload = {
                "investigation_id": investigation_id,
                "status": "failed",
                "error": str(e),
            }

            async with httpx.AsyncClient() as client:
                try:
                    await client.post(callback_url, json=error_payload, timeout=10.0)
                except Exception as callback_error:
                    logger.error(f"[Webhook] Error callback failed: {callback_error}")


@router.post("/alert")
async def alert_webhook(payload: Dict) -> Dict:
    """
    Webhook endpoint for receiving alerts from external systems.

    This can be used by monitoring systems to trigger investigations
    based on alerts.

    Args:
        payload: Alert payload

    Returns:
        Acknowledgment response
    """
    logger.info(f"[Webhook] Received alert: {payload}")

    # TODO: Process alert and potentially trigger investigation

    return {
        "status": "received",
        "message": "Alert processed",
    }
