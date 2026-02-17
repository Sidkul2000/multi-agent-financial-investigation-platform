# Policy Agent

## Purpose

**Compliance verification agent** - Checks if the evidence collected indicates any policy violations and provides specific citations from policy documents.

## Role

Acts as the "compliance officer" - maps evidence to policy requirements and identifies violations with precise citations.

## Input

```python
InvestigationState:
    request_id: str
    evidence: list[Evidence]  # From Research Agent
    policy_violations: list[PolicyViolation]  # Initially empty
```

## Processing Steps

1. **Analyze evidence**
   - Review all evidence collected by Research Agent
   - Identify potential policy violations

2. **Query policy corpus via RAG**
   - Semantic search for relevant policy sections
   - Retrieve top-K most relevant policies

3. **Map evidence to policies**
   - Match evidence against policy requirements
   - Determine if violation occurred

4. **Extract citations**
   - Include specific policy section references
   - Quote relevant policy text
   - Link evidence to policy violation

5. **Assign severity**
   - Categorize violations: LOW, MEDIUM, HIGH, CRITICAL
   - Based on policy guidelines

## Output Schema

```python
class PolicyViolation(BaseModel):
    policy_section: str  # e.g., "AML Policy Section 3.2.1"
    description: str     # Human-readable violation description
    citation: str        # Direct quote from policy document
    severity: Literal["low", "medium", "high", "critical"]
    evidence_ids: list[str]  # References to evidence list

# Example output
state["policy_violations"] = [
    PolicyViolation(
        policy_section="AML Policy Section 3.2.1 - Wire Transfer Limits",
        description="Wire transfer of $15,000 exceeds $10,000 threshold without enhanced due diligence",
        citation="All wire transfers exceeding $10,000 must undergo enhanced due diligence and additional monitoring per regulatory requirements.",
        severity="high",
        evidence_ids=["evidence_0", "evidence_1"]  # References to state["evidence"]
    ),
    PolicyViolation(
        policy_section="Fraud Detection Policy 2.1 - Merchant Risk Categories",
        description="Transaction with high-risk merchant category without prior approval",
        citation="Transactions with merchants categorized as 'high-risk' require pre-transaction approval from compliance team.",
        severity="medium",
        evidence_ids=["evidence_2"]
    )
]
```

## Tools Used

### RAG Tool (Policy Retrieval)
**Purpose:** Retrieve relevant policy documents based on evidence

**Input:**
```python
{
    "query": "wire transfer limits enhanced due diligence requirements",
    "top_k": 5,
    "min_relevance": 0.75
}
```

**Output:**
```python
{
    "documents": [
        {
            "content": "All wire transfers exceeding $10,000...",
            "source": "aml_policy.md",
            "section": "Section 3.2.1",
            "relevance_score": 0.92
        }
    ]
}
```

## LLM Configuration

```python
temperature: 0  # Deterministic policy interpretation
model: "gemini-1.5-flash"
response_format: "json"  # Structured violation output
max_tokens: 1500  # Allow detailed citations
```

## Prompt Template

See: [.claude/prompts/policy_prompt.md](../prompts/policy_prompt.md)

## Success Criteria

### Accuracy
- **100% of violations have valid citations** (no citation = invalid)
- **95% citation accuracy** (quotes match source documents)

### Coverage
- **All relevant policies checked** (no missed violations)
- **No false violations** (evidence must support claim)

### Quality
- **Citations are specific** (section numbers, direct quotes)
- **Evidence IDs correctly reference** state["evidence"]
- **Severity correctly assigned** per policy guidelines

### Performance
- **< 3 seconds** end-to-end latency
- **< 10 RAG queries** per investigation

## Edge Cases

### 1. No policy violations found
**Output:**
```python
state["policy_violations"] = []
# This is valid - not all anomalies are violations
```

### 2. Evidence insufficient to determine violation
**Handling:** Do not create violation without clear evidence
```python
# BAD: Creating violation without evidence
PolicyViolation(description="Possible AML violation", ...)  # ❌

# GOOD: Only create if evidence is clear
if evidence supports violation clearly:
    create PolicyViolation  # ✅
```

### 3. RAG retrieval returns no relevant policies
**Handling:** Indicate no applicable policies found
```python
state["policy_violations"] = []
# Log: "No relevant policies found for evidence"
```

## Testing Strategy

### Unit Tests
- Test policy violation creation
- Test citation extraction
- Test severity assignment

### Integration Tests
- Test RAG policy retrieval
- Test evidence-to-policy mapping
- Test citation validation

### Test Cases
1. **AML violation** - Wire transfer limit exceeded
2. **Fraud policy violation** - High-risk merchant
3. **Multiple violations** - Multiple policies violated
4. **No violations** - All evidence compliant
5. **Missing policy** - RAG returns no results

## Validation Rules

All outputs must pass:
- ✅ Every violation has non-empty `citation`
- ✅ Citations are actual quotes from policy documents
- ✅ `evidence_ids` reference valid indices in `state["evidence"]`
- ✅ `severity` is valid enum value
- ✅ `policy_section` includes section number

## Metrics to Track

- **Policy latency** (target: < 3s)
- **Violations per investigation** (average)
- **Severity distribution** (low/medium/high/critical)
- **RAG queries per investigation**
- **Citation accuracy** (manual validation)

## Dependencies

- `src/tools/implementations/rag_tool.py` - Policy retrieval
- `src/rag/retriever.py` - Semantic search
- `src/memory/vector_store.py` - FAISS/Chroma index
- `src/agents/prompts/policy.py` - Prompt template
- `data/policies/*.md` - Policy corpus

## Example Execution

```python
# Input state (after Research)
state = {
    "request_id": "inv_123",
    "evidence": [
        Evidence(
            source="transaction_tool",
            content={"amount": 15000, "type": "wire_transfer"},
            ...
        )
    ],
    "policy_violations": []
}

# Agent execution
policy_agent = PolicyAgent()
updated_state = await policy_agent.run(state)

# Output state
{
    "request_id": "inv_123",
    "evidence": [...],
    "policy_violations": [
        PolicyViolation(
            policy_section="AML Policy 3.2.1",
            description="Wire transfer exceeds $10K threshold",
            citation="All wire transfers exceeding $10,000...",
            severity="high",
            evidence_ids=["evidence_0"]
        )
    ],
    "agent_history": ["triage", "research", "policy"]
}
```

## Next Agent

→ **Risk Agent** (uses `policy_violations` to compute risk score)

## Failure Modes

### 1. RAG retrieval fails
**Mitigation:** Retry with broader query, or skip if unavailable

### 2. LLM generates violation without citation
**Mitigation:** Guardrail Agent will reject (validation rule)

### 3. Citation doesn't match source document
**Mitigation:** Validation layer checks citation against RAG results

## Citation Validation

**Critical requirement:** All citations must be verifiable

```python
def validate_citation(violation: PolicyViolation, rag_results: list[dict]):
    """Ensure citation text appears in RAG results"""
    citation_text = violation.citation.lower()

    for doc in rag_results:
        if citation_text in doc["content"].lower():
            return True  # Valid citation

    return False  # Invalid - LLM hallucinated citation
```

## Policy Corpus Structure

```markdown
# data/policies/aml_policy.md

## Section 3.2.1 - Wire Transfer Limits

All wire transfers exceeding $10,000 must undergo enhanced due diligence
and additional monitoring per regulatory requirements.

### Monitoring Requirements
- Real-time transaction monitoring
- 24-hour review period
- Compliance officer approval

### Escalation Triggers
- Amount > $50,000: Immediate escalation
- High-risk jurisdiction: Additional review
```

**RAG Indexing:** Each section chunked separately with section metadata

## Severity Assignment Guidelines

| Severity | Policy Type | Example |
|----------|-------------|---------|
| **LOW** | Internal guidelines | Minor procedural deviation |
| **MEDIUM** | Company policy | Unapproved transaction type |
| **HIGH** | Regulatory requirement | AML reporting threshold |
| **CRITICAL** | Legal violation | Sanctions violation |

## Implementation Checklist

- [ ] Implement `PolicyAgent` class
- [ ] Define `PolicyViolation` Pydantic model
- [ ] Create prompt template with citation examples
- [ ] Implement RAG query generation
- [ ] Add citation validation logic
- [ ] Index policy documents in FAISS/Chroma
- [ ] Add unit tests (policy mapping logic)
- [ ] Add integration tests (RAG retrieval)
- [ ] Add citation accuracy tests
- [ ] Add OpenTelemetry tracing
- [ ] Log RAG queries to Langfuse

---

**Status**: Specification Complete
**Implementation Phase**: Phase 6 (LangGraph Agents)
**Priority**: P0 (Critical for compliance)
