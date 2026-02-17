# Triage Agent

## Purpose

**First agent in the investigation pipeline** - Determines if a financial anomaly exists and assigns the appropriate investigation depth.

## Role

Acts as the "gatekeeper" - prevents unnecessary investigation of normal activity while ensuring suspicious activity is escalated appropriately.

## Input

```python
InvestigationState:
    request_id: str
    transaction_ids: list[str]
    account_id: str
```

## Processing Steps

1. **Load transaction data**
   - Query transaction database for specified transaction_ids
   - Retrieve account profile and historical behavior

2. **Analyze patterns**
   - Compare current transactions to historical baseline
   - Detect statistical anomalies (amount, frequency, merchant type)
   - Consider temporal patterns (time of day, day of week)

3. **Determine anomaly likelihood**
   - Score transactions on multiple dimensions
   - Apply business rules (e.g., large wire transfers)
   - Calculate confidence score

4. **Assign investigation level**
   - **LOW**: Minor deviation, low risk → minimal investigation
   - **MEDIUM**: Moderate anomaly → standard investigation
   - **DEEP**: High anomaly, high risk → comprehensive investigation

## Output Schema

```python
class TriageOutput(BaseModel):
    anomaly_detected: bool  # True if investigation should proceed
    investigation_level: Literal["low", "medium", "deep"]
    reasons: list[str]  # Specific reasons for decision (must be concrete)
    confidence: float   # 0.0-1.0 (must be >= 0.6 to proceed)

# Example output
{
    "anomaly_detected": true,
    "investigation_level": "deep",
    "reasons": [
        "Transaction tx_123 amount $15,000 is 10x above account average $1,200",
        "Transaction tx_123 merchant 'Offshore Wire Services' is in high-risk category",
        "Account acc_789 has 3 similar transactions in past 24 hours (unusual frequency)"
    ],
    "confidence": 0.87
}
```

## Tools Used

- **transaction_tool** (read-only)
  - Query transactions by ID
  - Retrieve account historical data

## LLM Configuration

```python
temperature: 0  # Deterministic decisions
model: "gemini-1.5-flash"
response_format: "json"  # Structured output
max_tokens: 500  # Short, focused response
```

## Prompt Template

See: [.claude/prompts/triage_prompt.md](../prompts/triage_prompt.md)

## Success Criteria

### Accuracy
- **95% precision** on labeled test set (minimize false positives)
- **98% recall** on labeled test set (catch all true anomalies)

### Performance
- **< 2 seconds** end-to-end latency
- **< 500 tokens** LLM response (keep concise)

### Quality
- **Confidence >= 0.7** for proceeding to research
- **Reasons must be specific** (reference transaction IDs, amounts, merchants)
- **No speculative language** ("might", "possibly", "could be")

## Edge Cases

### 1. No anomaly detected
**Output:**
```python
{
    "anomaly_detected": false,
    "investigation_level": "low",  # Still required
    "reasons": ["All transactions within normal range for account"],
    "confidence": 0.95
}
```
**Next step:** Investigation ends (no research needed)

### 2. Low confidence anomaly
**Output:**
```python
{
    "anomaly_detected": true,
    "investigation_level": "low",
    "reasons": ["Transaction amount slightly elevated but within 2 std dev"],
    "confidence": 0.62
}
```
**Next step:** Proceed to research (but flagged as low priority)

### 3. Missing transaction data
**Error handling:** If transactions not found, return error state
```python
state["error"] = "Transactions not found: tx_123, tx_456"
state["status"] = "failed"
```

## Testing Strategy

### Unit Tests
- Test anomaly detection logic
- Test confidence scoring
- Test output schema validation

### Integration Tests
- Test with real transaction database
- Test historical baseline calculation
- Test various anomaly patterns

### Test Cases
1. **Large amount anomaly** - Transaction 10x above average
2. **Frequency anomaly** - Multiple transactions in short timeframe
3. **Merchant anomaly** - High-risk merchant category
4. **Normal activity** - All transactions within baseline
5. **Edge cases** - Missing data, empty transaction list

## Validation Rules

All outputs must pass:
- ✅ `confidence >= 0.6` (reject if lower)
- ✅ `reasons` list not empty
- ✅ Each reason references specific transaction IDs
- ✅ No speculative language in reasons
- ✅ Valid investigation_level value

## Metrics to Track

- **Triage latency** (target: < 2s)
- **Anomaly detection rate** (% of investigations flagged)
- **Investigation level distribution** (low/medium/deep ratio)
- **Confidence score distribution**
- **False positive rate** (validated manually)

## Dependencies

- `src/tools/implementations/transaction_tool.py` - Transaction queries
- `src/data/repositories/transaction_repository.py` - Data access
- `src/agents/prompts/triage.py` - Prompt template
- `src/models/llm.py` - Gemini client

## Example Execution

```python
# Input state
state = {
    "request_id": "inv_123",
    "transaction_ids": ["tx_100", "tx_101", "tx_102"],
    "account_id": "acc_789"
}

# Agent execution
triage_agent = TriageAgent()
updated_state = await triage_agent.run(state)

# Output state
{
    "request_id": "inv_123",
    "transaction_ids": ["tx_100", "tx_101", "tx_102"],
    "account_id": "acc_789",
    "triage_output": {
        "anomaly_detected": true,
        "investigation_level": "deep",
        "reasons": ["Transaction tx_100 amount $25,000 exceeds daily limit"],
        "confidence": 0.92
    },
    "agent_history": ["triage"],
    "llm_calls": [
        {
            "agent": "triage",
            "prompt_tokens": 245,
            "completion_tokens": 87,
            "model": "gemini-1.5-flash"
        }
    ]
}
```

## Next Agent

- **If `anomaly_detected == false`**: Investigation ends
- **If `anomaly_detected == true`**: → Research Agent

## Failure Modes

### 1. LLM returns invalid JSON
**Mitigation:** Retry up to 2 times, then fail investigation

### 2. Confidence too low (< 0.6)
**Mitigation:** Log warning, end investigation (don't proceed with low confidence)

### 3. Tool call fails (database unavailable)
**Mitigation:** Return error state, retry at n8n layer

## Implementation Checklist

- [ ] Implement `TriageAgent` class in `src/agents/nodes/triage_agent.py`
- [ ] Define `TriageOutput` Pydantic model in `src/agents/state.py`
- [ ] Create prompt template in `src/agents/prompts/triage.py`
- [ ] Add unit tests in `tests/unit/test_agents/test_triage_agent.py`
- [ ] Add integration tests in `tests/integration/test_agent_pipeline.py`
- [ ] Validate confidence threshold enforcement
- [ ] Add OpenTelemetry tracing decorators
- [ ] Log to Langfuse for LLM calls
- [ ] Document in `.claude/changes/phase-06-langgraph-agents.md`

---

**Status**: Specification Complete
**Implementation Phase**: Phase 6 (LangGraph Agents)
**Priority**: P0 (First agent in pipeline)
