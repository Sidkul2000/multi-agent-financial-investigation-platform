# Research Agent

## Purpose

**Evidence collection agent** - Gathers supporting evidence from multiple data sources using tools to build a comprehensive evidence bundle.

## Role

Acts as the "investigator" - systematically collects facts, data, and context to support or refute the anomaly detected by Triage Agent.

## Input

```python
InvestigationState:
    request_id: str
    transaction_ids: list[str]
    account_id: str
    triage_output: TriageOutput  # From previous agent
    evidence: list[Evidence]     # Initially empty
```

## Processing Steps

1. **Analyze triage decision**
   - Read `triage_output.reasons` to understand what to investigate
   - Determine investigation scope based on `investigation_level`

2. **Execute tool calls**
   - **Transaction Tool**: Detailed transaction data
   - **RAG Tool**: Related policy documents
   - **FRED Tool**: Macroeconomic context (optional)
   - **Merchant Tool**: Merchant risk categorization

3. **Collect evidence**
   - Each tool result becomes an Evidence object
   - Include source, content, timestamp, relevance_score

4. **Validate completeness**
   - Ensure enough evidence collected for investigation level:
     - LOW: 1-2 evidence pieces
     - MEDIUM: 3-5 evidence pieces
     - DEEP: 5+ evidence pieces

## Output Schema

```python
class Evidence(BaseModel):
    source: str  # Tool name (e.g., "transaction_tool", "rag_tool")
    content: dict  # Tool output
    timestamp: str  # ISO 8601 timestamp
    relevance_score: float  # 0.0-1.0 (how relevant to investigation)

# Updated state
state["evidence"] = [
    Evidence(
        source="transaction_tool",
        content={
            "transaction_id": "tx_123",
            "amount": 15000.00,
            "merchant": "Offshore Wire Services",
            "category": "wire_transfer"
        },
        timestamp="2026-02-16T10:30:45Z",
        relevance_score=0.95
    ),
    Evidence(
        source="merchant_tool",
        content={
            "merchant_id": "merch_456",
            "risk_category": "high",
            "historical_fraud_rate": 0.23
        },
        timestamp="2026-02-16T10:30:47Z",
        relevance_score=0.88
    )
]
```

## Tools Used

### 1. Transaction Tool
**Purpose:** Retrieve detailed transaction data
**Input:**
```python
{
    "transaction_ids": ["tx_123", "tx_456"],
    "include_metadata": true
}
```
**Output:**
```python
{
    "transactions": [
        {
            "id": "tx_123",
            "amount": 15000.00,
            "merchant": "Offshore Wire Services",
            "timestamp": "2026-02-15T14:23:10Z",
            "category": "wire_transfer"
        }
    ]
}
```

### 2. RAG Tool
**Purpose:** Retrieve relevant policy documents
**Input:**
```python
{
    "query": "wire transfer limits and monitoring requirements",
    "top_k": 3
}
```
**Output:**
```python
{
    "documents": [
        {
            "content": "Wire transfers exceeding $10,000 require additional monitoring...",
            "source": "aml_policy.md",
            "relevance_score": 0.92
        }
    ]
}
```

### 3. FRED Tool
**Purpose:** Macroeconomic context
**Input:**
```python
{
    "indicators": ["GDP", "UNRATE"],  # Unemployment rate
    "date": "2026-02-15"
}
```
**Output:**
```python
{
    "GDP": {"value": 2.5, "unit": "percent"},
    "UNRATE": {"value": 3.8, "unit": "percent"}
}
```

### 4. Merchant Tool
**Purpose:** Merchant risk categorization
**Input:**
```python
{
    "merchant_name": "Offshore Wire Services"
}
```
**Output:**
```python
{
    "merchant_id": "merch_456",
    "risk_category": "high",
    "fraud_rate": 0.23
}
```

## LLM Configuration

```python
temperature: 0  # Deterministic tool selection
model: "gemini-1.5-flash"
response_format: "json"  # Structured tool calls
max_tokens: 1000  # Allow multiple tool calls
```

## Prompt Template

See: [.claude/prompts/research_prompt.md](../prompts/research_prompt.md)

## Success Criteria

### Coverage
- **100% of triage reasons addressed** with evidence
- **Minimum evidence pieces met** for investigation level

### Quality
- **Relevance score >= 0.7** for all evidence
- **Tool calls justified** (no unnecessary tool usage)
- **Evidence diversity** (use multiple sources, not just one tool)

### Performance
- **< 5 seconds** end-to-end latency (including all tool calls)
- **< 10 tool calls** per investigation (avoid over-querying)

## Edge Cases

### 1. Tool execution failure
**Handling:** Continue with available evidence, mark tool as failed
```python
state["tool_calls"].append({
    "tool": "fred_tool",
    "status": "failed",
    "error": "API rate limit exceeded"
})
```

### 2. No relevant evidence found
**Handling:** Return empty evidence list with explanation
```python
state["evidence"] = []
state["agent_history"].append("research")
# Note: Guardrail agent will reject this later
```

### 3. Investigation level = LOW
**Optimization:** Use fewer tools (transaction_tool only)
```python
if triage_output.investigation_level == "low":
    # Skip FRED, merchant tools
    tools_to_use = ["transaction_tool"]
```

## Testing Strategy

### Unit Tests
- Test tool call generation (LLM output)
- Test evidence aggregation
- Test tool failure handling

### Integration Tests
- Test with all 4 tools
- Test tool execution via executor
- Test evidence validation

### Test Cases
1. **Deep investigation** - All 4 tools used
2. **Medium investigation** - 3 tools used
3. **Low investigation** - 1-2 tools used
4. **Tool failure** - Graceful degradation
5. **No evidence** - Handled appropriately

## Validation Rules

All outputs must pass:
- ✅ `evidence` list not empty (unless tool failures)
- ✅ Each evidence has `relevance_score >= 0.7`
- ✅ Tool calls match investigation level
- ✅ All tool inputs/outputs schema-validated
- ✅ No duplicate tool calls (caching)

## Metrics to Track

- **Research latency** (target: < 5s)
- **Tool calls per investigation** (by level)
- **Evidence count** (by investigation level)
- **Tool success rate** (% successful calls)
- **Average relevance score**

## Dependencies

- `src/tools/executor.py` - Tool execution sandbox
- `src/tools/implementations/transaction_tool.py`
- `src/tools/implementations/rag_tool.py`
- `src/tools/implementations/fred_tool.py`
- `src/tools/implementations/merchant_tool.py`
- `src/agents/prompts/research.py` - Prompt template

## Example Execution

```python
# Input state (after Triage)
state = {
    "request_id": "inv_123",
    "triage_output": {
        "anomaly_detected": true,
        "investigation_level": "deep",
        "reasons": ["Large wire transfer to high-risk merchant"]
    },
    "evidence": []
}

# Agent execution
research_agent = ResearchAgent()
updated_state = await research_agent.run(state)

# Output state
{
    "request_id": "inv_123",
    "evidence": [
        Evidence(...),  # transaction_tool
        Evidence(...),  # rag_tool
        Evidence(...),  # merchant_tool
    ],
    "tool_calls": [
        {"tool": "transaction_tool", "status": "success", ...},
        {"tool": "rag_tool", "status": "success", ...},
        {"tool": "merchant_tool", "status": "success", ...}
    ],
    "agent_history": ["triage", "research"]
}
```

## Next Agent

→ **Policy Agent** (uses `evidence` to check policy violations)

## Failure Modes

### 1. All tools fail
**Mitigation:** Abort investigation, return error state

### 2. LLM generates invalid tool calls
**Mitigation:** Retry up to 2 times with error feedback

### 3. Tool result doesn't match output schema
**Mitigation:** Tool executor rejects, logged as error

## Tool Call Optimization

### Caching
- **Transaction data**: Cache for 1 hour (Redis)
- **RAG results**: Cache for 24 hours
- **FRED data**: Cache for 7 days
- **Merchant data**: Cache for 24 hours

### Parallel Execution
Execute independent tools in parallel:
```python
results = await asyncio.gather(
    tool_executor.execute("transaction_tool", ...),
    tool_executor.execute("merchant_tool", ...),
    tool_executor.execute("fred_tool", ...)
)
```

## Implementation Checklist

- [ ] Implement `ResearchAgent` class
- [ ] Define `Evidence` Pydantic model
- [ ] Create prompt template (with tool descriptions)
- [ ] Implement tool call parsing (from LLM response)
- [ ] Add parallel tool execution
- [ ] Add tool result caching (Redis)
- [ ] Add unit tests
- [ ] Add integration tests (with real tools)
- [ ] Add OpenTelemetry tracing
- [ ] Log tool calls to Langfuse

---

**Status**: Specification Complete
**Implementation Phase**: Phase 6 (LangGraph Agents)
**Priority**: P0 (Critical evidence collection)
