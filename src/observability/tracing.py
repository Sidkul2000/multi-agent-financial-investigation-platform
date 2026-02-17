"""
OpenTelemetry Tracing Configuration.

Sets up distributed tracing for the investigation platform.
"""

import logging
from contextlib import contextmanager
from functools import wraps
from typing import Any, Callable, Dict, Optional

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

from src.config import settings

logger = logging.getLogger(__name__)

# Global tracer instance
_tracer: Optional[trace.Tracer] = None
_initialized = False


def initialize_tracing(
    service_name: str = "financial-investigation",
    otlp_endpoint: Optional[str] = None,
) -> trace.Tracer:
    """
    Initialize OpenTelemetry tracing.

    Args:
        service_name: Name of the service
        otlp_endpoint: OTLP collector endpoint (defaults to settings)

    Returns:
        Configured tracer instance
    """
    global _tracer, _initialized

    if _initialized:
        logger.info("[Tracing] Already initialized")
        return _tracer

    try:
        # Create resource
        resource = Resource(attributes={
            SERVICE_NAME: service_name,
            "environment": getattr(settings, "environment", "development"),
            "version": "0.1.0",
        })

        # Create tracer provider
        provider = TracerProvider(resource=resource)

        # Configure OTLP exporter
        endpoint = otlp_endpoint or getattr(settings, "otel_exporter_otlp_endpoint", None)

        if endpoint:
            exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
            processor = BatchSpanProcessor(exporter)
            provider.add_span_processor(processor)
            logger.info(f"[Tracing] OTLP exporter configured: {endpoint}")
        else:
            logger.warning("[Tracing] No OTLP endpoint configured, tracing disabled")

        # Set global tracer provider
        trace.set_tracer_provider(provider)

        # Get tracer
        _tracer = trace.get_tracer(__name__)
        _initialized = True

        logger.info(f"[Tracing] Initialized for service: {service_name}")
        return _tracer

    except Exception as e:
        logger.error(f"[Tracing] Failed to initialize: {e}")
        # Return no-op tracer
        _tracer = trace.get_tracer(__name__)
        return _tracer


def get_tracer() -> trace.Tracer:
    """
    Get the global tracer instance.

    Returns:
        Tracer instance (initializes if needed)
    """
    global _tracer

    if _tracer is None:
        initialize_tracing()

    return _tracer


@contextmanager
def trace_span(
    name: str,
    attributes: Optional[Dict[str, Any]] = None,
    set_status_on_exception: bool = True,
):
    """
    Context manager for creating traced spans.

    Args:
        name: Span name
        attributes: Optional span attributes
        set_status_on_exception: Whether to set error status on exception

    Yields:
        Active span
    """
    tracer = get_tracer()

    with tracer.start_as_current_span(name) as span:
        # Set attributes
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, value)

        try:
            yield span
        except Exception as e:
            if set_status_on_exception:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
            raise


def trace_function(
    span_name: Optional[str] = None,
    attributes: Optional[Dict[str, Any]] = None,
):
    """
    Decorator to trace function execution.

    Args:
        span_name: Custom span name (defaults to function name)
        attributes: Optional span attributes

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            name = span_name or f"{func.__module__}.{func.__name__}"
            attrs = attributes or {}

            # Add function info
            attrs["function.name"] = func.__name__
            attrs["function.module"] = func.__module__

            with trace_span(name, attributes=attrs):
                return func(*args, **kwargs)

        return wrapper
    return decorator


def trace_agent_execution(agent_name: str):
    """
    Decorator specifically for tracing agent execution.

    Args:
        agent_name: Name of the agent

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, state, *args, **kwargs):
            investigation_id = state.get("investigation_id", "unknown")

            with trace_span(
                f"agent.{agent_name}.execute",
                attributes={
                    "agent.name": agent_name,
                    "investigation.id": investigation_id,
                    "investigation.status": state.get("status", "unknown"),
                },
            ) as span:
                # Execute agent
                result = func(self, state, *args, **kwargs)

                # Add result attributes
                if isinstance(result, dict):
                    span.set_attribute("agent.result.status", result.get("status", "unknown"))

                return result

        return wrapper
    return decorator


def trace_tool_execution(tool_name: str):
    """
    Decorator for tracing tool execution.

    Args:
        tool_name: Name of the tool

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            with trace_span(
                f"tool.{tool_name}",
                attributes={
                    "tool.name": tool_name,
                    "tool.arguments": str(kwargs),
                },
            ) as span:
                # Execute tool
                result = func(*args, **kwargs)

                # Add result attributes
                if hasattr(result, "success"):
                    span.set_attribute("tool.success", result.success)

                return result

        return wrapper
    return decorator


def trace_llm_call(model: str, temperature: float):
    """
    Decorator for tracing LLM calls.

    Args:
        model: LLM model name
        temperature: LLM temperature

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            messages = kwargs.get("messages", args[0] if args else [])
            message_count = len(messages) if isinstance(messages, list) else 0

            with trace_span(
                "llm.call",
                attributes={
                    "llm.model": model,
                    "llm.temperature": temperature,
                    "llm.message_count": message_count,
                },
            ) as span:
                # Execute LLM call
                result = func(*args, **kwargs)

                # Add result attributes
                if isinstance(result, str):
                    span.set_attribute("llm.response_length", len(result))

                return result

        return wrapper
    return decorator


def add_span_event(name: str, attributes: Optional[Dict[str, Any]] = None):
    """
    Add an event to the current span.

    Args:
        name: Event name
        attributes: Optional event attributes
    """
    span = trace.get_current_span()
    if span and span.is_recording():
        span.add_event(name, attributes=attributes or {})


def set_span_attribute(key: str, value: Any):
    """
    Set an attribute on the current span.

    Args:
        key: Attribute key
        value: Attribute value
    """
    span = trace.get_current_span()
    if span and span.is_recording():
        span.set_attribute(key, value)
