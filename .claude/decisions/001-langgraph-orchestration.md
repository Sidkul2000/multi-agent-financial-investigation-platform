# ADR 001: LangGraph for Agent Orchestration

## Status
**Accepted** - 2026-02-16

## Context

We need to orchestrate 6 sequential agents with:
- **Shared state** passed between agents
- **Conditional routing** based on agent outputs
- **State persistence** for debugging and replay
- **Type safety** for production reliability
- **Checkpointing** to recover from failures

The agent pipeline must execute in strict order:
```
Triage → Research → Policy → Risk → Guardrail → Report
```

With conditional edges:
- Triage → Research (only if anomaly detected)
- Guardrail → Report (if validation passes)
- Guardrail → Research (retry if validation fails)

## Decision

**Use LangGraph as the multi-agent orchestration framework.**

LangGraph provides:
1. Typed state management via Pydantic models
2. Built-in PostgreSQL checkpointing
3. Conditional edge routing
4. State inspection and replay for debugging
5. Production-ready reliability

## Implementation

### State Schema
```python
# src/agents/state.py
from typing import TypedDict, Annotated
import operator

class InvestigationState(TypedDict):
    request_id: str
    transaction_ids: list[str]
    account_id: str

    # Agent outputs
    triage_output: TriageOutput | None
    evidence: Annotated[list[Evidence], operator.add]  # Accumulated
    policy_violations: list[PolicyViolation]
    risk_score: RiskScore | None
    guardrail_result: GuardrailResult | None
    final_report: dict | None

    # Execution trace
    agent_history: Annotated[list[str], operator.add]
    tool_calls: Annotated[list[dict], operator.add]
    llm_calls: Annotated[list[dict], operator.add]
```

### Graph Construction
```python
# src/agents/graph.py
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver

workflow = StateGraph(InvestigationState)

# Add nodes
workflow.add_node("triage", triage_agent.run)
workflow.add_node("research", research_agent.run)
workflow.add_node("policy", policy_agent.run)
workflow.add_node("risk", risk_agent.run)
workflow.add_node("guardrail", guardrail_agent.run)
workflow.add_node("report", report_agent.run)

# Conditional routing
workflow.add_conditional_edges(
    "triage",
    route_after_triage,  # Returns "research" or "end"
    {"research": "research", "end": END}
)

# Linear pipeline
workflow.add_edge("research", "policy")
workflow.add_edge("policy", "risk")
workflow.add_edge("risk", "guardrail")

# Guardrail routing
workflow.add_conditional_edges(
    "guardrail",
    route_after_guardrail,  # Returns "report", "retry_research", or "end"
    {
        "report": "report",
        "retry_research": "research",
        "end": END
    }
)

workflow.add_edge("report", END)

# Compile with PostgreSQL checkpointing
checkpointer = PostgresSaver(conn_string=settings.POSTGRES_URI)
graph = workflow.compile(checkpointer=checkpointer)
```

## Alternatives Considered

### 1. Custom State Machine
**Pros:**
- Full control over implementation
- No external dependencies

**Cons:**
- High development effort (3-4 weeks)
- Need to build checkpointing from scratch
- Debugging tooling not available
- Maintenance burden

**Verdict:** ❌ Rejected - Too much boilerplate for production timeline

### 2. Crew AI
**Pros:**
- High-level abstractions
- Built-in agent roles

**Cons:**
- Less control over state flow
- Harder to implement conditional routing
- Not designed for strict sequential pipelines
- Limited observability

**Verdict:** ❌ Rejected - Insufficient control over agent execution order

### 3. AutoGen
**Pros:**
- Multi-agent conversations
- Good for collaborative tasks

**Cons:**
- Designed for conversational agents, not linear pipelines
- Non-deterministic execution order
- Harder to enforce strict agent sequence
- State management less clear

**Verdict:** ❌ Rejected - Not suitable for deterministic investigation pipeline

## Rationale

LangGraph is the **best fit** because:

1. **Type Safety**: Pydantic models ensure state schema correctness
2. **Checkpointing**: Built-in PostgreSQL persistence enables:
   - State replay for debugging
   - Recovery from agent failures
   - Audit trail of state changes
3. **Conditional Routing**: First-class support for conditional edges
4. **Debugging**: State inspection via LangSmith integration
5. **Production Ready**: Used by LangChain team in production
6. **Observability**: Integrates with OpenTelemetry and Langfuse

## Consequences

### Positive

✅ **Faster development** - Pre-built state management, no boilerplate
✅ **Easier debugging** - State inspection and replay capabilities
✅ **Production reliability** - Checkpointing prevents data loss
✅ **Type safety** - Pydantic models catch errors early
✅ **Auditability** - Complete state history in PostgreSQL

### Negative

⚠️ **Learning curve** - Team needs to learn LangGraph API
⚠️ **LangChain dependency** - Adds large dependency to project
⚠️ **Migration risk** - If LangGraph abandoned, migration effort required

### Mitigation Strategies

1. **Learning curve**: Invest in team training, create internal documentation
2. **Dependency management**: Pin versions, monitor LangChain releases
3. **Migration risk**: Keep agent logic separate from LangGraph specifics

## Validation

### Success Criteria

- ✅ Complete pipeline executes end-to-end
- ✅ State persisted to PostgreSQL after each agent
- ✅ Conditional routing works (Triage → Research only if anomaly detected)
- ✅ State replay enables debugging of failed investigations
- ✅ Agent execution time < 2s per agent

### Test Cases

1. **Happy path**: All agents execute, report generated
2. **No anomaly**: Triage detects no anomaly, pipeline ends early
3. **Guardrail rejection**: Guardrail rejects, investigation retries
4. **Agent failure**: Agent crashes, state recovered from checkpoint
5. **State inspection**: Historical investigation states queryable

## References

- [LangGraph Documentation](https://python.langchain.com/docs/langgraph)
- [LangGraph State Management](https://python.langchain.com/docs/langgraph/how-tos/persistence)
- [PostgreSQL Checkpointing](https://python.langchain.com/docs/langgraph/checkpointing)

## Related Decisions

- ADR 002: n8n Workflow Integration (orchestration layer above LangGraph)
- ADR 003: Memory Architecture (PostgreSQL for long-term state storage)
- ADR 008: Observability Stack (OpenTelemetry integration with LangGraph)

---

**Decision Made By**: Architecture Team
**Date**: 2026-02-16
**Review Date**: 2026-05-16 (3 months)
