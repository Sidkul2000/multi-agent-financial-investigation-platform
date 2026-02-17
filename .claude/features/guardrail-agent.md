# Guardrail Agent

## Purpose

**Safety and validation agent** - Validates all agent outputs to prevent hallucinations, unsupported claims, and low-quality investigation reports.

## Role

Acts as the "quality gatekeeper" - ensures investigation findings are grounded in evidence and meet quality standards before final report generation.

## Input

```python
InvestigationState:
    request_id: str
    triage_output: TriageOutput
    evidence: list[Evidence]
    policy_violations: list[PolicyViolation]
    risk_score: RiskScore
    guardrail_result: GuardrailResult | None  # Initially None
```

## Processing Steps

1. **Evidence Backing Validation**
   - Verify all claims reference evidence
   - Check policy violation evidence IDs

2. **Citation Validation**
   - Verify all policy violations have citations
   - Check citations match RAG retrieval results

3. **Confidence Threshold Check**
   - Ensure confidence scores >= 0.6
   - Reject low-confidence outputs

4. **Speculative Language Detection**
   - Scan for "might", "possibly", "perhaps", "could be"
   - Reject if found in critical outputs

5. **Tool Inference Validation**
   - Verify inferences match tool outputs
   - No hallucinated data

6. **Logical Consistency Check**
   - Risk score matches policy violations
   - Recommended action aligns with severity

## Output Schema

```python
class GuardrailResult(BaseModel):
    passed: bool  # True if all validations pass
    issues: list[str]  # List of validation failures (empty if passed)
    modifications_made: list[str]  # Auto-fixes applied (if any)
    retry_recommended: bool  # Should investigation retry?

# Example: Passed validation
state["guardrail_result"] = GuardrailResult(
    passed=True,
    issues=[],
    modifications_made=[],
    retry_recommended=False
)

# Example: Failed validation
state["guardrail_result"] = GuardrailResult(
    passed=False,
    issues=[
        "Policy violation 'AML-001' missing citation",
        "Risk contributing factor does not reference any evidence",
        "Speculative language detected: 'might indicate fraud'"
    ],
    modifications_made=[],
    retry_recommended=True
)
```

## Validation Rules

### 1. Evidence Backing

**Rule:** All claims must reference specific evidence

```python
def validate_evidence_backing(state: InvestigationState) -> list[str]:
    issues = []

    # Check risk contributing factors
    for factor in state["risk_score"].contributing_factors:
        if not references_evidence(factor, state["evidence"]):
            issues.append(f"Risk factor '{factor}' lacks evidence backing")

    # Check policy violations
    for violation in state["policy_violations"]:
        for evidence_id in violation.evidence_ids:
            if evidence_id not in get_evidence_ids(state["evidence"]):
                issues.append(f"Violation references non-existent evidence: {evidence_id}")

    return issues
```

### 2. Citation Validation

**Rule:** All policy violations must have valid citations

```python
def validate_citations(state: InvestigationState) -> list[str]:
    issues = []

    for violation in state["policy_violations"]:
        # Check citation exists
        if not violation.citation or len(violation.citation) < 10:
            issues.append(f"Violation '{violation.policy_section}' missing citation")

        # Check citation is not generic
        generic_phrases = [
            "policy requires",
            "regulations state",
            "according to guidelines"
        ]
        if any(phrase in violation.citation.lower() for phrase in generic_phrases):
            issues.append(f"Violation '{violation.policy_section}' has generic citation")

    return issues
```

### 3. Confidence Threshold

**Rule:** All confidence scores must be >= 0.6

```python
def validate_confidence(state: InvestigationState) -> list[str]:
    issues = []

    # Triage confidence
    if state["triage_output"].confidence < 0.6:
        issues.append(f"Triage confidence too low: {state['triage_output'].confidence}")

    # Risk confidence
    if state["risk_score"].confidence < 0.6:
        issues.append(f"Risk confidence too low: {state['risk_score'].confidence}")

    return issues
```

### 4. Speculative Language Detection

**Rule:** No speculative language in outputs

```python
SPECULATIVE_PHRASES = [
    "might", "possibly", "perhaps", "could be", "may indicate",
    "suggests", "appears to", "seems like", "potential",
    "likely", "probably", "maybe"
]

def detect_speculative_language(text: str) -> list[str]:
    issues = []
    text_lower = text.lower()

    for phrase in SPECULATIVE_PHRASES:
        if phrase in text_lower:
            issues.append(f"Speculative language detected: '{phrase}'")

    return issues
```

### 5. Tool Inference Validation

**Rule:** Inferences must be supported by tool results

```python
def validate_tool_inferences(state: InvestigationState) -> list[str]:
    issues = []

    # Example: Check if "high-risk merchant" claim is backed by tool result
    for factor in state["risk_score"].contributing_factors:
        if "high-risk merchant" in factor.lower():
            # Verify merchant_tool was called and returned high risk
            merchant_tool_called = any(
                tc["tool"] == "merchant_tool" and
                tc.get("result", {}).get("risk_category") == "high"
                for tc in state["tool_calls"]
            )

            if not merchant_tool_called:
                issues.append("High-risk merchant claim not supported by tool")

    return issues
```

### 6. Logical Consistency

**Rule:** Risk score must align with violations

```python
def validate_logical_consistency(state: InvestigationState) -> list[str]:
    issues = []

    # High risk score requires violations
    if state["risk_score"].score >= 0.8:
        if not state["policy_violations"]:
            issues.append("Risk score >= 0.8 but no policy violations found")

    # Critical violations should result in high risk
    critical_violations = [
        v for v in state["policy_violations"]
        if v.severity == "critical"
    ]
    if critical_violations and state["risk_score"].score < 0.7:
        issues.append("Critical violations present but risk score < 0.7")

    return issues
```

## LLM Configuration

```python
temperature: 0  # Deterministic validation
model: "gemini-1.5-flash"
response_format: "json"
max_tokens: 1000
```

## Prompt Template

See: [.claude/prompts/guardrail_prompt.md](../prompts/guardrail_prompt.md)

## Success Criteria

### Accuracy
- **> 95% hallucination detection** (catch false claims)
- **< 1% false rejections** (don't reject valid investigations)

### Coverage
- **100% of validation rules checked** for every investigation

### Performance
- **< 2 seconds** end-to-end latency

## Edge Cases

### 1. All validations pass
**Action:** Proceed to Report Agent
```python
guardrail_result.passed = True
state["next_step"] = "report"
```

### 2. Minor issues detected
**Action:** Attempt auto-fix, then proceed
```python
guardrail_result.passed = True  # After auto-fix
guardrail_result.modifications_made = ["Removed speculative language from factor"]
state["next_step"] = "report"
```

### 3. Critical issues detected
**Action:** Reject and retry investigation
```python
guardrail_result.passed = False
guardrail_result.retry_recommended = True
state["next_step"] = "research"  # Retry from Research Agent
```

### 4. Persistent failures after retry
**Action:** Abort investigation
```python
if state.get("retry_count", 0) >= 2:
    state["status"] = "failed"
    state["error"] = "Guardrail validation failed after 2 retries"
    state["next_step"] = "end"
```

## Testing Strategy

### Unit Tests
- Test each validation rule individually
- Test speculative language detection
- Test evidence backing validation

### Integration Tests
- Test with valid investigation states
- Test with invalid investigation states
- Test retry logic

### Test Cases
1. **Valid state** - All validations pass
2. **Missing citation** - Policy violation without citation
3. **Low confidence** - Confidence < 0.6
4. **Speculative language** - "might indicate fraud"
5. **Hallucinated evidence** - Risk factor references non-existent evidence

## Validation Rules

All outputs must pass:
- ✅ `passed` is boolean
- ✅ If `passed == False`, `issues` list not empty
- ✅ `retry_recommended` only true if fixable issues
- ✅ Validation completes < 2s

## Metrics to Track

- **Guardrail pass rate** (% investigations passing)
- **Issue frequency** (which rules fail most often)
- **Retry success rate** (% successful after retry)
- **False rejection rate** (manually validated)
- **Guardrail latency** (target: < 2s)

## Dependencies

- `src/guardrails/validator.py` - Validation logic
- `src/guardrails/hallucination_detector.py` - Hallucination detection
- `src/guardrails/citation_checker.py` - Citation validation
- `src/agents/prompts/guardrail.py` - Prompt template

## Example Execution

```python
# Input state (after Risk Agent)
state = {
    "request_id": "inv_123",
    "triage_output": {...},
    "evidence": [...],
    "policy_violations": [...],
    "risk_score": {...},
    "guardrail_result": None
}

# Agent execution
guardrail_agent = GuardrailAgent()
updated_state = await guardrail_agent.run(state)

# Output state (validation failed)
{
    "request_id": "inv_123",
    "guardrail_result": GuardrailResult(
        passed=False,
        issues=[
            "Policy violation missing citation",
            "Low confidence: 0.55"
        ],
        modifications_made=[],
        retry_recommended=True
    ),
    "next_step": "research",  # Retry
    "retry_count": 1
}
```

## Next Steps

### If guardrail_result.passed == True
→ **Report Agent** (generate final report)

### If guardrail_result.passed == False and retry_recommended == True
→ **Research Agent** (retry investigation)

### If retry_count >= 2
→ **END** (abort investigation, mark as failed)

## Failure Modes

### 1. Validation logic has bugs
**Mitigation:** Comprehensive unit tests, manual review of rejections

### 2. Too strict validation (high false rejection rate)
**Mitigation:** Monitor false rejection rate, adjust thresholds

### 3. Too lenient validation (misses hallucinations)
**Mitigation:** Regular audits, collect hallucination examples

## Auto-Fix Capabilities

**Limited auto-fixes** (prefer rejection over incorrect fixes):

1. **Speculative language removal**
   ```python
   # Remove phrases like "might", "possibly"
   cleaned_text = remove_speculative_language(text)
   ```

2. **Citation formatting**
   ```python
   # Add quote marks if missing
   citation = f'"{citation}"' if not citation.startswith('"') else citation
   ```

**Do NOT auto-fix:**
- Missing evidence (require retry)
- Low confidence (require retry)
- Logical inconsistencies (require retry)

## Implementation Checklist

- [ ] Implement `GuardrailAgent` class
- [ ] Define `GuardrailResult` Pydantic model
- [ ] Implement all 6 validation rules
- [ ] Implement speculative language detector
- [ ] Implement evidence backing validator
- [ ] Implement citation validator
- [ ] Add retry logic in LangGraph routing
- [ ] Add unit tests (each validation rule)
- [ ] Add integration tests
- [ ] Add hallucination test cases
- [ ] Add OpenTelemetry tracing
- [ ] Log validation results to Langfuse

---

**Status**: Specification Complete
**Implementation Phase**: Phase 7 (Guardrails)
**Priority**: P0 (CRITICAL for safety)
