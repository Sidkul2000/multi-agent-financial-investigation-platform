"""
Base classes for tool execution framework.

All tools inherit from BaseTool and define Pydantic schemas for validation.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Type

from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    """
    Standardized tool execution result.

    Used to track tool outputs and metadata for audit trail.
    """

    success: bool = Field(..., description="Whether the tool executed successfully")
    result: Any = Field(None, description="Tool output data")
    error: Optional[str] = Field(None, description="Error message if execution failed")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    class Config:
        arbitrary_types_allowed = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "result": self.result,
            "error": self.error,
            "metadata": self.metadata,
        }


class BaseTool(ABC):
    """
    Base class for all investigation tools.

    Tools must define:
    1. name: Unique tool identifier
    2. description: What the tool does (for LLM context)
    3. args_schema: Pydantic model for input validation
    4. _execute: Implementation logic
    """

    name: str = ""
    description: str = ""
    args_schema: Type[BaseModel] = BaseModel

    def __init__(self):
        """Initialize the tool."""
        if not self.name:
            raise ValueError(f"Tool {self.__class__.__name__} must define a name")
        if not self.description:
            raise ValueError(f"Tool {self.__class__.__name__} must define a description")

    @abstractmethod
    def _execute(self, **kwargs) -> ToolResult:
        """
        Execute the tool logic.

        Args:
            **kwargs: Validated tool arguments

        Returns:
            ToolResult with success status and output
        """
        pass

    def execute(self, **kwargs) -> ToolResult:
        """
        Execute the tool with validation.

        This method validates inputs using the args_schema before execution.

        Args:
            **kwargs: Tool arguments (will be validated)

        Returns:
            ToolResult with execution outcome
        """
        try:
            # Validate arguments using Pydantic schema
            validated_args = self.args_schema(**kwargs)

            # Execute with validated arguments
            result = self._execute(**validated_args.model_dump())

            return result

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Tool execution failed: {str(e)}",
                metadata={"tool_name": self.name, "error_type": type(e).__name__},
            )

    def get_schema(self) -> Dict[str, Any]:
        """
        Get the tool schema for LLM context.

        Returns JSON schema that LLMs can use to understand how to call the tool.

        Returns:
            Dictionary with tool metadata and argument schema
        """
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.args_schema.model_json_schema(),
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name='{self.name}')>"
