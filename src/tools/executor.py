"""
Tool executor with sandbox validation.

LLMs generate JSON → Executor validates → Tools execute.
"""

import logging
from typing import Any, Dict, List, Optional

from .base import BaseTool, ToolResult

logger = logging.getLogger(__name__)


class ToolExecutionError(Exception):
    """Raised when tool execution fails."""

    pass


class ToolExecutor:
    """
    Executes tools with validation and error handling.

    Maintains the tool execution sandbox - LLMs never directly execute tools.
    All tool calls go through validation and logging.
    """

    def __init__(self, tools: Optional[List[BaseTool]] = None):
        """
        Initialize tool executor.

        Args:
            tools: List of available tools
        """
        self.tools: Dict[str, BaseTool] = {}
        if tools:
            for tool in tools:
                self.register_tool(tool)

        self.execution_log: List[Dict[str, Any]] = []

    def register_tool(self, tool: BaseTool) -> None:
        """
        Register a tool for execution.

        Args:
            tool: Tool instance to register
        """
        if tool.name in self.tools:
            logger.warning(f"Tool '{tool.name}' already registered, overwriting")

        self.tools[tool.name] = tool
        logger.info(f"Registered tool: {tool.name}")

    def unregister_tool(self, tool_name: str) -> bool:
        """
        Unregister a tool.

        Args:
            tool_name: Name of tool to unregister

        Returns:
            True if tool was unregistered, False if not found
        """
        if tool_name in self.tools:
            del self.tools[tool_name]
            logger.info(f"Unregistered tool: {tool_name}")
            return True
        return False

    def get_tool(self, tool_name: str) -> Optional[BaseTool]:
        """
        Get a tool by name.

        Args:
            tool_name: Name of the tool

        Returns:
            Tool instance or None if not found
        """
        return self.tools.get(tool_name)

    def list_tools(self) -> List[str]:
        """
        Get list of registered tool names.

        Returns:
            List of tool names
        """
        return list(self.tools.keys())

    def get_tools_schema(self) -> List[Dict[str, Any]]:
        """
        Get schemas for all registered tools.

        This is used to provide context to LLMs about available tools.

        Returns:
            List of tool schemas
        """
        return [tool.get_schema() for tool in self.tools.values()]

    def execute(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        log_execution: bool = True,
    ) -> ToolResult:
        """
        Execute a tool with given arguments.

        This is the main entry point for tool execution. It:
        1. Validates the tool exists
        2. Validates arguments via Pydantic schema
        3. Executes the tool
        4. Logs the execution
        5. Returns the result

        Args:
            tool_name: Name of tool to execute
            arguments: Tool arguments (will be validated)
            log_execution: Whether to log this execution

        Returns:
            ToolResult with execution outcome
        """
        # Check if tool exists
        tool = self.get_tool(tool_name)
        if not tool:
            error_msg = f"Tool '{tool_name}' not found. Available tools: {self.list_tools()}"
            logger.error(error_msg)
            return ToolResult(
                success=False,
                error=error_msg,
                metadata={"tool_name": tool_name, "available_tools": self.list_tools()},
            )

        logger.info(f"Executing tool: {tool_name} with args: {arguments}")

        # Execute tool (validation happens inside tool.execute())
        result = tool.execute(**arguments)

        # Log execution
        if log_execution:
            execution_record = {
                "tool_name": tool_name,
                "arguments": arguments,
                "success": result.success,
                "error": result.error,
                "metadata": result.metadata,
            }
            self.execution_log.append(execution_record)

        if result.success:
            logger.info(f"Tool '{tool_name}' executed successfully")
        else:
            logger.error(f"Tool '{tool_name}' execution failed: {result.error}")

        return result

    def execute_batch(
        self,
        tool_calls: List[Dict[str, Any]],
    ) -> List[ToolResult]:
        """
        Execute multiple tool calls in sequence.

        Args:
            tool_calls: List of tool calls, each with 'tool' and 'arguments' keys

        Returns:
            List of ToolResults
        """
        results = []
        for i, call in enumerate(tool_calls):
            tool_name = call.get("tool")
            arguments = call.get("arguments", {})

            if not tool_name:
                logger.error(f"Tool call {i} missing 'tool' field")
                results.append(
                    ToolResult(
                        success=False,
                        error="Missing 'tool' field in tool call",
                    )
                )
                continue

            result = self.execute(tool_name, arguments)
            results.append(result)

        return results

    def get_execution_log(self) -> List[Dict[str, Any]]:
        """
        Get the execution log.

        Returns:
            List of execution records
        """
        return self.execution_log.copy()

    def clear_execution_log(self) -> None:
        """Clear the execution log."""
        self.execution_log = []
        logger.info("Cleared execution log")

    def get_stats(self) -> Dict[str, Any]:
        """
        Get executor statistics.

        Returns:
            Dictionary with execution statistics
        """
        total_executions = len(self.execution_log)
        successful = sum(1 for record in self.execution_log if record["success"])
        failed = total_executions - successful

        tool_usage = {}
        for record in self.execution_log:
            tool_name = record["tool_name"]
            tool_usage[tool_name] = tool_usage.get(tool_name, 0) + 1

        return {
            "total_executions": total_executions,
            "successful": successful,
            "failed": failed,
            "success_rate": successful / total_executions if total_executions > 0 else 0,
            "registered_tools": len(self.tools),
            "tool_usage": tool_usage,
        }
