# Agent Transitions

## Purpose

Defines the **conditional routing logic** between agents in the LangGraph investigation pipeline. Agents execute sequentially with conditional branches based on outputs.

## State Machine Diagram

```
START
  ↓
┌─────────────┐
│   TRIAGE    │
│   AGENT     │
└─────────────┘
       │
       ├─ anomaly_detected == false → END
       │
       └─ anomaly_detected == true
              ↓
       ┌─────────────┐
       │  RESEARCH   │
       │    AGENT    │
       └─────────────┘
              ↓
       ┌─────────────┐
       │   POLICY    │
       │    AGENT    │
       └─────────────┘
              ↓
       ┌─────────────┐
       │    RISK     │
       │    AGENT    │
       └─────────────┘
              ↓
       ┌─────────────┐
       │  GUARDRAIL  │
       │    AGENT    │
       └─────────────┘
              │
              ├─ passed == false && retry_count < 2 → RESEARCH (retry)
              ├─ passed == false && retry_count >= 2 → END (failed)
              │
              └─ passed == true
                     ↓
              ┌─────────────┐
              │   REPORT    │
              │    AGENT    │
              └─────────────┘
                     ↓
                    END
```

## Transition Rules

### 1. Triage → Research or END

**Condition:** Based on `anomaly_detected`

```python
# src/agents/edges/routing.py
def route_after_triage(state: InvestigationState) -> str:
    """
    Route after Triage Agent.

    Returns:
        - "research" if anomaly detected
        - "end" if no anomaly (normal activity)
    """
    if state["triage_output"].anomaly_detected:
        return "research"
    else:
        # No anomaly → End investigation
        state["status"] = "completed"
        state["completed_at"] = datetime.utcnow().isoformat()
        return "end"
```

**LangGraph Configuration:**

```python
workflow.add_conditional_edges(
    "triage",
    route_after_triage,
    {
        "research": "research",
        "end": END
    }
)
```

### 2. Research → Policy

**Transition:** Unconditional (linear)

```python
workflow.add_edge("research", "policy")
```

**Rationale:** Research always proceeds to Policy (even if no evidence collected - Policy will handle empty evidence)

### 3. Policy → Risk

**Transition:** Unconditional (linear)

```python
workflow.add_edge("policy", "risk")
```

**Rationale:** Policy always proceeds to Risk (violations list may be empty)

### 4. Risk → Guardrail

**Transition:** Unconditional (linear)

```python
workflow.add_edge("risk", "guardrail")
```

**Rationale:** Risk always proceeds to Guardrail for validation

### 5. Guardrail → Report, Research (retry), or END

**Condition:** Based on `guardrail_result.passed` and `retry_count`

```python
def route_after_guardrail(state: InvestigationState) -> str:
    """
    Route after Guardrail Agent.

    Returns:
        - "report" if validation passed
        - "retry_research" if validation failed and retry allowed
        - "end" if validation failed and max retries reached
    """
    guardrail = state["guardrail_result"]

    if guardrail.passed:
        # Validation passed → Generate report
        return "report"

    elif guardrail.retry_recommended and state["retry_count"] < 2:
        # Validation failed but retry allowed
        state["retry_count"] += 1
        return "retry_research"

    else:
        # Max retries reached or unrecoverable failure
        state["status"] = "failed"
        state["error"] = f"Guardrail validation failed: {guardrail.issues}"
        state["completed_at"] = datetime.utcnow().isoformat()
        return "end"
```

**LangGraph Configuration:**

```python
workflow.add_conditional_edges(
    "guardrail",
    route_after_guardrail,
    {
        "report": "report",
        "retry_research": "research",  # Loop back to research
        "end": END
    }
)
```

### 6. Report → END

**Transition:** Unconditional (terminal)

```python
workflow.add_edge("report", END)
```

**Post-Report Actions:**
- State marked as "completed"
- Report saved to PostgreSQL
- Investigation trace exported
- n8n workflow notified

## Retry Logic

### When Guardrail Validation Fails

**Scenario:** Guardrail detects hallucination or missing evidence

**Action:**
1. Increment `retry_count`
2. Route back to Research Agent
3. Research re-executes with more comprehensive tool calls
4. Policy, Risk, Guardrail re-execute

**Max Retries:** 2

**After Max Retries:**
- Investigation marked as "failed"
- Error message logged
- Manual review triggered

### Retry State Preservation

**Important:** Evidence accumulates across retries

```python
# First attempt
state["evidence"] = [Evidence(...), Evidence(...)]

# After guardrail failure → retry
# Research adds MORE evidence (doesn't replace)
state["evidence"] = [
    Evidence(...),  # From first attempt
    Evidence(...),  # From first attempt
    Evidence(...),  # From retry
    Evidence(...)   # From retry
]
```

## Entry Point

**Graph Entry:** Triage Agent

```python
workflow.set_entry_point("triage")
```

**Rationale:** Every investigation starts with anomaly detection

## Exit Points

**Multiple exit points:**

1. **Early Exit (Triage):** No anomaly detected
   ```python
   triage → END
   ```

2. **Failed Validation:** Guardrail failed after max retries
   ```python
   triage → research → policy → risk → guardrail → END (failed)
   ```

3. **Successful Completion:** Report generated
   ```python
   triage → research → policy → risk → guardrail → report → END
   ```

## Transition Metadata

**Track transitions in state:**

```python
state["agent_history"] = ["triage", "research", "policy", "risk", "guardrail", "research", "policy", "risk", "guardrail", "report"]
```

**Analysis:**
- "research" appears twice → 1 retry
- Total agents: 10 (including retry)

## Error Handling

### Agent Execution Failure

**Scenario:** Agent crashes during execution

**Handling:**

```python
try:
    updated_state = await agent.run(state)
except Exception as e:
    state["status"] = "failed"
    state["error"] = f"Agent {agent.name} failed: {str(e)}"
    state["completed_at"] = datetime.utcnow().isoformat()
    # LangGraph routes to END
```

### Database Connection Failure

**Scenario:** PostgreSQL unavailable during checkpointing

**Handling:**
- LangGraph retries checkpoint save (built-in)
- If persistent failure, investigation fails
- State recovered from last successful checkpoint

## Parallel Execution

**Current design:** Sequential (no parallelism)

**Rationale:**
- Each agent depends on previous agent's output
- Evidence → Policy → Risk → Guardrail (strict dependency chain)

**Future optimization:** Parallelize independent operations within agents
- Example: Research Agent could call multiple tools in parallel
- This is implementation detail, not graph-level parallelism

## Conditional Branching Examples

### Example 1: No Anomaly

```python
# Initial state
{"request_id": "inv_001", ...}

# After Triage
{"triage_output": TriageOutput(anomaly_detected=False), ...}

# Routing decision
route_after_triage(state)  # Returns "end"

# Final state
{"status": "completed", "agent_history": ["triage"]}
```

### Example 2: Successful Investigation

```python
# Triage
anomaly_detected=True → route to research

# Research → Policy → Risk
Linear pipeline

# Guardrail
passed=True → route to report

# Report
Final report generated → END

# agent_history
["triage", "research", "policy", "risk", "guardrail", "report"]
```

### Example 3: Failed Guardrail with Retry

```python
# First attempt
triage → research → policy → risk → guardrail (failed)

# Guardrail
retry_count=0, retry_recommended=True → route to research

# Retry
research → policy → risk → guardrail (passed)

# Report
guardrail passed → route to report

# agent_history
["triage", "research", "policy", "risk", "guardrail", "research", "policy", "risk", "guardrail", "report"]
```

### Example 4: Max Retries Exceeded

```python
# First attempt
guardrail failed, retry_count=0 → retry

# Second attempt
guardrail failed, retry_count=1 → retry

# Third attempt
guardrail failed, retry_count=2 → max retries reached

# Routing
route_after_guardrail(state)  # Returns "end"

# Final state
{
    "status": "failed",
    "error": "Guardrail validation failed after 2 retries",
    "retry_count": 2
}
```

## State Transitions in Code

**Implementation:** `src/agents/graph.py`

```python
from langgraph.graph import StateGraph, END
from .edges.routing import route_after_triage, route_after_guardrail

def build_investigation_graph():
    workflow = StateGraph(InvestigationState)

    # Add nodes
    workflow.add_node("triage", triage_agent.run)
    workflow.add_node("research", research_agent.run)
    workflow.add_node("policy", policy_agent.run)
    workflow.add_node("risk", risk_agent.run)
    workflow.add_node("guardrail", guardrail_agent.run)
    workflow.add_node("report", report_agent.run)

    # Entry point
    workflow.set_entry_point("triage")

    # Conditional edges
    workflow.add_conditional_edges(
        "triage",
        route_after_triage,
        {"research": "research", "end": END}
    )

    workflow.add_conditional_edges(
        "guardrail",
        route_after_guardrail,
        {
            "report": "report",
            "retry_research": "research",
            "end": END
        }
    )

    # Linear edges
    workflow.add_edge("research", "policy")
    workflow.add_edge("policy", "risk")
    workflow.add_edge("risk", "guardrail")
    workflow.add_edge("report", END)

    # Compile
    return workflow.compile(checkpointer=PostgresSaver(...))
```

## Testing Transitions

### Unit Tests

```python
def test_route_after_triage_no_anomaly():
    state = {"triage_output": TriageOutput(anomaly_detected=False)}
    assert route_after_triage(state) == "end"

def test_route_after_triage_anomaly_detected():
    state = {"triage_output": TriageOutput(anomaly_detected=True)}
    assert route_after_triage(state) == "research"

def test_route_after_guardrail_passed():
    state = {"guardrail_result": GuardrailResult(passed=True)}
    assert route_after_guardrail(state) == "report"

def test_route_after_guardrail_retry():
    state = {
        "guardrail_result": GuardrailResult(passed=False, retry_recommended=True),
        "retry_count": 0
    }
    assert route_after_guardrail(state) == "retry_research"

def test_route_after_guardrail_max_retries():
    state = {
        "guardrail_result": GuardrailResult(passed=False, retry_recommended=True),
        "retry_count": 2
    }
    assert route_after_guardrail(state) == "end"
```

### Integration Tests

```python
async def test_full_investigation_flow():
    """Test complete investigation with all transitions"""
    graph = build_investigation_graph()

    initial_state = initialize_state("inv_test", ["tx_100"], "acc_789")

    # Execute graph
    final_state = await graph.ainvoke(initial_state)

    # Assertions
    assert final_state["status"] == "completed"
    assert "report" in final_state["agent_history"]
    assert final_state["final_report"] is not None
```

---

**Implementation File:** `src/agents/edges/routing.py`
**Related ADR:** [001-langgraph-orchestration.md](../decisions/001-langgraph-orchestration.md)
**Status:** Specification Complete
