"""
Tool registry for dynamic tool discovery and loading.

Provides a central registry of all available tools for agents.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Type

from .base import BaseTool

logger = logging.getLogger(__name__)


class ToolRegistry:
    """
    Central registry for all investigation tools.

    Provides tool discovery, loading, and metadata management.
    """

    _instance = None
    _tools: Dict[str, Type[BaseTool]] = {}

    def __new__(cls):
        """Singleton pattern to ensure single registry instance."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def register(cls, tool_class: Type[BaseTool]) -> None:
        """
        Register a tool class.

        Args:
            tool_class: Tool class (not instance) to register
        """
        # Create temporary instance to get name
        temp_instance = tool_class()
        tool_name = temp_instance.name

        if tool_name in cls._tools:
            logger.warning(f"Tool '{tool_name}' already registered, overwriting")

        cls._tools[tool_name] = tool_class
        logger.info(f"Registered tool class: {tool_name}")

    @classmethod
    def unregister(cls, tool_name: str) -> bool:
        """
        Unregister a tool by name.

        Args:
            tool_name: Name of tool to unregister

        Returns:
            True if unregistered, False if not found
        """
        if tool_name in cls._tools:
            del cls._tools[tool_name]
            logger.info(f"Unregistered tool: {tool_name}")
            return True
        return False

    @classmethod
    def get_tool_class(cls, tool_name: str) -> Optional[Type[BaseTool]]:
        """
        Get a tool class by name.

        Args:
            tool_name: Name of the tool

        Returns:
            Tool class or None if not found
        """
        return cls._tools.get(tool_name)

    @classmethod
    def create_tool(cls, tool_name: str) -> Optional[BaseTool]:
        """
        Create a tool instance by name.

        Args:
            tool_name: Name of the tool

        Returns:
            Tool instance or None if not found
        """
        tool_class = cls.get_tool_class(tool_name)
        if tool_class:
            return tool_class()
        return None

    @classmethod
    def list_tools(cls) -> List[str]:
        """
        Get list of all registered tool names.

        Returns:
            List of tool names
        """
        return list(cls._tools.keys())

    @classmethod
    def get_all_tools(cls) -> List[BaseTool]:
        """
        Create instances of all registered tools.

        Returns:
            List of tool instances
        """
        return [tool_class() for tool_class in cls._tools.values()]

    @classmethod
    def get_tools_by_category(cls, category: str) -> List[BaseTool]:
        """
        Get tools by category (if tools have category metadata).

        Args:
            category: Tool category

        Returns:
            List of tools in that category
        """
        tools = []
        for tool_class in cls._tools.values():
            tool = tool_class()
            if hasattr(tool, "category") and tool.category == category:
                tools.append(tool)
        return tools

    @classmethod
    def clear(cls) -> None:
        """Clear all registered tools."""
        cls._tools = {}
        logger.info("Cleared tool registry")

    @classmethod
    def get_registry_stats(cls) -> Dict:
        """
        Get registry statistics.

        Returns:
            Dictionary with registry stats
        """
        return {
            "total_tools": len(cls._tools),
            "tool_names": cls.list_tools(),
        }


# Decorator for easy tool registration
def register_tool(tool_class: Type[BaseTool]) -> Type[BaseTool]:
    """
    Decorator to automatically register a tool class.

    Usage:
        @register_tool
        class MyTool(BaseTool):
            name = "my_tool"
            ...
    """
    ToolRegistry.register(tool_class)
    return tool_class
