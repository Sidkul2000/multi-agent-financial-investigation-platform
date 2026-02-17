"""
Prometheus Metrics for Investigation Platform.

Tracks performance, throughput, and business metrics.
"""

import logging
import time
from contextlib import contextmanager
from typing import Optional

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    Summary,
    start_http_server,
)

logger = logging.getLogger(__name__)

# ==============================================================================
# Investigation Metrics
# ==============================================================================

# Total investigations started
investigations_total = Counter(
    "investigations_total",
    "Total number of investigations started",
    ["investigation_type", "trigger_reason"],
)

# Investigations by status
investigations_by_status = Counter(
    "investigations_by_status",
    "Investigations grouped by final status",
    ["status", "investigation_type"],
)

# Investigation duration
investigation_duration_seconds = Histogram(
    "investigation_duration_seconds",
    "Duration of complete investigation",
    ["investigation_type"],
    buckets=[1, 5, 10, 20, 30, 60, 120, 300, 600],
)

# Active investigations
active_investigations = Gauge(
    "active_investigations",
    "Number of currently active investigations",
)

# ==============================================================================
# Agent Metrics
# ==============================================================================

# Agent execution count
agent_executions_total = Counter(
    "agent_executions_total",
    "Total agent executions",
    ["agent_name", "status"],
)

# Agent execution duration
agent_duration_seconds = Histogram(
    "agent_duration_seconds",
    "Agent execution duration",
    ["agent_name"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 20, 30],
)

# Agent errors
agent_errors_total = Counter(
    "agent_errors_total",
    "Total agent errors",
    ["agent_name", "error_type"],
)

# ==============================================================================
# Tool Metrics
# ==============================================================================

# Tool execution count
tool_executions_total = Counter(
    "tool_executions_total",
    "Total tool executions",
    ["tool_name", "status"],
)

# Tool execution duration
tool_duration_seconds = Histogram(
    "tool_duration_seconds",
    "Tool execution duration",
    ["tool_name"],
    buckets=[0.01, 0.05, 0.1, 0.5, 1, 2, 5, 10],
)

# Tool errors
tool_errors_total = Counter(
    "tool_errors_total",
    "Total tool errors",
    ["tool_name", "error_type"],
)

# ==============================================================================
# LLM Metrics
# ==============================================================================

# LLM calls
llm_calls_total = Counter(
    "llm_calls_total",
    "Total LLM API calls",
    ["model", "agent_name"],
)

# LLM tokens
llm_tokens_total = Counter(
    "llm_tokens_total",
    "Total tokens used",
    ["model", "token_type"],  # token_type: prompt, completion
)

# LLM cost
llm_cost_total = Counter(
    "llm_cost_total",
    "Total LLM cost in USD",
    ["model"],
)

# LLM latency
llm_latency_seconds = Histogram(
    "llm_latency_seconds",
    "LLM API call latency",
    ["model"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 20],
)

# ==============================================================================
# Risk Metrics
# ==============================================================================

# Risk scores distribution
risk_scores = Histogram(
    "risk_scores",
    "Distribution of risk scores",
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)

# Investigations by risk level
investigations_by_risk = Counter(
    "investigations_by_risk",
    "Investigations grouped by risk level",
    ["risk_level"],
)

# ==============================================================================
# Guardrail Metrics
# ==============================================================================

# Guardrail checks
guardrail_checks_total = Counter(
    "guardrail_checks_total",
    "Total guardrail checks",
    ["check_type", "result"],  # result: passed, failed
)

# Guardrail failures
guardrail_failures_total = Counter(
    "guardrail_failures_total",
    "Total guardrail failures",
    ["check_type", "severity"],
)

# Hallucination score
hallucination_scores = Histogram(
    "hallucination_scores",
    "Distribution of hallucination scores",
    buckets=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)

# ==============================================================================
# Database Metrics
# ==============================================================================

# Database queries
database_queries_total = Counter(
    "database_queries_total",
    "Total database queries",
    ["query_type"],  # query_type: select, insert, update, delete
)

# Database query duration
database_query_duration_seconds = Histogram(
    "database_query_duration_seconds",
    "Database query duration",
    ["query_type"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1, 2],
)

# ==============================================================================
# Helper Functions
# ==============================================================================


@contextmanager
def track_investigation_duration(investigation_type: str):
    """
    Context manager to track investigation duration.

    Args:
        investigation_type: Type of investigation
    """
    start_time = time.time()
    active_investigations.inc()

    try:
        yield
    finally:
        duration = time.time() - start_time
        investigation_duration_seconds.labels(investigation_type=investigation_type).observe(duration)
        active_investigations.dec()


@contextmanager
def track_agent_duration(agent_name: str):
    """
    Context manager to track agent execution duration.

    Args:
        agent_name: Name of agent
    """
    start_time = time.time()

    try:
        yield
        agent_executions_total.labels(agent_name=agent_name, status="success").inc()
    except Exception as e:
        agent_executions_total.labels(agent_name=agent_name, status="error").inc()
        agent_errors_total.labels(agent_name=agent_name, error_type=type(e).__name__).inc()
        raise
    finally:
        duration = time.time() - start_time
        agent_duration_seconds.labels(agent_name=agent_name).observe(duration)


@contextmanager
def track_tool_duration(tool_name: str):
    """
    Context manager to track tool execution duration.

    Args:
        tool_name: Name of tool
    """
    start_time = time.time()

    try:
        yield
        tool_executions_total.labels(tool_name=tool_name, status="success").inc()
    except Exception as e:
        tool_executions_total.labels(tool_name=tool_name, status="error").inc()
        tool_errors_total.labels(tool_name=tool_name, error_type=type(e).__name__).inc()
        raise
    finally:
        duration = time.time() - start_time
        tool_duration_seconds.labels(tool_name=tool_name).observe(duration)


def record_llm_call(
    model: str,
    agent_name: str,
    tokens_prompt: int,
    tokens_completion: int,
    cost: float,
    latency: float,
):
    """
    Record LLM call metrics.

    Args:
        model: LLM model name
        agent_name: Agent name
        tokens_prompt: Prompt tokens
        tokens_completion: Completion tokens
        cost: Cost in USD
        latency: Latency in seconds
    """
    llm_calls_total.labels(model=model, agent_name=agent_name).inc()
    llm_tokens_total.labels(model=model, token_type="prompt").inc(tokens_prompt)
    llm_tokens_total.labels(model=model, token_type="completion").inc(tokens_completion)
    llm_cost_total.labels(model=model).inc(cost)
    llm_latency_seconds.labels(model=model).observe(latency)


def record_risk_score(risk_score: float, risk_level: str):
    """
    Record risk score metrics.

    Args:
        risk_score: Risk score 0-1
        risk_level: Risk level (low, medium, high, critical)
    """
    risk_scores.observe(risk_score)
    investigations_by_risk.labels(risk_level=risk_level).inc()


def record_guardrail_check(check_type: str, passed: bool, severity: str = "medium"):
    """
    Record guardrail check metrics.

    Args:
        check_type: Type of check
        passed: Whether check passed
        severity: Severity level
    """
    result = "passed" if passed else "failed"
    guardrail_checks_total.labels(check_type=check_type, result=result).inc()

    if not passed:
        guardrail_failures_total.labels(check_type=check_type, severity=severity).inc()


def record_hallucination_score(score: float):
    """
    Record hallucination score.

    Args:
        score: Hallucination score 0-1
    """
    hallucination_scores.observe(score)


def start_metrics_server(port: int = 8001):
    """
    Start Prometheus metrics HTTP server.

    Args:
        port: Port to serve metrics on
    """
    try:
        start_http_server(port)
        logger.info(f"[Metrics] Prometheus metrics server started on port {port}")
    except Exception as e:
        logger.error(f"[Metrics] Failed to start metrics server: {e}")
