# Agent State Schema

## Purpose

Defines the **shared state object** passed between all agents in the LangGraph investigation pipeline. This state contains all investigation data, agent outputs, and execution metadata.

## State Design Principles

1. **Immutability**: Each agent reads the current state and returns updated state (functional style)
2. **Accumulators**: Some fields accumulate across agents (evidence, tool_calls, llm_calls)
3. **Type Safety**: All state fields defined with Pydantic models
4. **Checkpointing**: State persisted to PostgreSQL after each agent for replay/debugging

## Complete State Schema

```python
# src/agents/state.py
from typing import TypedDict, Annotated, Literal
from pydantic import BaseModel, Field
import operator

# ============================================================================
# Agent Output Models
# ============================================================================

class TriageOutput(BaseModel):
    """Output from Triage Agent"""
    anomaly_detected: bool
    investigation_level: Literal["low", "medium", "deep"]
    reasons: list[str]  # Specific reasons (must reference transaction IDs)
    confidence: float = Field(..., ge=0.0, le=1.0)


class Evidence(BaseModel):
    """Evidence collected by Research Agent"""
    source: str  # Tool name
    content: dict  # Tool output
    timestamp: str  # ISO 8601
    relevance_score: float = Field(..., ge=0.0, le=1.0)


class PolicyViolation(BaseModel):
    """Policy violation identified by Policy Agent"""
    policy_section: str  # e.g., "AML Policy 3.2.1"
    description: str  # Human-readable violation
    citation: str  # Direct quote from policy document
    severity: Literal["low", "medium", "high", "critical"]
    evidence_ids: list[str]  # References to Evidence list indices


class RiskScore(BaseModel):
    """Risk assessment from Risk Agent"""
    score: float = Field(..., ge=0.0, le=1.0)
    recommended_action: Literal["monitor", "investigate", "escalate", "block"]
    contributing_factors: list[str]  # Specific reasons for score
    confidence: float = Field(..., ge=0.0, le=1.0)


class GuardrailResult(BaseModel):
    """Validation result from Guardrail Agent"""
    passed: bool
    issues: list[str]  # Validation failures (empty if passed)
    modifications_made: list[str]  # Auto-fixes applied
    retry_recommended: bool


class FinalReport(BaseModel):
    """Final investigation report from Report Agent"""
    summary: str
    risk_level: Literal["low", "medium", "high", "critical"]
    risk_score: float
    recommended_action: Literal["monitor", "investigate", "escalate", "block"]
    reasoning_steps: list[str]
    supporting_evidence: list[dict]
    policy_violations_summary: list[dict]
    confidence: float
    decision: str
    investigation_id: str
    account_id: str
    timestamp: str
    total_cost_usd: float


# ============================================================================
# Investigation State (LangGraph State)
# ============================================================================

class InvestigationState(TypedDict):
    """
    Shared state passed between all agents.

    TypedDict is required by LangGraph for type-safe state management.
    Annotated fields with operator.add are accumulators (lists that grow).
    """

    # ========================================================================
    # Input Fields (initialized at investigation start)
    # ========================================================================

    request_id: str  # Unique investigation ID
    transaction_ids: list[str]  # Transaction IDs to investigate
    account_id: str  # Account ID under investigation

    # ========================================================================
    # Agent Outputs (populated by agents during pipeline)
    # ========================================================================

    triage_output: TriageOutput | None
    evidence: Annotated[list[Evidence], operator.add]  # Accumulates across agents
    policy_violations: list[PolicyViolation]
    risk_score: RiskScore | None
    guardrail_result: GuardrailResult | None
    final_report: FinalReport | None

    # ========================================================================
    # Execution Metadata (tracks investigation progress)
    # ========================================================================

    current_agent: str  # Name of currently executing agent
    agent_history: Annotated[list[str], operator.add]  # Execution order
    tool_calls: Annotated[list[dict], operator.add]  # All tool executions
    llm_calls: Annotated[list[dict], operator.add]  # All LLM calls with tokens

    # ========================================================================
    # Control Flow (routing between agents)
    # ========================================================================

    next_step: str | None  # Next agent or "end"
    error: str | None  # Error message if investigation failed
    status: Literal["pending", "in_progress", "completed", "failed"]
    retry_count: int  # Number of retries (for guardrail failures)

    # ========================================================================
    # Timestamps
    # ========================================================================

    created_at: str  # Investigation start time (ISO 8601)
    completed_at: str | None  # Investigation end time
```

## State Initialization

When investigation starts:

```python
def initialize_state(
    request_id: str,
    transaction_ids: list[str],
    account_id: str
) -> InvestigationState:
    """Initialize investigation state"""
    return {
        # Input
        "request_id": request_id,
        "transaction_ids": transaction_ids,
        "account_id": account_id,

        # Agent outputs (all None initially)
        "triage_output": None,
        "evidence": [],  # Empty accumulator
        "policy_violations": [],
        "risk_score": None,
        "guardrail_result": None,
        "final_report": None,

        # Metadata
        "current_agent": "triage",
        "agent_history": [],  # Empty accumulator
        "tool_calls": [],  # Empty accumulator
        "llm_calls": [],  # Empty accumulator

        # Control flow
        "next_step": "triage",
        "error": None,
        "status": "pending",
        "retry_count": 0,

        # Timestamps
        "created_at": datetime.utcnow().isoformat(),
        "completed_at": None
    }
```

## State Flow Through Pipeline

### 1. Triage Agent

**Input:**
```python
{
    "request_id": "inv_123",
    "transaction_ids": ["tx_100"],
    "account_id": "acc_789",
    ...
}
```

**Output:**
```python
{
    ...
    "triage_output": TriageOutput(...),
    "agent_history": ["triage"],
    "llm_calls": [{"agent": "triage", ...}],
    "current_agent": "triage",
    "next_step": "research"  # If anomaly detected
}
```

### 2. Research Agent

**Input:** State from Triage

**Output:**
```python
{
    ...
    "triage_output": TriageOutput(...),
    "evidence": [Evidence(...), Evidence(...)],  # Accumulated
    "agent_history": ["triage", "research"],  # Accumulated
    "tool_calls": [
        {"tool": "transaction_tool", ...},
        {"tool": "merchant_tool", ...}
    ],  # Accumulated
    "llm_calls": [
        {"agent": "triage", ...},
        {"agent": "research", ...}
    ],  # Accumulated
    "current_agent": "research",
    "next_step": "policy"
}
```

### 3. Policy Agent

**Input:** State from Research

**Output:**
```python
{
    ...
    "evidence": [...],
    "policy_violations": [PolicyViolation(...)],
    "agent_history": ["triage", "research", "policy"],
    "next_step": "risk"
}
```

### 4. Risk Agent

**Input:** State from Policy

**Output:**
```python
{
    ...
    "policy_violations": [...],
    "risk_score": RiskScore(...),
    "agent_history": ["triage", "research", "policy", "risk"],
    "next_step": "guardrail"
}
```

### 5. Guardrail Agent

**Input:** State from Risk

**Output (if passed):**
```python
{
    ...
    "guardrail_result": GuardrailResult(passed=True, ...),
    "agent_history": [..., "guardrail"],
    "next_step": "report"
}
```

**Output (if failed):**
```python
{
    ...
    "guardrail_result": GuardrailResult(passed=False, ...),
    "retry_count": 1,
    "next_step": "research"  # Retry from research
}
```

### 6. Report Agent

**Input:** State from Guardrail (passed=True)

**Output:**
```python
{
    ...
    "final_report": FinalReport(...),
    "agent_history": [..., "report"],
    "status": "completed",
    "completed_at": "2026-02-16T10:35:22Z",
    "next_step": None  # End
}
```

## Accumulator Fields

**Fields with `Annotated[list[T], operator.add]`** accumulate across agents:

```python
# Example: evidence accumulator
state["evidence"] = []  # Initially empty

# Research agent adds evidence
state["evidence"].extend([Evidence(...), Evidence(...)])

# Now state["evidence"] = [Evidence(...), Evidence(...)]

# Policy agent reads evidence (doesn't modify)
violations = find_violations(state["evidence"])

# State maintains accumulated evidence through pipeline
```

**Accumulator fields:**
- `evidence`: All evidence collected (grows during Research)
- `agent_history`: Execution order (grows with each agent)
- `tool_calls`: All tool executions (grows during Research)
- `llm_calls`: All LLM calls with tokens (grows with each agent)

## State Persistence

**PostgreSQL Checkpointing:**

After each agent, LangGraph automatically saves state to PostgreSQL:

```python
# LangGraph checkpoint structure
{
    "thread_id": "inv_123",  # request_id
    "checkpoint_id": "checkpoint_2",  # After research agent
    "state": InvestigationState,  # Full state JSON
    "metadata": {
        "agent": "research",
        "timestamp": "2026-02-16T10:30:45Z"
    }
}
```

**Benefits:**
- **Replay**: Restart investigation from any checkpoint
- **Debugging**: Inspect state at each step
- **Recovery**: Resume after failures

## State Validation

**Validation at each agent:**

```python
class TriageAgent:
    async def run(self, state: InvestigationState) -> InvestigationState:
        # Validate input
        assert state["request_id"], "Missing request_id"
        assert state["transaction_ids"], "Missing transaction_ids"

        # Execute agent logic
        triage_output = await self.execute(state)

        # Validate output
        assert isinstance(triage_output, TriageOutput)
        assert triage_output.confidence >= 0.6, "Confidence too low"

        # Update state
        state["triage_output"] = triage_output
        state["agent_history"].append("triage")

        return state
```

## State Access Patterns

### Reading Previous Agent Outputs

```python
# Policy Agent reads Research Agent's evidence
evidence_list = state["evidence"]

# Risk Agent reads Policy Agent's violations
violations = state["policy_violations"]
```

### Checking Investigation History

```python
# Check if agent already executed
if "research" in state["agent_history"]:
    # Research already done, skip
    pass
```

### Error Handling

```python
# Set error state
state["error"] = "Transaction data not found"
state["status"] = "failed"
state["next_step"] = None  # End investigation
```

## State Size Considerations

**Typical state size:**
- Input: ~500 bytes
- Evidence (5 items): ~2 KB
- Policy violations (3 items): ~1.5 KB
- LLM calls (6 agents): ~1 KB
- **Total: ~5 KB per investigation**

**PostgreSQL storage:**
- State stored as JSONB column
- Indexed on `request_id` for fast lookup
- Retention: Permanent (for audit)

## Testing State Transformations

```python
def test_triage_agent_state_update():
    # Initial state
    state = initialize_state("inv_123", ["tx_100"], "acc_789")

    # Run agent
    updated_state = await triage_agent.run(state)

    # Assertions
    assert updated_state["triage_output"] is not None
    assert "triage" in updated_state["agent_history"]
    assert len(updated_state["llm_calls"]) == 1
```

## State Schema Evolution

**Adding new fields (backward compatible):**

```python
# Old state (before change)
InvestigationState:
    request_id: str
    ...

# New state (after change)
InvestigationState:
    request_id: str
    priority: Literal["low", "medium", "high"] = "medium"  # Default value
    ...
```

**Migration strategy:**
1. Add field with default value
2. Update agents to populate field
3. Update tests
4. Deploy

---

**Implementation File:** `src/agents/state.py`
**Related ADR:** [001-langgraph-orchestration.md](../decisions/001-langgraph-orchestration.md)
**Status:** Specification Complete
