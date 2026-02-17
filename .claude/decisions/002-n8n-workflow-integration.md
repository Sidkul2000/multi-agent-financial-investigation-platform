# ADR 002: n8n Workflow Orchestration Layer

## Status
**Accepted** - 2026-02-16

## Context

We need an orchestration layer above the LangGraph agent pipeline to handle:
- **Async investigation execution** (long-running investigations)
- **Workflow retries** with exponential backoff
- **Error handling** and alerting
- **External integrations** (email, Slack, webhooks)
- **Scheduled investigations** (background jobs)
- **Workflow visualization** for operators

The system architecture requires:
```
User Request → FastAPI → n8n Workflow → LangGraph Pipeline → Response
```

## Decision

**Use n8n as the workflow orchestration layer between FastAPI and LangGraph.**

n8n will:
1. Receive webhook triggers from FastAPI
2. Validate investigation requests
3. Store request state in Redis
4. Invoke LangGraph pipeline (async)
5. Poll for completion
6. Store final report in PostgreSQL
7. Export investigation traces
8. Send conditional alerts (high-risk investigations)
9. Return response to FastAPI

## Implementation

### n8n Workflow Structure

```json
{
  "name": "Financial Investigation Pipeline",
  "nodes": [
    {
      "name": "Webhook Trigger",
      "type": "n8n-nodes-base.webhook",
      "parameters": {
        "path": "investigate",
        "method": "POST",
        "authentication": "headerAuth"
      }
    },
    {
      "name": "Validate Request Schema",
      "type": "n8n-nodes-base.function",
      "parameters": {
        "code": "// Pydantic schema validation"
      }
    },
    {
      "name": "Store Request in Redis",
      "type": "n8n-nodes-base.redis",
      "parameters": {
        "operation": "set",
        "key": "investigation:{{ $json.request_id }}",
        "value": "{{ $json }}",
        "ttl": 86400
      }
    },
    {
      "name": "Call LangGraph Pipeline",
      "type": "n8n-nodes-base.httpRequest",
      "parameters": {
        "url": "http://api:8000/api/v1/investigations/run",
        "method": "POST",
        "timeout": 300000,
        "retry": {
          "enabled": true,
          "maxRetries": 3,
          "exponentialBackoff": true
        }
      }
    },
    {
      "name": "Poll Investigation Status",
      "type": "n8n-nodes-base.wait",
      "parameters": {
        "resume": "webhook",
        "timeout": 600
      }
    },
    {
      "name": "Check Completion",
      "type": "n8n-nodes-base.if",
      "parameters": {
        "conditions": {
          "boolean": [
            {"value1": "={{ $json.status }}", "value2": "completed"}
          ]
        }
      }
    },
    {
      "name": "Store Report in PostgreSQL",
      "type": "n8n-nodes-base.postgres",
      "parameters": {
        "operation": "insert",
        "table": "investigations",
        "columns": "request_id,report,risk_score,created_at"
      }
    },
    {
      "name": "Export Investigation Trace",
      "type": "n8n-nodes-base.httpRequest",
      "parameters": {
        "url": "http://api:8000/api/v1/investigations/{{ $json.request_id }}/trace",
        "method": "GET"
      }
    },
    {
      "name": "Check High Risk",
      "type": "n8n-nodes-base.if",
      "parameters": {
        "conditions": {
          "number": [
            {"value1": "={{ $json.risk_score }}", "operation": "larger", "value2": 0.8}
          ]
        }
      }
    },
    {
      "name": "Send High-Risk Alert",
      "type": "n8n-nodes-base.emailSend",
      "parameters": {
        "subject": "[ALERT] High-Risk Investigation: {{ $json.request_id }}",
        "toEmail": "compliance@company.com"
      }
    }
  ]
}
```

### FastAPI Integration

```python
# src/api/routes/investigations.py
from fastapi import APIRouter, BackgroundTasks
import httpx

router = APIRouter()

@router.post("/investigations")
async def create_investigation(request: InvestigationRequest):
    """
    Create investigation and trigger n8n workflow.
    Returns immediately with investigation ID.
    """
    request_id = generate_id()

    # Trigger n8n workflow (async)
    async with httpx.AsyncClient() as client:
        await client.post(
            "http://n8n:5678/webhook/investigate",
            json={
                "request_id": request_id,
                "transaction_ids": request.transaction_ids,
                "account_id": request.account_id
            },
            headers={"Authorization": f"Bearer {N8N_API_KEY}"}
        )

    return {
        "investigation_id": request_id,
        "status": "pending",
        "message": "Investigation started"
    }
```

## Alternatives Considered

### 1. Apache Airflow
**Pros:**
- Mature DAG orchestration
- Good for scheduled jobs
- Python-native

**Cons:**
- Overkill for simple workflows
- Complex setup and maintenance
- Not designed for webhook-driven workflows
- Poor visual workflow editor

**Verdict:** ❌ Rejected - Too complex for our use case

### 2. Temporal
**Pros:**
- Excellent for long-running workflows
- Built-in retries and error handling
- Strong consistency guarantees

**Cons:**
- Requires learning Go or Java (Python SDK less mature)
- Complex deployment (requires Temporal cluster)
- Steeper learning curve
- No visual workflow editor

**Verdict:** ❌ Rejected - Deployment complexity not justified

### 3. Prefect
**Pros:**
- Python-native
- Good for data pipelines
- Modern UI

**Cons:**
- Primarily designed for batch data pipelines
- Less suitable for webhook-driven workflows
- Requires Prefect Cloud or self-hosted server
- Limited external integrations

**Verdict:** ❌ Rejected - Not optimized for webhook workflows

### 4. Direct FastAPI Background Tasks
**Pros:**
- Simple implementation
- No external dependencies
- Fast development

**Cons:**
- No retry logic without additional libraries
- No workflow visualization
- No external integrations (email, Slack)
- Limited error handling
- No workflow versioning

**Verdict:** ❌ Rejected - Insufficient for production requirements

## Rationale

n8n is the **best fit** because:

1. **Visual Workflow Editor**: Operators can see and modify workflows
2. **Webhook-Driven**: Designed for webhook triggers (perfect for our flow)
3. **Built-in Nodes**: Pre-built integrations (PostgreSQL, Redis, email, Slack)
4. **Retries & Error Handling**: Exponential backoff built-in
5. **Low Code**: Non-developers can modify workflows
6. **Self-Hosted**: Runs in Docker Compose (no external dependencies)
7. **Conditional Logic**: If/else routing based on investigation results
8. **Monitoring**: Built-in execution history and logging

## Consequences

### Positive

✅ **Visual debugging** - Operators can see workflow execution
✅ **Easy integrations** - Pre-built nodes for common services
✅ **Retry logic** - Automatic retries with exponential backoff
✅ **Alerting** - Conditional alerts based on risk scores
✅ **Low maintenance** - Minimal code, mostly configuration
✅ **Workflow versioning** - Track changes to workflows over time

### Negative

⚠️ **Additional service** - One more service to deploy and monitor
⚠️ **Learning curve** - Team needs to learn n8n workflow design
⚠️ **Less type safety** - Workflow logic not type-checked
⚠️ **Debugging complexity** - Errors span FastAPI + n8n + LangGraph

### Mitigation Strategies

1. **Deployment**: Include n8n in Docker Compose (single `docker-compose up`)
2. **Learning**: Create workflow templates and documentation
3. **Type safety**: Validate payloads at FastAPI layer before n8n
4. **Debugging**: Comprehensive logging at each workflow step

## Validation

### Success Criteria

- ✅ FastAPI → n8n → LangGraph flow works end-to-end
- ✅ Retries triggered on LangGraph failures
- ✅ High-risk alerts sent when risk_score > 0.8
- ✅ Investigation traces exported to PostgreSQL
- ✅ Workflow execution visible in n8n UI

### Test Cases

1. **Happy path**: FastAPI → n8n → LangGraph → Response
2. **LangGraph failure**: n8n retries with exponential backoff
3. **High-risk investigation**: Alert sent to compliance team
4. **Low-risk investigation**: No alert sent
5. **Workflow modification**: Operators update workflow without code changes

## Architecture Diagram

```
┌──────────┐    Webhook      ┌────────┐    HTTP      ┌───────────┐
│ FastAPI  │ ─────────────> │  n8n   │ ──────────> │ LangGraph │
│ Gateway  │                │Workflow│             │  Pipeline │
└──────────┘                └────────┘             └───────────┘
     │                           │                        │
     │                           ▼                        ▼
     │                      ┌────────┐              ┌──────────┐
     │                      │ Redis  │              │PostgreSQL│
     │                      │(State) │              │(Reports) │
     │                      └────────┘              └──────────┘
     │                           │
     │                           ▼
     │                      ┌────────┐
     │                      │ Email  │
     │                      │Alerts  │
     └──────────────────────└────────┘
```

## Integration Points

1. **FastAPI → n8n**: POST to webhook endpoint
2. **n8n → Redis**: Store request state
3. **n8n → LangGraph**: HTTP call to run investigation
4. **n8n → PostgreSQL**: Store final report
5. **n8n → FastAPI**: Webhook callback (optional)
6. **n8n → Email**: Send alerts for high-risk investigations

## References

- [n8n Documentation](https://docs.n8n.io/)
- [n8n Webhook Node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/)
- [n8n Self-Hosting](https://docs.n8n.io/hosting/)

## Related Decisions

- ADR 001: LangGraph Orchestration (layer below n8n)
- ADR 003: Memory Architecture (Redis for workflow state)
- ADR 008: Observability Stack (n8n execution logging)

---

**Decision Made By**: Architecture Team
**Date**: 2026-02-16
**Review Date**: 2026-05-16 (3 months)
