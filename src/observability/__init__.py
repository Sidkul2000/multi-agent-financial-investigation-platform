"""
Observability Module.

Complete observability stack:
- OpenTelemetry distributed tracing
- Langfuse LLM logging
- Structured JSON logging
- Prometheus metrics
"""

from .langfuse_client import (
    LLMObserver,
    get_langfuse_client,
    initialize_langfuse,
    observe_llm_call,
)
from .logging_config import configure_logging, get_logger
from .metrics import (
    agent_duration_seconds,
    agent_errors_total,
    agent_executions_total,
    guardrail_checks_total,
    guardrail_failures_total,
    hallucination_scores,
    investigation_duration_seconds,
    investigations_by_risk,
    investigations_by_status,
    investigations_total,
    llm_calls_total,
    llm_cost_total,
    llm_latency_seconds,
    llm_tokens_total,
    record_guardrail_check,
    record_hallucination_score,
    record_llm_call,
    record_risk_score,
    risk_scores,
    start_metrics_server,
    tool_duration_seconds,
    tool_errors_total,
    tool_executions_total,
    track_agent_duration,
    track_investigation_duration,
    track_tool_duration,
)
from .tracing import (
    add_span_event,
    get_tracer,
    initialize_tracing,
    set_span_attribute,
    trace_agent_execution,
    trace_function,
    trace_llm_call,
    trace_span,
    trace_tool_execution,
)

__all__ = [
    # Tracing
    "initialize_tracing",
    "get_tracer",
    "trace_span",
    "trace_function",
    "trace_agent_execution",
    "trace_tool_execution",
    "trace_llm_call",
    "add_span_event",
    "set_span_attribute",
    # Langfuse
    "initialize_langfuse",
    "get_langfuse_client",
    "LLMObserver",
    "observe_llm_call",
    # Logging
    "configure_logging",
    "get_logger",
    # Metrics
    "start_metrics_server",
    "track_investigation_duration",
    "track_agent_duration",
    "track_tool_duration",
    "record_llm_call",
    "record_risk_score",
    "record_guardrail_check",
    "record_hallucination_score",
    # Metric objects (for direct access)
    "investigations_total",
    "investigations_by_status",
    "investigation_duration_seconds",
    "investigations_by_risk",
    "agent_executions_total",
    "agent_duration_seconds",
    "agent_errors_total",
    "tool_executions_total",
    "tool_duration_seconds",
    "tool_errors_total",
    "llm_calls_total",
    "llm_tokens_total",
    "llm_cost_total",
    "llm_latency_seconds",
    "risk_scores",
    "guardrail_checks_total",
    "guardrail_failures_total",
    "hallucination_scores",
]


def initialize_observability(
    service_name: str = "financial-investigation",
    enable_tracing: bool = True,
    enable_langfuse: bool = True,
    enable_metrics: bool = True,
    metrics_port: int = 8001,
    log_level: str = "INFO",
    log_format: str = "json",
):
    """
    Initialize complete observability stack.

    Args:
        service_name: Service name for tracing
        enable_tracing: Whether to enable OpenTelemetry tracing
        enable_langfuse: Whether to enable Langfuse LLM logging
        enable_metrics: Whether to enable Prometheus metrics
        metrics_port: Port for Prometheus metrics server
        log_level: Logging level
        log_format: Logging format (json or text)
    """
    import logging
    logger = logging.getLogger(__name__)

    # Configure logging
    try:
        configure_logging(level=log_level, format_type=log_format)
    except Exception as e:
        print(f"Warning: Failed to configure logging: {e}")

    # Initialize tracing
    if enable_tracing:
        try:
            initialize_tracing(service_name=service_name)
        except Exception as e:
            logger.warning(f"Failed to initialize tracing: {e}")

    # Initialize Langfuse
    if enable_langfuse:
        try:
            initialize_langfuse()
        except Exception as e:
            logger.warning(f"Failed to initialize Langfuse: {e}")

    # Start metrics server
    if enable_metrics:
        try:
            start_metrics_server(port=metrics_port)
        except Exception as e:
            logger.warning(f"Failed to start metrics server: {e}")


__all__.append("initialize_observability")
