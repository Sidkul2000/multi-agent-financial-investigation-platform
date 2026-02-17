# Multi-Agent Investigation System

LangGraph-based autonomous investigation pipeline for financial fraud detection and compliance.

## Architecture

### 6-Agent Pipeline

```
Triage → Research → Policy → Risk → Guardrail → Report
```

1. **Triage Agent** - Detects anomalies, assigns investigation priority
2. **Research Agent** - Collects evidence using tools (database queries, RAG, external APIs)
3. **Policy Agent** - Checks compliance violations via RAG policy retrieval
4. **Risk Agent** - Calculates comprehensive risk scores with weighted factors
5. **Guardrail Agent** - Validates evidence quality, confidence, and citations
6. **Report Agent** - Generates final audit report with recommendations

### State Management

All agents operate on a shared `InvestigationState` (TypedDict):

- **Input fields**: `investigation_id`, `account_id`, `transaction_ids`, `trigger_reason`
- **Agent outputs**: Each agent updates specific state fields
- **Accumulators**: Fields like `evidence`, `policy_violations`, `agent_history` use `operator.add` to aggregate across agents
- **Execution metadata**: Timestamps, error tracking, token usage

### Conditional Routing

- **After Triage**: If dismissed → skip to Report
- **After Guardrail**: If critical failure → abort investigation
- **Otherwise**: Sequential execution through all agents

## Usage

### Basic Usage

```python
from src.agents import run_investigation

# Run investigation
final_state = run_investigation(
    investigation_id="INV-001",
    account_id="ACC0001",
    transaction_ids=["TX001", "TX002"],
    trigger_reason="Large transaction spike detected",
    with_checkpointer=False,  # Set to True for PostgreSQL persistence
)

# Check results
print(f"Risk Level: {final_state['risk_level']}")
print(f"Violations: {len(final_state['policy_violations'])}")
```

### Advanced Usage with Checkpointing

```python
from src.agents import InvestigationGraph, create_initial_state
from langgraph.checkpoint.postgres import PostgresSaver

# Create graph with checkpointer
graph = InvestigationGraph()
checkpointer = PostgresSaver.from_conn_string("postgresql://...")

# Create initial state
initial_state = create_initial_state(
    investigation_id="INV-002",
    account_id="ACC0002",
    transaction_ids=["TX003"],
    trigger_reason="Policy violation detected",
)

# Run with state persistence
final_state = graph.invoke(
    initial_state,
    config={"configurable": {"thread_id": "INV-002"}},
    checkpointer=checkpointer,
)
```

### Async Execution

```python
import asyncio
from src.agents import InvestigationGraph, create_initial_state

async def run_async_investigation():
    graph = InvestigationGraph()
    initial_state = create_initial_state(...)
    final_state = await graph.ainvoke(initial_state)
    return final_state

# Run
final_state = asyncio.run(run_async_investigation())
```

## Agent Details

### 1. Triage Agent

**Purpose**: Detect anomalies and decide if investigation should proceed

**Tools**:
- `get_account` - Fetch account details
- `get_account_transactions` - Fetch recent transactions
- `get_account_statistics` - Calculate transaction statistics

**Outputs**:
- `triage_decision` - "investigate", "escalate", or "dismiss"
- `triage_priority` - "low", "medium", "high", "critical"
- `investigation_type` - "fraud", "aml", "kyc", "sanctions"
- `triage_rationale` - Explanation of decision

**Temperature**: 0.0 (deterministic decisions)

### 2. Research Agent

**Purpose**: Collect comprehensive evidence from multiple sources

**Tools**:
- All transaction tools (queries, statistics, fraud detection)
- All account tools (profile, risk assessment)
- Policy search tool (RAG retrieval)

**Outputs**:
- `account_profile` - Account details and history
- `transaction_analysis` - Transaction patterns and statistics
- `suspicious_patterns` - List of detected patterns
- `evidence` - Evidence items collected

**Temperature**: 0.1 (mostly deterministic, slight creativity for pattern detection)

### 3. Policy Agent

**Purpose**: Check compliance violations using RAG policy retrieval

**Tools**:
- `search_policy` - Semantic search over policy documents

**Outputs**:
- `policy_violations` - List of violations with severity
- `compliance_citations` - Policy references with citations
- `regulatory_concerns` - Regulatory issues identified

**Temperature**: 0.0 (deterministic compliance checking)

### 4. Risk Agent

**Purpose**: Calculate comprehensive risk scores

**Risk Factors**:
1. Suspicious patterns (weight: 0.25)
2. Policy violations (weight: 0.30)
3. Account risk profile (weight: 0.15)
4. Historical fraud rate (weight: 0.20)
5. Investigation priority (weight: 0.10)

**Outputs**:
- `risk_score` - Overall risk 0-1
- `risk_level` - "low" (<0.3), "medium" (0.3-0.6), "high" (0.6-0.85), "critical" (>0.85)
- `risk_factors` - Individual factor scores
- `risk_breakdown` - Risk by category (transaction, account, compliance, behavioral)

**Temperature**: 0.0 (deterministic scoring)

### 5. Guardrail Agent

**Purpose**: Validate investigation quality and prevent hallucinations

**Validation Checks**:
1. **Evidence Backing** - All claims backed by evidence
2. **Confidence Thresholds** - Confidence scores meet minimums (0.6)
3. **Citation Presence** - Policy violations have citations
4. **Speculative Language** - Detect "might", "possibly", "perhaps"
5. **Consistency Checks** - Validate outputs are consistent
6. **Risk Calculation** - Verify risk scores match levels

**Outputs**:
- `guardrail_passed` - Whether all checks passed
- `confidence_score` - Overall confidence 0-1
- `evidence_quality` - "weak", "moderate", "strong"
- `guardrail_violations` - List of failed checks

**Temperature**: 0.0 (deterministic validation)

### 6. Report Agent

**Purpose**: Generate comprehensive audit report

**Report Sections**:
1. **Summary** - Investigation metadata
2. **Findings** - Patterns, violations, evidence summary
3. **Risk Assessment** - Risk scores and rationale
4. **Quality Metrics** - Confidence, evidence quality, guardrails
5. **Recommendations** - Actionable recommendations based on risk level
6. **Next Steps** - Concrete follow-up actions
7. **Conclusion** - Executive summary

**Outputs**:
- `final_report` - Complete report structure
- `recommendations` - List of recommendations
- `next_steps` - List of next steps
- `status` - "completed" or "failed"

**Temperature**: 0.3 (some creativity for natural language generation)

## State Persistence

### In-Memory (Testing)

No checkpointer → state lost after execution:

```python
run_investigation(..., with_checkpointer=False)
```

### PostgreSQL (Production)

With checkpointer → state persisted for replay/debugging:

```python
from langgraph.checkpoint.postgres import PostgresSaver

checkpointer = PostgresSaver.from_conn_string(
    "postgresql://user:pass@localhost/dbname"
)

graph.invoke(initial_state, checkpointer=checkpointer)
```

**Benefits**:
- State replay for debugging
- Resume interrupted investigations
- Audit trail of all state changes
- Time-travel debugging

## Error Handling

### Agent-Level Errors

Each agent catches exceptions and updates state:

```python
try:
    # Agent logic
except Exception as e:
    error_state["errors"].append({
        "agent": self.name,
        "error": str(e),
        "type": type(e).__name__,
    })
    return error_state
```

### Graph-Level Errors

Graph catches failures and marks investigation as failed:

```python
final_state["status"] = "failed"
final_state["error_message"] = str(e)
```

### Guardrail Failures

Critical guardrail failures abort the investigation:

```python
# In graph routing
if critical_violations:
    return "fail"  # Routes to END, skips report
```

## Observability

### Agent Execution History

All agent executions logged:

```python
agent_history = final_state["agent_history"]
# [{"agent": "TriageAgent", "action": "execute", "timestamp": "...", "details": {...}}]
```

### Tool Execution Log

All tool calls tracked:

```python
tool_calls = final_state["tool_calls"]
# [{"tool": "get_account", "arguments": {...}, "result": {...}, "timestamp": "..."}]
```

### LLM Call Tracking

All LLM invocations logged:

```python
llm_calls = final_state["llm_calls"]
# [{"agent": "TriageAgent", "prompt": "...", "response": "...", "tokens": 150}]
```

### Cost Tracking

Total tokens and cost calculated:

```python
total_tokens = final_state["total_tokens"]
total_cost = final_state["total_cost"]
```

## Testing

### Unit Tests

Test individual agents:

```python
pytest tests/agents/test_triage_agent.py
```

### Integration Tests

Test complete pipeline:

```python
python scripts/test_agents.py
```

### Example Scenarios

```python
# High-risk fraud investigation
python examples/simple_investigation.py
```

## Configuration

### Environment Variables

```bash
# LLM Configuration
GOOGLE_API_KEY=your_gemini_api_key

# Database
DATABASE_URL=postgresql://user:pass@localhost/dbname

# RAG Configuration
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
VECTOR_STORE_PATH=data/vector_stores/policies_faiss.index
```

### Agent Parameters

Customize in agent initialization:

```python
from src.agents import TriageAgent

agent = TriageAgent()
agent.temperature = 0.2  # Adjust LLM temperature
```

## Production Checklist

- [ ] Set up PostgreSQL checkpointer for state persistence
- [ ] Configure OpenTelemetry tracing
- [ ] Enable Langfuse LLM logging
- [ ] Set up monitoring alerts for guardrail failures
- [ ] Configure rate limiting for external API calls
- [ ] Enable audit logging to PostgreSQL
- [ ] Set up cost tracking and budgets
- [ ] Configure error alerting (Sentry, etc.)
- [ ] Enable distributed tracing for debugging

## Performance

### Expected Latency

- Triage: ~1-2s
- Research: ~3-5s (depends on tool calls)
- Policy: ~2-3s (depends on RAG retrieval)
- Risk: ~1-2s
- Guardrail: ~1s
- Report: ~2-3s

**Total**: ~10-16 seconds for complete investigation

### Optimization Tips

1. **Batch tool calls** - Research agent executes tools in parallel
2. **Cache policy embeddings** - FAISS index pre-built
3. **Use connection pooling** - PostgreSQL connections reused
4. **Enable async execution** - Use `ainvoke()` for async workflows
5. **Limit LLM token usage** - Keep prompts concise

## Troubleshooting

### Common Issues

**Issue**: "Tool execution failed"
- Check database connection
- Verify account/transaction IDs exist
- Check tool argument validation

**Issue**: "Guardrails failed"
- Review `guardrail_violations` for specific failures
- Check evidence quality and citations
- Verify confidence thresholds

**Issue**: "Investigation status: failed"
- Check `errors` list in state
- Review agent execution history
- Check LLM API key and quota

### Debug Mode

Enable verbose logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### State Inspection

Print full state for debugging:

```python
import json
print(json.dumps(final_state, indent=2, default=str))
```

## Next Steps

- Implement n8n workflow integration (Phase 9)
- Add FastAPI endpoints (Phase 9)
- Build investigation dashboard (Phase 10)
- Add real-time monitoring (Grafana dashboards)
- Implement investigation replay feature
- Add multi-investigation batch processing
