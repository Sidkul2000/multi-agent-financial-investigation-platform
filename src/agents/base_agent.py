"""
Base agent class for all investigation agents.

Provides common functionality: LLM integration, tool execution, logging.
"""

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional

from src.config import settings
from src.models.llm import create_llm
from src.tools import ToolExecutor

from .state import InvestigationState

logger = logging.getLogger(__name__)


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

        # Initialize LLM via provider factory (supports Gemini, OpenAI, Groq)
        self.llm = create_llm(temperature=temperature)
        logger.info(f"Agent '{name}' using LLM: provider={settings.llm_provider}, model={settings.llm_model}")

        # Initialize tool executor
        self.tool_executor = ToolExecutor(tools=tools or [])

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
        # Add agent execution log with meaningful summary
        execution_log = self._log_execution(
            state,
            action="execute",
            details=summary if summary else f"Updated: {', '.join(updates.keys())}",
        )

        # Merge updates with state
        new_state = state.copy()
        new_state.update(updates)

        # Append to agent history
        if "agent_history" not in new_state:
            new_state["agent_history"] = []
        new_state["agent_history"].append(execution_log)

        # Update current agent
        new_state["current_agent"] = self.name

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

        # Call LLM
        response = self.llm.invoke(lc_messages)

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
            return result.result
        else:
            logger.error(f"[{self.name}] Tool '{tool_name}' failed: {result.error}")
            raise Exception(f"Tool execution failed: {result.error}")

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
