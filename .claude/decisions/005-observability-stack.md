# ADR 005: Observability Stack

## Status
**Accepted** - 2026-02-16

## Context

The multi-agent investigation system is complex with many moving parts:
- 6 agents in sequential pipeline
- Multiple tool executions per investigation
- LLM calls with token usage
- Database queries (PostgreSQL, Redis, FAISS)
- n8n workflow orchestration
- FastAPI HTTP requests

### Requirements for Production

**Regulatory Compliance**: Complete audit trail for every investigation
**Debugging**: Trace failures across distributed components
**Cost Tracking**: Monitor LLM token usage and costs
**Performance**: Identify bottlenecks in agent pipeline
**Alerting**: Notify on high-risk investigations or failures

### Observability Pillars

1. **Traces**: Distributed tracing across services
2. **Logs**: Structured logs with request correlation
3. **Metrics**: Performance and business metrics
4. **Investigation Traces**: Complete audit trail for compliance

## Decision

**Implement a comprehensive observability stack:**

1. **OpenTelemetry + Jaeger** - Distributed tracing
2. **Langfuse** - LLM call logging and observability
3. **Structured Logging** - JSON logs with request IDs
4. **Prometheus + Grafana** - Metrics and dashboards
5. **investigation_trace.json** - Complete audit trail per investigation

## Implementation

### 1. OpenTelemetry Tracing

```python
# src/observability/tracing.py
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from functools import wraps

# Initialize tracer provider
resource = Resource.create({"service.name": "financial-investigation"})
tracer_provider = TracerProvider(resource=resource)

# Configure Jaeger exporter
otlp_exporter = OTLPSpanExporter(
    endpoint="http://jaeger:4317",
    insecure=True
)
tracer_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))

# Set global tracer
trace.set_tracer_provider(tracer_provider)
tracer = trace.get_tracer(__name__)

def trace_span(span_name: str):
    """Decorator to trace function execution"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            with tracer.start_as_current_span(span_name) as span:
                # Add attributes
                span.set_attribute("function", func.__name__)

                try:
                    result = await func(*args, **kwargs)
                    span.set_attribute("status", "success")
                    return result
                except Exception as e:
                    span.set_attribute("status", "error")
                    span.set_attribute("error.type", type(e).__name__)
                    span.set_attribute("error.message", str(e))
                    span.record_exception(e)
                    raise

        return wrapper
    return decorator

# Usage in agents
@trace_span("triage_agent.run")
async def run_triage_agent(state: InvestigationState):
    # Agent logic...
    pass
```

### 2. Langfuse LLM Logging

```python
# src/observability/langfuse_client.py
from langfuse import Langfuse
from langfuse.decorators import observe, langfuse_context

# Initialize Langfuse client
langfuse = Langfuse(
    public_key=settings.LANGFUSE_PUBLIC_KEY,
    secret_key=settings.LANGFUSE_SECRET_KEY,
    host=settings.LANGFUSE_HOST
)

@observe(as_type="generation")
async def log_llm_call(
    agent_name: str,
    llm,
    prompt: str,
    request_id: str,
    temperature: float = 0
):
    """Log LLM call with complete context"""

    # Add metadata to trace
    langfuse_context.update_current_trace(
        name=f"{agent_name}_llm_call",
        user_id=request_id,
        metadata={
            "agent": agent_name,
            "temperature": temperature
        }
    )

    # Call LLM
    response = await llm.generate_content(
        prompt,
        generation_config={"temperature": temperature}
    )

    # Log generation to Langfuse
    langfuse_context.update_current_observation(
        input=prompt,
        output=response.text,
        model="gemini-1.5-flash",
        model_parameters={"temperature": temperature},
        usage={
            "input": response.usage_metadata.prompt_token_count,
            "output": response.usage_metadata.candidates_token_count,
            "total": response.usage_metadata.total_token_count,
            "unit": "TOKENS"
        },
        metadata={
            "agent": agent_name,
            "request_id": request_id
        }
    )

    return response

# Calculate cost
def calculate_cost(llm_calls: list[dict]) -> float:
    """Calculate total LLM cost for investigation"""
    # Gemini 1.5 Flash pricing (example)
    INPUT_COST_PER_1K = 0.000075  # $0.075 per 1M tokens
    OUTPUT_COST_PER_1K = 0.0003    # $0.30 per 1M tokens

    total_cost = 0
    for call in llm_calls:
        input_tokens = call.get("prompt_tokens", 0)
        output_tokens = call.get("completion_tokens", 0)

        total_cost += (input_tokens / 1000) * INPUT_COST_PER_1K
        total_cost += (output_tokens / 1000) * OUTPUT_COST_PER_1K

    return total_cost
```

### 3. Structured Logging

```python
# src/observability/logging.py
import logging
import json
from datetime import datetime
from pythonjsonlogger import jsonlogger

class CustomJsonFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter with request ID"""

    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)
        log_record['timestamp'] = datetime.utcnow().isoformat()
        log_record['service'] = 'financial-investigation'

# Configure logging
logger = logging.getLogger("investigation")
logger.setLevel(logging.INFO)

handler = logging.StreamHandler()
formatter = CustomJsonFormatter(
    '%(timestamp)s %(service)s %(levelname)s %(name)s %(message)s'
)
handler.setFormatter(formatter)
logger.addHandler(handler)

# Usage
def log_agent_decision(
    request_id: str,
    agent_name: str,
    decision: dict
):
    logger.info(
        "Agent decision",
        extra={
            "request_id": request_id,
            "agent": agent_name,
            "decision": decision
        }
    )
```

### 4. Prometheus Metrics

```python
# src/observability/metrics.py
from prometheus_client import Counter, Histogram, Gauge

# Investigation metrics
investigations_total = Counter(
    "investigations_total",
    "Total investigations created",
    ["status"]  # pending, completed, failed
)

investigation_duration = Histogram(
    "investigation_duration_seconds",
    "Investigation execution time",
    ["agent"]  # triage, research, policy, risk, guardrail, report
)

high_risk_investigations = Counter(
    "high_risk_investigations_total",
    "High-risk investigations (score > 0.8)"
)

# Agent metrics
agent_latency = Histogram(
    "agent_latency_seconds",
    "Agent execution time",
    ["agent_name"],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0]
)

# LLM metrics
llm_tokens_total = Counter(
    "llm_tokens_total",
    "Total LLM tokens consumed",
    ["type"]  # prompt, completion
)

llm_cost_total = Counter(
    "llm_cost_usd_total",
    "Total LLM cost in USD"
)

# Tool metrics
tool_calls_total = Counter(
    "tool_calls_total",
    "Total tool calls",
    ["tool_name", "status"]  # success, error
)

# Usage
async def run_agent_with_metrics(agent_name: str, state: InvestigationState):
    with agent_latency.labels(agent_name=agent_name).time():
        result = await agent.run(state)

    investigations_total.labels(status="completed").inc()
    return result
```

### 5. Investigation Trace Export

```python
# src/observability/investigation_trace.py
import json
from pathlib import Path
from datetime import datetime

class InvestigationTraceExporter:
    """Export complete investigation trace for audit compliance"""

    def export(
        self,
        state: InvestigationState,
        output_dir: Path = Path("./traces")
    ) -> Path:
        """
        Generate investigation_trace.json with:
        - All agent decisions
        - All tool calls (inputs + outputs)
        - All LLM calls (prompts + responses + tokens)
        - Risk scores
        - Guardrail results
        - Total cost
        """
        trace = {
            "investigation_id": state["request_id"],
            "timestamp": datetime.utcnow().isoformat(),
            "status": state.get("status", "unknown"),

            # Agent pipeline
            "agent_pipeline": {
                "execution_order": state["agent_history"],
                "agents": {
                    "triage": self._export_triage(state),
                    "research": self._export_research(state),
                    "policy": self._export_policy(state),
                    "risk": self._export_risk(state),
                    "guardrail": self._export_guardrail(state),
                    "report": self._export_report(state)
                }
            },

            # Tool calls
            "tool_calls": state["tool_calls"],

            # LLM calls
            "llm_calls": state["llm_calls"],

            # Costs
            "cost_analysis": {
                "total_tokens": sum(
                    call["prompt_tokens"] + call["completion_tokens"]
                    for call in state["llm_calls"]
                ),
                "total_cost_usd": calculate_cost(state["llm_calls"])
            },

            # Final decision
            "final_report": state.get("final_report")
        }

        # Write to file
        output_dir.mkdir(parents=True, exist_ok=True)
        trace_file = output_dir / f"investigation_{state['request_id']}.json"
        trace_file.write_text(json.dumps(trace, indent=2))

        return trace_file

    def _export_triage(self, state) -> dict:
        if not state.get("triage_output"):
            return None

        return {
            "anomaly_detected": state["triage_output"].anomaly_detected,
            "investigation_level": state["triage_output"].investigation_level,
            "reasons": state["triage_output"].reasons,
            "confidence": state["triage_output"].confidence
        }

    # Similar methods for other agents...
```

## Docker Compose Integration

```yaml
# infrastructure/docker/docker-compose.yml
services:
  jaeger:
    image: jaegertracing/all-in-one:latest
    ports:
      - "16686:16686"  # Jaeger UI
      - "4317:4317"    # OTLP gRPC receiver
    environment:
      - COLLECTOR_OTLP_ENABLED=true

  langfuse:
    image: langfuse/langfuse:latest
    ports:
      - "3000:3000"
    environment:
      - DATABASE_URL=postgresql://langfuse:password@postgres:5432/langfuse
      - NEXTAUTH_SECRET=your_secret_key

  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3001:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards
```

## Alternatives Considered

### 1. AWS CloudWatch
**Cons:**
- ❌ Requires AWS (violates requirement)
- ❌ Vendor lock-in

**Verdict:** ❌ Rejected

### 2. Datadog
**Cons:**
- ❌ Expensive for production
- ❌ Cloud-only

**Verdict:** ❌ Rejected

### 3. ELK Stack (Elasticsearch, Logstash, Kibana)
**Pros:**
- ✅ Open-source
- ✅ Good for log aggregation

**Cons:**
- ⚠️ Heavy resource usage
- ⚠️ Complex setup

**Verdict:** ⚠️ Deferred - Use for production, not local dev

## Rationale

This observability stack is **optimal** because:

1. **OpenTelemetry**: Industry standard, vendor-neutral
2. **Jaeger**: Lightweight, easy to deploy locally
3. **Langfuse**: Purpose-built for LLM observability
4. **Prometheus**: Standard for metrics
5. **investigation_trace.json**: Regulatory compliance

## Consequences

### Positive

✅ **Complete visibility**: Trace every request end-to-end
✅ **LLM cost tracking**: Monitor token usage and costs
✅ **Compliance**: investigation_trace.json for audits
✅ **Debugging**: Identify bottlenecks and failures
✅ **Local development**: All tools run in Docker Compose

### Negative

⚠️ **Complexity**: 4+ observability services to manage
⚠️ **Resource usage**: Jaeger, Langfuse, Prometheus consume memory
⚠️ **Storage**: Traces and logs accumulate over time

### Mitigation Strategies

1. **Complexity**: Docker Compose manages all services
2. **Resources**: Limit retention periods (7 days for traces)
3. **Storage**: Implement log rotation and trace cleanup

## Validation

### Success Criteria

- ✅ Every investigation traced end-to-end in Jaeger
- ✅ All LLM calls visible in Langfuse
- ✅ investigation_trace.json generated for every investigation
- ✅ Metrics visible in Prometheus
- ✅ Grafana dashboards operational

## References

- [OpenTelemetry Python](https://opentelemetry.io/docs/instrumentation/python/)
- [Jaeger Documentation](https://www.jaegertracing.io/docs/)
- [Langfuse Documentation](https://langfuse.com/docs)
- [Prometheus Python Client](https://github.com/prometheus/client_python)

## Related Decisions

- ADR 001: LangGraph Orchestration (traces agent execution)
- ADR 004: Tool Execution Sandbox (traces tool calls)

---

**Decision Made By**: Architecture Team
**Date**: 2026-02-16
**Review Date**: 2026-05-16 (3 months)
