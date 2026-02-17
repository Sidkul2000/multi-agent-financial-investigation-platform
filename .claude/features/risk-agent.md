# Risk Agent

## Purpose

**Risk scoring agent** - Computes a severity score (0-1) and recommends an action based on evidence and policy violations.

## Role

Acts as the "risk assessor" - quantifies the severity of the investigation findings and provides actionable recommendations.

## Input

```python
InvestigationState:
    request_id: str
    evidence: list[Evidence]  # From Research Agent
    policy_violations: list[PolicyViolation]  # From Policy Agent
    triage_output: TriageOutput  # Original anomaly assessment
    risk_score: RiskScore | None  # Initially None
```

## Processing Steps

1. **Analyze all inputs**
   - Review evidence collected
   - Consider policy violations and severity
   - Factor in triage assessment

2. **Compute risk score (0-1)**
   - Weight multiple risk factors
   - Apply scoring algorithm
   - Ensure deterministic calculation

3. **Identify contributing factors**
   - List specific reasons for score
   - Reference evidence and violations

4. **Recommend action**
   - Based on score thresholds
   - Align with company risk appetite

## Output Schema

```python
class RiskScore(BaseModel):
    score: float = Field(..., ge=0.0, le=1.0)  # 0.0-1.0
    recommended_action: Literal["monitor", "investigate", "escalate", "block"]
    contributing_factors: list[str]  # Specific reasons for score
    confidence: float = Field(..., ge=0.0, le=1.0)  # Confidence in assessment

# Example output
state["risk_score"] = RiskScore(
    score=0.85,
    recommended_action="escalate",
    contributing_factors=[
        "High severity policy violation (AML threshold exceeded)",
        "Transaction with high-risk merchant (fraud rate: 23%)",
        "Amount 10x above account baseline ($15,000 vs $1,200)",
        "Multiple violations in 24-hour period"
    ],
    confidence=0.91
)
```

## Risk Scoring Algorithm

### Scoring Factors

| Factor | Weight | Calculation |
|--------|--------|-------------|
| **Policy Violations** | 40% | Based on severity (critical=1.0, high=0.75, medium=0.5, low=0.25) |
| **Transaction Amount** | 25% | Normalized deviation from baseline |
| **Merchant Risk** | 20% | Merchant risk category |
| **Historical Behavior** | 15% | Account risk profile |

### Score Calculation

```python
def calculate_risk_score(state: InvestigationState) -> float:
    # Policy violation score (0-1)
    violation_score = max([
        severity_to_score(v.severity)
        for v in state["policy_violations"]
    ]) if state["policy_violations"] else 0

    # Amount anomaly score (0-1)
    amount_score = min(
        abs(amount - baseline) / (3 * std_dev),
        1.0
    )

    # Merchant risk score (0-1)
    merchant_score = merchant_risk_category_to_score(merchant_category)

    # Historical risk score (0-1)
    historical_score = account_risk_profile_score

    # Weighted sum
    risk_score = (
        0.40 * violation_score +
        0.25 * amount_score +
        0.20 * merchant_score +
        0.15 * historical_score
    )

    return round(risk_score, 2)
```

### Action Thresholds

| Score Range | Recommended Action | Meaning |
|-------------|-------------------|---------|
| 0.0 - 0.3 | **monitor** | Low risk - passive monitoring |
| 0.3 - 0.6 | **investigate** | Medium risk - active investigation |
| 0.6 - 0.8 | **escalate** | High risk - escalate to compliance team |
| 0.8 - 1.0 | **block** | Critical risk - block account/transaction |

## LLM Configuration

```python
temperature: 0  # Deterministic scoring
model: "gemini-1.5-flash"
response_format: "json"  # Structured risk output
max_tokens: 800
```

## Prompt Template

See: [.claude/prompts/risk_prompt.md](../prompts/risk_prompt.md)

## Success Criteria

### Accuracy
- **90% agreement with manual risk assessments** (on validation set)
- **Risk scores consistent** for similar investigations

### Calibration
- **Score distribution balanced** (not all high or all low)
- **Thresholds align with business outcomes**

### Quality
- **Contributing factors specific** (reference evidence/violations)
- **Confidence >= 0.7** for all assessments
- **Deterministic** (same inputs → same score)

### Performance
- **< 2 seconds** end-to-end latency

## Edge Cases

### 1. No policy violations
**Scoring:** Base on transaction anomaly and merchant risk only
```python
RiskScore(
    score=0.35,  # Medium-low risk
    recommended_action="monitor",
    contributing_factors=[
        "No policy violations found",
        "Transaction amount slightly elevated but within acceptable range"
    ],
    confidence=0.82
)
```

### 2. Multiple critical violations
**Scoring:** Score approaches 1.0
```python
RiskScore(
    score=0.95,
    recommended_action="block",
    contributing_factors=[
        "Critical AML violation (sanctions list match)",
        "High-risk jurisdiction wire transfer",
        "Account previously flagged for suspicious activity"
    ],
    confidence=0.98
)
```

### 3. Conflicting signals
**Scoring:** Weight evidence appropriately
```python
# High amount but legitimate merchant
RiskScore(
    score=0.42,
    recommended_action="investigate",
    contributing_factors=[
        "Large transaction amount ($50,000)",
        "Merchant is low-risk (verified business)",
        "Account has history of large legitimate transactions"
    ],
    confidence=0.75
)
```

## Testing Strategy

### Unit Tests
- Test scoring algorithm with known inputs
- Test action threshold logic
- Test contributing factors generation

### Integration Tests
- Test with real evidence and violations
- Test score consistency across similar cases
- Test confidence calculation

### Test Cases
1. **High-risk case** - Multiple violations, score > 0.8
2. **Low-risk case** - No violations, score < 0.3
3. **Medium-risk case** - Minor violation, score 0.4-0.6
4. **Edge case** - No violations but high amount
5. **Critical case** - Sanctions violation, score → 1.0

## Validation Rules

All outputs must pass:
- ✅ `score` is between 0.0 and 1.0
- ✅ `recommended_action` matches score threshold
- ✅ `contributing_factors` list not empty
- ✅ Each factor references specific evidence/violation
- ✅ `confidence >= 0.7`

## Metrics to Track

- **Risk latency** (target: < 2s)
- **Score distribution** (histogram)
- **Action distribution** (monitor/investigate/escalate/block)
- **Confidence distribution**
- **Manual override rate** (% of scores overridden by humans)

## Dependencies

- `src/agents/state.py` - Evidence, PolicyViolation models
- `src/agents/prompts/risk.py` - Prompt template
- `src/models/llm.py` - Gemini client

## Example Execution

```python
# Input state (after Policy Agent)
state = {
    "request_id": "inv_123",
    "triage_output": {...},
    "evidence": [...],
    "policy_violations": [
        PolicyViolation(severity="high", ...)
    ],
    "risk_score": None
}

# Agent execution
risk_agent = RiskAgent()
updated_state = await risk_agent.run(state)

# Output state
{
    "request_id": "inv_123",
    "risk_score": RiskScore(
        score=0.78,
        recommended_action="escalate",
        contributing_factors=[...],
        confidence=0.89
    ),
    "agent_history": ["triage", "research", "policy", "risk"]
}
```

## Next Agent

→ **Guardrail Agent** (validates risk assessment and all previous outputs)

## Failure Modes

### 1. Insufficient data for scoring
**Mitigation:** Return low confidence score with explanation
```python
RiskScore(
    score=0.5,  # Default to medium
    recommended_action="investigate",
    contributing_factors=["Insufficient data for accurate risk assessment"],
    confidence=0.5  # Low confidence
)
```

### 2. Score doesn't match action threshold
**Mitigation:** Validation layer enforces consistency
```python
def validate_risk_score(risk: RiskScore):
    if risk.score >= 0.8 and risk.recommended_action != "block":
        raise ValidationError("Score 0.8+ requires 'block' action")
```

### 3. Contributing factors don't support score
**Mitigation:** Guardrail Agent will catch this and reject

## Risk Score Calibration

**Calibration process:**
1. Collect 100+ manual risk assessments
2. Train on historical cases
3. Adjust weights to match human judgment
4. Validate on hold-out set
5. Monitor ongoing accuracy

**Calibration metrics:**
- Correlation with manual scores: target > 0.85
- False positive rate (high score, low risk): target < 5%
- False negative rate (low score, high risk): target < 2%

## Special Considerations

### High-Stakes Decisions
- Scores >= 0.8 trigger human review
- "block" actions require dual approval
- Critical violations auto-escalate regardless of score

### Explainability
- Contributing factors must be human-readable
- Each factor must reference specific evidence
- Avoid black-box scoring

### Bias Prevention
- Regular audits for demographic bias
- Score distribution monitored by account type
- Threshold adjustments based on false positive analysis

## Implementation Checklist

- [ ] Implement `RiskAgent` class
- [ ] Define `RiskScore` Pydantic model
- [ ] Implement scoring algorithm (with weights)
- [ ] Create prompt template
- [ ] Add threshold validation logic
- [ ] Add contributing factors generation
- [ ] Add unit tests (scoring algorithm)
- [ ] Add integration tests
- [ ] Calibrate on manual assessments
- [ ] Add OpenTelemetry tracing
- [ ] Log to Langfuse

---

**Status**: Specification Complete
**Implementation Phase**: Phase 6 (LangGraph Agents)
**Priority**: P0 (Critical for decision-making)
