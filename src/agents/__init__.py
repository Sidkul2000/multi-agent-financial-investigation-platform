"""
Multi-agent investigation system using LangGraph.

6-agent pipeline: Triage → Research → Policy → Risk → Guardrail → Report
"""

from .state import InvestigationState

__all__ = ["InvestigationState"]
