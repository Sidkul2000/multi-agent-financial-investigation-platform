"""
Langfuse Integration for LLM Observability.

Tracks all LLM calls with prompts, responses, tokens, and costs.
"""

import logging
from typing import Any, Dict, List, Optional

from langfuse import Langfuse
from langfuse.decorators import langfuse_context, observe

from src.config import settings

logger = logging.getLogger(__name__)

# Global Langfuse client
_langfuse_client: Optional[Langfuse] = None
_initialized = False


def initialize_langfuse(
    public_key: Optional[str] = None,
    secret_key: Optional[str] = None,
    host: Optional[str] = None,
) -> Optional[Langfuse]:
    """
    Initialize Langfuse client.

    Args:
        public_key: Langfuse public key (defaults to settings)
        secret_key: Langfuse secret key (defaults to settings)
        host: Langfuse host URL (defaults to settings)

    Returns:
        Configured Langfuse client or None if disabled
    """
    global _langfuse_client, _initialized

    if _initialized:
        logger.info("[Langfuse] Already initialized")
        return _langfuse_client

    try:
        # Get credentials from settings or parameters
        pub_key = public_key or getattr(settings, "langfuse_public_key", None)
        sec_key = secret_key or getattr(settings, "langfuse_secret_key", None)
        host_url = host or getattr(settings, "langfuse_host", "http://localhost:3000")

        if not pub_key or not sec_key:
            logger.warning("[Langfuse] No credentials configured, LLM logging disabled")
            _initialized = True
            return None

        # Create client
        _langfuse_client = Langfuse(
            public_key=pub_key,
            secret_key=sec_key,
            host=host_url,
        )

        _initialized = True
        logger.info(f"[Langfuse] Initialized with host: {host_url}")

        return _langfuse_client

    except Exception as e:
        logger.error(f"[Langfuse] Failed to initialize: {e}")
        _initialized = True
        return None


def get_langfuse_client() -> Optional[Langfuse]:
    """
    Get the global Langfuse client.

    Returns:
        Langfuse client or None if not configured
    """
    global _langfuse_client

    if not _initialized:
        initialize_langfuse()

    return _langfuse_client


class LLMObserver:
    """
    Observer for LLM calls with automatic logging to Langfuse.
    """

    def __init__(
        self,
        investigation_id: str,
        agent_name: str,
    ):
        """
        Initialize LLM observer.

        Args:
            investigation_id: Investigation ID
            agent_name: Agent name
        """
        self.investigation_id = investigation_id
        self.agent_name = agent_name
        self.client = get_langfuse_client()

    def log_llm_call(
        self,
        model: str,
        messages: List[Dict[str, str]],
        response: str,
        temperature: float = 0.0,
        tokens_prompt: Optional[int] = None,
        tokens_completion: Optional[int] = None,
        cost: Optional[float] = None,
        latency_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        Log an LLM call to Langfuse.

        Args:
            model: LLM model name
            messages: Input messages
            response: LLM response
            temperature: LLM temperature
            tokens_prompt: Prompt tokens (if available)
            tokens_completion: Completion tokens (if available)
            cost: Cost in USD (if available)
            latency_ms: Latency in milliseconds
            metadata: Additional metadata
        """
        if not self.client:
            # Langfuse not configured, skip logging
            return

        try:
            # Create generation
            generation = self.client.generation(
                name=f"{self.agent_name}_llm_call",
                model=model,
                input=messages,
                output=response,
                metadata={
                    "investigation_id": self.investigation_id,
                    "agent_name": self.agent_name,
                    "temperature": temperature,
                    **(metadata or {}),
                },
                model_parameters={
                    "temperature": temperature,
                },
                usage={
                    "promptTokens": tokens_prompt,
                    "completionTokens": tokens_completion,
                    "totalTokens": (tokens_prompt or 0) + (tokens_completion or 0),
                } if tokens_prompt or tokens_completion else None,
                cost=cost,
                latency=latency_ms,
            )

            logger.debug(
                f"[Langfuse] Logged LLM call: {self.agent_name}, "
                f"tokens={tokens_prompt}+{tokens_completion}"
            )

        except Exception as e:
            logger.error(f"[Langfuse] Failed to log LLM call: {e}")

    def log_tool_call(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        result: Any,
        success: bool,
        latency_ms: Optional[float] = None,
        error: Optional[str] = None,
    ):
        """
        Log a tool call to Langfuse.

        Args:
            tool_name: Tool name
            arguments: Tool arguments
            result: Tool result
            success: Whether tool succeeded
            latency_ms: Latency in milliseconds
            error: Error message if failed
        """
        if not self.client:
            return

        try:
            # Create event
            self.client.event(
                name=f"tool_call.{tool_name}",
                metadata={
                    "investigation_id": self.investigation_id,
                    "agent_name": self.agent_name,
                    "tool_name": tool_name,
                    "arguments": arguments,
                    "success": success,
                    "error": error,
                },
                latency=latency_ms,
            )

            logger.debug(f"[Langfuse] Logged tool call: {tool_name}")

        except Exception as e:
            logger.error(f"[Langfuse] Failed to log tool call: {e}")

    def create_trace(
        self,
        name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        Create a trace for the investigation.

        Args:
            name: Trace name
            metadata: Additional metadata

        Returns:
            Trace object
        """
        if not self.client:
            return None

        try:
            trace = self.client.trace(
                name=name,
                id=self.investigation_id,
                metadata={
                    "investigation_id": self.investigation_id,
                    **(metadata or {}),
                },
            )

            logger.debug(f"[Langfuse] Created trace: {name}")
            return trace

        except Exception as e:
            logger.error(f"[Langfuse] Failed to create trace: {e}")
            return None

    def flush(self):
        """Flush pending events to Langfuse."""
        if self.client:
            try:
                self.client.flush()
                logger.debug("[Langfuse] Flushed pending events")
            except Exception as e:
                logger.error(f"[Langfuse] Failed to flush: {e}")


def observe_llm_call(func):
    """
    Decorator to automatically observe LLM calls.

    Usage:
        @observe_llm_call
        def _call_llm(self, messages):
            # LLM call here
    """
    return observe()(func)
