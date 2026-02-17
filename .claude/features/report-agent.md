# Report Agent

## Purpose

**Final report generation agent** - Produces a structured, auditable investigation report after all validations pass.

## Role

Acts as the "report writer" - synthesizes all investigation findings into a comprehensive, human-readable report for compliance officers.

## Input

```python
InvestigationState:
    request_id: str
    account_id: str
    transaction_ids: list[str]
    triage_output: TriageOutput
    evidence: list[Evidence]
    policy_violations: list[PolicyViolation]
    risk_score: RiskScore
    guardrail_result: GuardrailResult  # Must have passed=True
    final_report: dict | None  # Initially None
```

## Processing Steps

1. **Synthesize findings**
   - Review all agent outputs
   - Identify key findings

2. **Generate executive summary**
   - High-level overview (2-3 sentences)
   - Risk level and recommended action

3. **Detail reasoning steps**
   - Explain each agent's contribution
   - Show investigation flow

4. **List supporting evidence**
   - All evidence with sources
   - Link evidence to conclusions

5. **Provide decision recommendation**
   - Based on risk score
   - Actionable next steps

6. **Calculate confidence**
   - Overall investigation confidence
   - Based on agent confidences

## Output Schema

```python
class FinalReport(BaseModel):
    # Executive summary
    summary: str  # 2-3 sentences, high-level overview

    # Investigation details
    risk_level: Literal["low", "medium", "high", "critical"]
    risk_score: float  # 0.0-1.0
    recommended_action: Literal["monitor", "investigate", "escalate", "block"]

    # Reasoning
    reasoning_steps: list[str]  # Step-by-step investigation process

    # Evidence
    supporting_evidence: list[dict]  # All evidence with sources

    # Violations
    policy_violations_summary: list[dict]  # Violations with citations

    # Confidence
    confidence: float  # Overall investigation confidence

    # Decision
    decision: str  # Final recommendation with justification

    # Metadata
    investigation_id: str
    account_id: str
    timestamp: str
    total_cost_usd: float  # LLM cost

# Example output
state["final_report"] = {
    "summary": "Investigation detected high-risk wire transfer activity with AML policy violations. Transaction of $15,000 to high-risk merchant exceeds monitoring thresholds and requires immediate escalation.",

    "risk_level": "high",
    "risk_score": 0.85,
    "recommended_action": "escalate",

    "reasoning_steps": [
        "Triage detected transaction anomaly (10x above baseline)",
        "Research collected evidence from transaction database and merchant categorization",
        "Policy analysis identified AML violation (wire transfer limit exceeded)",
        "Risk assessment computed score of 0.85 based on severity and amount",
        "Guardrail validation confirmed all findings evidence-backed"
    ],

    "supporting_evidence": [
        {
            "source": "transaction_tool",
            "summary": "Transaction tx_123: $15,000 wire transfer",
            "relevance": 0.95
        },
        {
            "source": "merchant_tool",
            "summary": "Merchant 'Offshore Wire Services' categorized as high-risk",
            "relevance": 0.88
        }
    ],

    "policy_violations_summary": [
        {
            "policy": "AML Policy Section 3.2.1",
            "violation": "Wire transfer exceeds $10,000 threshold",
            "severity": "high",
            "citation": "All wire transfers exceeding $10,000 must undergo enhanced due diligence..."
        }
    ],

    "confidence": 0.89,

    "decision": "ESCALATE to compliance team for immediate review. Account should be flagged for enhanced monitoring. Transaction should be held pending compliance approval.",

    "investigation_id": "inv_123",
    "account_id": "acc_789",
    "timestamp": "2026-02-16T10:35:22Z",
    "total_cost_usd": 0.0012
}
```

## LLM Configuration

```python
temperature: 0.3  # Slightly creative for natural language
model: "gemini-1.5-flash"
response_format: "json"
max_tokens: 2000  # Allow detailed report
```

## Prompt Template

See: [.claude/prompts/report_prompt.md](../prompts/report_prompt.md)

## Success Criteria

### Clarity
- **Summary understandable by non-technical users**
- **Reasoning steps logically ordered**
- **Decision clearly stated with justification**

### Completeness
- **All evidence included**
- **All violations documented**
- **Confidence scores explained**

### Actionability
- **Recommended action specific** (not vague)
- **Next steps clearly defined**

### Performance
- **< 3 seconds** end-to-end latency

## Edge Cases

### 1. No violations, low risk
**Report:**
```python
{
    "summary": "Investigation found no policy violations. Transactions are within normal parameters for account.",
    "risk_level": "low",
    "recommended_action": "monitor",
    "decision": "No immediate action required. Continue standard monitoring."
}
```

### 2. High confidence, high risk
**Report:**
```python
{
    "summary": "Critical AML violation detected with high confidence. Immediate action required.",
    "risk_level": "critical",
    "recommended_action": "block",
    "decision": "BLOCK account immediately. Escalate to compliance officer and file SAR.",
    "confidence": 0.96
}
```

### 3. Multiple violations
**Report:**
```python
{
    "policy_violations_summary": [
        {"policy": "AML Policy 3.2.1", ...},
        {"policy": "Fraud Detection 2.1", ...},
        {"policy": "Transaction Limits 1.5", ...}
    ],
    "decision": "Multiple policy violations detected. Escalate to compliance review board."
}
```

## Testing Strategy

### Unit Tests
- Test report generation logic
- Test summary creation
- Test reasoning step formatting

### Integration Tests
- Test with complete investigation state
- Test PostgreSQL storage
- Test trace export

### Test Cases
1. **High-risk report** - Multiple violations, high score
2. **Low-risk report** - No violations, low score
3. **Medium-risk report** - Single violation, medium score
4. **Edge case** - Anomaly but no violations

## Validation Rules

All outputs must pass:
- ✅ `summary` is 2-5 sentences
- ✅ `reasoning_steps` list not empty
- ✅ `supporting_evidence` matches state["evidence"]
- ✅ `confidence` is 0.0-1.0
- ✅ `decision` is clear and actionable

## Metrics to Track

- **Report generation latency** (target: < 3s)
- **Report length** (tokens)
- **Confidence distribution**
- **Action distribution** (monitor/investigate/escalate/block)
- **Manual override rate** (% changed by humans)

## Dependencies

- `src/agents/state.py` - All state models
- `src/agents/prompts/report.py` - Prompt template
- `src/data/repositories/investigation_repository.py` - PostgreSQL storage
- `src/observability/investigation_trace.py` - Trace export

## Example Execution

```python
# Input state (after Guardrail)
state = {
    "request_id": "inv_123",
    "triage_output": {...},
    "evidence": [...],
    "policy_violations": [...],
    "risk_score": {...},
    "guardrail_result": GuardrailResult(passed=True),
    "final_report": None
}

# Agent execution
report_agent = ReportAgent()
updated_state = await report_agent.run(state)

# Output state
{
    "request_id": "inv_123",
    "final_report": {
        "summary": "...",
        "risk_level": "high",
        ...
    },
    "status": "completed",
    "agent_history": ["triage", "research", "policy", "risk", "guardrail", "report"]
}
```

## Post-Report Actions

1. **Store in PostgreSQL**
   ```python
   investigation_repo.create(Investigation(
       id=state["request_id"],
       report=state["final_report"],
       risk_score=state["risk_score"].score,
       status="completed"
   ))
   ```

2. **Export investigation trace**
   ```python
   trace_exporter.export(state, output_dir=Path("./traces"))
   ```

3. **Send to n8n for post-processing**
   - High-risk: Send alert
   - Medium-risk: Add to review queue
   - Low-risk: Log only

## Next Steps

→ **END** (investigation complete)
- Report stored in PostgreSQL
- Trace exported to `investigation_trace.json`
- n8n workflow handles notifications

## Failure Modes

### 1. Report generation fails
**Mitigation:** Retry up to 2 times, then return error state

### 2. PostgreSQL storage fails
**Mitigation:** Log error, store in Redis temporarily, retry later

### 3. Trace export fails
**Mitigation:** Log warning, continue (trace not critical for report)

## Report Quality Standards

### Executive Summary
- **2-3 sentences max**
- **Include risk level and key finding**
- **Avoid technical jargon**

### Reasoning Steps
- **Chronological order** (triage → research → policy → risk → guardrail)
- **One sentence per step**
- **Reference specific findings**

### Supporting Evidence
- **All evidence included** (no cherry-picking)
- **Relevance scores shown**
- **Sources clearly identified**

### Decision
- **Clear action verb** (monitor, investigate, escalate, block)
- **Justification provided**
- **Next steps specified**

## Human Review Triggers

Automatically flag for human review if:
- Risk score >= 0.8
- Confidence < 0.7
- Multiple critical violations
- Recommended action = "block"

## Implementation Checklist

- [ ] Implement `ReportAgent` class
- [ ] Define `FinalReport` Pydantic model
- [ ] Create prompt template (with examples)
- [ ] Implement report synthesis logic
- [ ] Add PostgreSQL storage integration
- [ ] Add investigation trace export
- [ ] Add unit tests (report generation)
- [ ] Add integration tests (full pipeline)
- [ ] Validate report quality standards
- [ ] Add OpenTelemetry tracing
- [ ] Log to Langfuse
- [ ] Document in `.claude/changes/`

---

**Status**: Specification Complete
**Implementation Phase**: Phase 6 (LangGraph Agents)
**Priority**: P0 (Final output, critical)
