"""
Tool execution framework for investigation agents.

LLMs generate tool calls as JSON → Executor validates → Tools execute.
This sandbox pattern prevents LLMs from directly executing code.
"""

from .base import BaseTool, ToolResult
from .executor import ToolExecutor
from .registry import ToolRegistry

__all__ = ["BaseTool", "ToolResult", "ToolExecutor", "ToolRegistry"]
