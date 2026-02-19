"""
Base agent class for all investigation agents.

Provides common functionality: LLM integration, tool execution, logging.
"""

import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional

from src.config import settings
from src.models.llm import create_llm
from src.observability.langfuse_client import LLMObserver
from src.tools import ToolExecutor

from .state import InvestigationState

logger = logging.getLogger(__name__)

# Fields that use operator.add in InvestigationState.
# LangGraph merges these by ADDING the returned list to the existing accumulated list.
# Nodes must therefore return ONLY the NEW items — never the full accumulated list.
_ACCUMULATOR_FIELDS = frozenset({
    "suspicious_patterns", "policy_violations", "compliance_citations",
    "regulatory_concerns", "risk_factors", "guardrail_violations",
    "recommendations", "next_steps", "agent_history", "tool_calls",
    "llm_calls", "errors", "evidence", "citations", "rag_retrievals",
})


class BaseAgent(ABC):
    """
    Base class for all investigation agents.

    Provides:
    - LLM integration (Gemini / OpenAI / Groq — set via LLM_PROVIDER env var)
    - Automatic retry with exponential backoff on rate-limit errors
    - Tool execution
    - State updates
    - Logging and telemetry
    """

    def __init__(
        self,
        name: str,
        description: str,
        tools: Optional[List] = None,
        temperature: float = 0.0,
    ):
        """
        Initialize agent.

        Args:
            name: Agent name
            description: Agent description
            tools: List of tools available to this agent
            temperature: LLM temperature (0 for deterministic)
        """
        self.name = name
        self.description = description
        self.temperature = temperature
        self._investigation_id: Optional[str] = None  # set on first execute() call

        # Initialize LLM via provider factory (supports Gemini, OpenAI, Groq)
        self.llm = create_llm(temperature=temperature)
        logger.info(f"Agent '{name}' using LLM: provider={settings.llm_provider}, model={settings.llm_model}")

        # Initialize tool executor
        self.tool_executor = ToolExecutor(tools=tools or [])

        # Per-execution buffers — flushed into state on every node exit
        self._pending_tool_calls: List[Dict[str, Any]] = []
        self._pending_llm_calls: List[Dict[str, Any]] = []

        logger.info(f"Initialized agent: {name}")

    @abstractmethod
    def execute(self, state: InvestigationState) -> InvestigationState:
        """
        Execute agent logic and update state.

        This is the main entry point called by LangGraph.

        Args:
            state: Current investigation state

        Returns:
            Updated investigation state
        """
        pass

    def _log_execution(
        self,
        state: InvestigationState,
        action: str,
        details=None,
    ) -> Dict[str, Any]:
        """
        Log agent execution for audit trail.

        Args:
            state: Current state
            action: Action being performed
            details: Optional action details

        Returns:
            Log entry
        """
        log_entry = {
            "agent": self.name,
            "action": action,
            "timestamp": datetime.utcnow().isoformat(),
            "details": details or {},
        }

        logger.info(f"[{self.name}] {action}: {details}")
        return log_entry

    def _update_state_with_execution(
        self,
        state: InvestigationState,
        updates: Dict[str, Any],
        summary: str = "",
    ) -> InvestigationState:
        """
        Update state with execution metadata.

        Args:
            state: Current state
            updates: State updates
            summary: Human-readable one-line summary of what the agent produced

        Returns:
            Updated state
        """
        # Keep investigation_id in sync for Langfuse tracing
        self._investigation_id = state.get("investigation_id")

        # Add agent execution log with meaningful summary
        execution_log = self._log_execution(
            state,
            action="execute",
            details=summary if summary else f"Updated: {', '.join(updates.keys())}",
        )

        # Build the returned state:
        # - Scalar/dict fields: carry forward from state, then apply updates
        # - Accumulator fields (operator.add): reset to [] so LangGraph only
        #   receives the NEW delta items; it merges via operator.add automatically.
        new_state = {}
        for key, value in state.items():
            if key in _ACCUMULATOR_FIELDS:
                new_state[key] = []  # will be filled with only new items below
            else:
                new_state[key] = value

        new_state.update(updates)

        # Return only THIS execution's log entry; LangGraph appends to history
        new_state["agent_history"] = [execution_log]
        new_state["current_agent"] = self.name

        # Flush pending tool/llm call buffers (only THIS agent's calls for this run)
        new_state["tool_calls"] = list(self._pending_tool_calls)
        new_state["llm_calls"] = list(self._pending_llm_calls)
        self._pending_tool_calls = []
        self._pending_llm_calls = []

        return new_state

    def _make_error_state(
        self,
        state: InvestigationState,
        error: Exception,
        extra_updates: Optional[Dict[str, Any]] = None,
    ) -> InvestigationState:
        """
        Build a minimal error state that is safe to return from a LangGraph node.

        Resets all operator.add accumulators to [] (so LangGraph doesn't re-add
        the already-accumulated items) and appends only this error entry.
        """
        new_state = {}
        for key, value in state.items():
            if key in _ACCUMULATOR_FIELDS:
                new_state[key] = []
            else:
                new_state[key] = value

        if extra_updates:
            new_state.update(extra_updates)

        new_state["errors"] = [{
            "agent": self.name,
            "error": str(error),
            "type": type(error).__name__,
        }]
        new_state["current_agent"] = self.name
        # Flush buffers on error too
        new_state["tool_calls"] = list(self._pending_tool_calls)
        new_state["llm_calls"] = list(self._pending_llm_calls)
        self._pending_tool_calls = []
        self._pending_llm_calls = []
        return new_state

    def _call_llm(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
    ) -> str:
        """
        Call LLM with messages.

        Args:
            messages: Chat messages
            system_prompt: Optional system prompt

        Returns:
            LLM response text
        """
        # Add system message if provided
        if system_prompt:
            messages = [{"role": "system", "content": system_prompt}] + messages

        # Convert to LangChain format
        from langchain_core.messages import HumanMessage, SystemMessage

        lc_messages = []
        for msg in messages:
            if msg["role"] == "system":
                lc_messages.append(SystemMessage(content=msg["content"]))
            else:
                lc_messages.append(HumanMessage(content=msg["content"]))

        # Call LLM with latency tracking
        t0 = time.time()
        response = self.llm.invoke(lc_messages)
        latency_ms = (time.time() - t0) * 1000

        # Extract token usage from response metadata (provider-dependent)
        tokens_prompt = tokens_completion = None
        usage = getattr(response, "usage_metadata", None) or {}
        if usage:
            tokens_prompt = usage.get("input_tokens") or usage.get("prompt_tokens")
            tokens_completion = usage.get("output_tokens") or usage.get("completion_tokens")

        # Send to Langfuse if configured
        try:
            observer = LLMObserver(
                investigation_id=self._investigation_id or "unknown",
                agent_name=self.name,
            )
            if observer.client:
                observer.log_llm_call(
                    model=settings.llm_model,
                    messages=[{"role": m.type, "content": m.content} for m in lc_messages],
                    response=response.content,
                    temperature=self.temperature,
                    tokens_prompt=tokens_prompt,
                    tokens_completion=tokens_completion,
                    latency_ms=latency_ms,
                    metadata={"agent": self.name},
                )
        except Exception as lf_err:
            logger.debug(f"[{self.name}] Langfuse logging skipped: {lf_err}")

        # Record LLM call in buffer — full prompt + response for "Show Thinking"
        total_tokens = (tokens_prompt or 0) + (tokens_completion or 0)
        # Use last human message as prompt (truncated to 4000 chars)
        last_user = next((m.content for m in reversed(lc_messages) if hasattr(m, "type") and m.type == "human"), "")
        self._pending_llm_calls.append({
            "agent": self.name,
            "prompt": last_user[:4000],
            "response": response.content[:4000],
            "tokens": total_tokens if total_tokens else None,
            "latency_ms": round(latency_ms),
            "timestamp": datetime.utcnow().isoformat(),
        })

        return response.content

    def _execute_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Any:
        """
        Execute a tool.

        Args:
            tool_name: Name of tool to execute
            arguments: Tool arguments

        Returns:
            Tool result
        """
        result = self.tool_executor.execute(tool_name, arguments)

        if result.success:
            logger.info(f"[{self.name}] Tool '{tool_name}' executed successfully")
            # Record call in buffer for state flush
            self._pending_tool_calls.append({
                "agent": self.name,
                "tool": tool_name,
                "arguments": arguments,
                "result": result.result,
                "timestamp": datetime.utcnow().isoformat(),
            })
            return result.result
        else:
            logger.error(f"[{self.name}] Tool '{tool_name}' failed: {result.error}")
            raise Exception(f"Tool execution failed: {result.error}")

    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """
        Robustly extract and parse the first JSON object from an LLM response.

        Handles:
        - Markdown code fences (```json ... ```)
        - Extra text / explanation after the closing brace
        - Whitespace / preamble before the opening brace

        Args:
            response: Raw LLM response string

        Returns:
            Parsed dict

        Raises:
            ValueError: If no complete JSON object is found
        """
        import json as _json

        text = response.strip()

        # Strip markdown code fences
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        # Find the first '{' and count braces to locate the matching '}'
        start = text.find("{")
        if start == -1:
            raise ValueError("No JSON object found in LLM response")

        depth = 0
        in_string = False
        escape_next = False
        for i, ch in enumerate(text[start:], start):
            if escape_next:
                escape_next = False
                continue
            if ch == "\\" and in_string:
                escape_next = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return _json.loads(text[start : i + 1])

        raise ValueError("Incomplete JSON object in LLM response")

    def _format_tool_schemas(self) -> str:
        """
        Format tool schemas for LLM context.

        Returns:
            Formatted tool schemas
        """
        schemas = self.tool_executor.get_tools_schema()
        if not schemas:
            return "No tools available."

        formatted = "Available tools:\n\n"
        for schema in schemas:
            formatted += f"- {schema['name']}: {schema['description']}\n"
            formatted += f"  Parameters: {schema['parameters']}\n\n"

        return formatted
