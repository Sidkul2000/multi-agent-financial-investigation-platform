"""
LangGraph orchestration for multi-agent investigation pipeline.

Implements state machine with conditional routing between agents.
"""

import logging
from datetime import datetime
from typing import Literal, Optional

from langgraph.graph import END, StateGraph

from src.config import settings

# Optional PostgreSQL checkpoint support
try:
    from langgraph.checkpoint.postgres import PostgresSaver
    POSTGRES_AVAILABLE = True
except ImportError:
    PostgresSaver = None
    POSTGRES_AVAILABLE = False
    logging.warning("[Graph] PostgreSQL checkpointing not available - using in-memory only")

from .guardrail_agent import GuardrailAgent
from .policy_agent import PolicyAgent
from .report_agent import ReportAgent
from .research_agent import ResearchAgent
from .risk_agent import RiskAgent
from .state import InvestigationState
from .triage_agent import TriageAgent

logger = logging.getLogger(__name__)


class InvestigationGraph:
    """
    LangGraph-based investigation pipeline.

    Flow:
    1. Triage → decide if investigation should proceed
    2. Research → collect evidence using tools
    3. Policy → check compliance violations via RAG
    4. Risk → calculate risk scores
    5. Guardrail → validate quality and safety
    6. Report → generate final report

    Conditional routing:
    - If triage dismisses → skip to report
    - If guardrails fail critically → retry or abort
    """

    def __init__(self):
        """Initialize investigation graph."""
        # Initialize agents
        self.triage_agent = TriageAgent()
        self.research_agent = ResearchAgent()
        self.policy_agent = PolicyAgent()
        self.risk_agent = RiskAgent()
        self.guardrail_agent = GuardrailAgent()
        self.report_agent = ReportAgent()

        # Build graph
        self.graph = self._build_graph()

        logger.info("Initialized InvestigationGraph with 6 agents")

    def _build_graph(self) -> StateGraph:
        """Build LangGraph state machine."""
        # Create graph with InvestigationState
        workflow = StateGraph(InvestigationState)

        # Add nodes (agents)
        workflow.add_node("triage", self._triage_node)
        workflow.add_node("research", self._research_node)
        workflow.add_node("policy", self._policy_node)
        workflow.add_node("risk", self._risk_node)
        workflow.add_node("guardrail", self._guardrail_node)
        workflow.add_node("report", self._report_node)

        # Set entry point
        workflow.set_entry_point("triage")

        # Add edges with conditional routing
        # Triage → Research (if investigate) OR Report (if dismiss)
        workflow.add_conditional_edges(
            "triage",
            self._should_investigate,
            {
                "investigate": "research",
                "dismiss": "report",
            },
        )

        # Research → Policy (always)
        workflow.add_edge("research", "policy")

        # Policy → Risk (always)
        workflow.add_edge("policy", "risk")

        # Risk → Guardrail (always)
        workflow.add_edge("risk", "guardrail")

        # Guardrail → Report (if pass) OR END (if critical failure)
        workflow.add_conditional_edges(
            "guardrail",
            self._check_guardrails,
            {
                "pass": "report",
                "fail": END,  # Critical failure, abort
            },
        )

        # Report → END (always)
        workflow.add_edge("report", END)

        return workflow

    def _triage_node(self, state: InvestigationState) -> InvestigationState:
        """Triage agent node."""
        logger.info(f"[Graph] Executing triage node for {state['investigation_id']}")
        if not state.get("started_at"):
            state["started_at"] = datetime.utcnow().isoformat()
        state["status"] = "in_progress"
        return self.triage_agent.execute(state)

    def _research_node(self, state: InvestigationState) -> InvestigationState:
        """Research agent node."""
        logger.info(f"[Graph] Executing research node for {state['investigation_id']}")
        return self.research_agent.execute(state)

    def _policy_node(self, state: InvestigationState) -> InvestigationState:
        """Policy agent node."""
        logger.info(f"[Graph] Executing policy node for {state['investigation_id']}")
        return self.policy_agent.execute(state)

    def _risk_node(self, state: InvestigationState) -> InvestigationState:
        """Risk agent node."""
        logger.info(f"[Graph] Executing risk node for {state['investigation_id']}")
        return self.risk_agent.execute(state)

    def _guardrail_node(self, state: InvestigationState) -> InvestigationState:
        """Guardrail agent node."""
        logger.info(f"[Graph] Executing guardrail node for {state['investigation_id']}")
        return self.guardrail_agent.execute(state)

    def _report_node(self, state: InvestigationState) -> InvestigationState:
        """Report agent node."""
        logger.info(f"[Graph] Executing report node for {state['investigation_id']}")
        return self.report_agent.execute(state)

    def _should_investigate(
        self, state: InvestigationState
    ) -> Literal["investigate", "dismiss"]:
        """
        Conditional routing after triage.

        Returns:
            "investigate" - proceed with full investigation
            "dismiss" - skip to report (low priority)
        """
        triage_decision = state.get("triage_decision", "investigate")
        triage_priority = state.get("triage_priority", "medium")

        logger.info(
            f"[Graph] Triage decision: {triage_decision}, priority: {triage_priority}"
        )

        # If dismissed or very low priority, skip investigation
        if triage_decision == "dismiss" or triage_priority == "low":
            logger.info("[Graph] Skipping investigation, routing to report")
            return "dismiss"

        # Otherwise, proceed with investigation
        logger.info("[Graph] Proceeding with investigation")
        return "investigate"

    def _check_guardrails(self, state: InvestigationState) -> Literal["pass", "fail"]:
        """
        Conditional routing after guardrails.

        Returns:
            "pass" - guardrails passed, proceed to report
            "fail" - critical guardrail failure, abort
        """
        guardrail_passed = state.get("guardrail_passed", False)
        confidence_score = state.get("confidence_score", 0.0)

        logger.info(
            f"[Graph] Guardrail result: passed={guardrail_passed}, "
            f"confidence={confidence_score:.3f}"
        )

        # Check for critical failures
        guardrail_violations = state.get("guardrail_violations", [])
        critical_violations = [
            v for v in guardrail_violations if v.get("severity") == "critical"
        ]

        if critical_violations:
            logger.error(
                f"[Graph] Critical guardrail failures detected: {len(critical_violations)}"
            )
            state["status"] = "failed"
            state["error_message"] = f"Critical guardrail failures: {len(critical_violations)}"
            return "fail"

        # If confidence too low, fail
        if confidence_score < 0.5:
            logger.error(f"[Graph] Confidence score too low: {confidence_score:.3f}")
            state["status"] = "failed"
            state["error_message"] = f"Insufficient confidence: {confidence_score:.3f}"
            return "fail"

        # Otherwise, pass to report
        logger.info("[Graph] Guardrails passed, proceeding to report")
        return "pass"

    def compile(self, checkpointer=None):
        """
        Compile graph with optional checkpointer.

        Args:
            checkpointer: LangGraph checkpointer for state persistence
                         (e.g., PostgresSaver for production)

        Returns:
            Compiled graph ready for execution
        """
        if checkpointer:
            logger.info("Compiling graph with checkpointer")
            return self.graph.compile(checkpointer=checkpointer)
        else:
            logger.info("Compiling graph without checkpointer (in-memory only)")
            return self.graph.compile()

    def invoke(
        self,
        initial_state: InvestigationState,
        config: dict = None,
        checkpointer=None,
    ) -> InvestigationState:
        """
        Execute investigation pipeline.

        Args:
            initial_state: Initial investigation state
            config: Optional LangGraph config (thread_id for checkpointing)
            checkpointer: Optional checkpointer for state persistence

        Returns:
            Final investigation state
        """
        logger.info(
            f"[Graph] Starting investigation {initial_state['investigation_id']}"
        )

        # Compile graph
        app = self.compile(checkpointer=checkpointer)

        # Execute graph
        try:
            final_state = app.invoke(initial_state, config=config)
            logger.info(
                f"[Graph] Investigation complete: {final_state['investigation_id']}, "
                f"status={final_state.get('status')}"
            )
            return final_state
        except Exception as e:
            logger.error(f"[Graph] Investigation failed: {e}")
            # Update state with error
            initial_state["status"] = "failed"
            initial_state["error_message"] = str(e)
            initial_state["completed_at"] = datetime.utcnow().isoformat()
            return initial_state

    async def ainvoke(
        self,
        initial_state: InvestigationState,
        config: dict = None,
        checkpointer=None,
    ) -> InvestigationState:
        """
        Execute investigation pipeline asynchronously.

        Args:
            initial_state: Initial investigation state
            config: Optional LangGraph config (thread_id for checkpointing)
            checkpointer: Optional checkpointer for state persistence

        Returns:
            Final investigation state
        """
        logger.info(
            f"[Graph] Starting async investigation {initial_state['investigation_id']}"
        )

        # Compile graph
        app = self.compile(checkpointer=checkpointer)

        # Execute graph asynchronously
        try:
            final_state = await app.ainvoke(initial_state, config=config)
            logger.info(
                f"[Graph] Async investigation complete: {final_state['investigation_id']}, "
                f"status={final_state.get('status')}"
            )
            return final_state
        except Exception as e:
            logger.error(f"[Graph] Async investigation failed: {e}")
            # Update state with error
            initial_state["status"] = "failed"
            initial_state["error_message"] = str(e)
            initial_state["completed_at"] = datetime.utcnow().isoformat()
            return initial_state


def create_investigation_graph(with_checkpointer: bool = False) -> InvestigationGraph:
    """
    Factory function to create investigation graph.

    Args:
        with_checkpointer: Whether to set up PostgreSQL checkpointer

    Returns:
        InvestigationGraph instance
    """
    graph = InvestigationGraph()

    if with_checkpointer:
        logger.info("Setting up PostgreSQL checkpointer")
        # Note: PostgresSaver requires connection string
        # This is configured when graph.compile() is called
        # Example usage:
        # from langgraph.checkpoint.postgres import PostgresSaver
        # checkpointer = PostgresSaver.from_conn_string(settings.database_url)
        # graph.compile(checkpointer=checkpointer)

    return graph


# Convenience function for running investigations
def run_investigation(
    investigation_id: str,
    account_id: str,
    transaction_ids: list,
    trigger_reason: str,
    with_checkpointer: bool = False,
) -> InvestigationState:
    """
    Run a complete investigation.

    Args:
        investigation_id: Unique investigation ID
        account_id: Account to investigate
        transaction_ids: Transaction IDs to investigate
        trigger_reason: Why investigation was triggered
        with_checkpointer: Whether to use PostgreSQL checkpointing

    Returns:
        Final investigation state
    """
    from .state import create_initial_state

    # Create initial state
    initial_state = create_initial_state(
        investigation_id=investigation_id,
        account_id=account_id,
        transaction_ids=transaction_ids,
        trigger_reason=trigger_reason,
    )

    # Create and run graph
    graph = create_investigation_graph(with_checkpointer=with_checkpointer)

    # Configuration for checkpointing
    config = {"configurable": {"thread_id": investigation_id}} if with_checkpointer else None

    # Setup checkpointer if needed
    checkpointer = None
    if with_checkpointer:
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            checkpointer = PostgresSaver.from_conn_string(settings.database_url)
            logger.info("PostgreSQL checkpointer initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize checkpointer: {e}")
            checkpointer = None

    # Execute investigation
    return graph.invoke(initial_state, config=config, checkpointer=checkpointer)
