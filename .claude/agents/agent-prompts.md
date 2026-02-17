# Agent Prompt Engineering

## Purpose

Provides **general guidance** on prompt engineering for all agents in the investigation pipeline. Specific prompts are in `.claude/prompts/`.

## Core Prompt Principles

### 1. Role Definition

**Always start with clear role assignment:**

```
You are a [role] in a financial investigation system.
Your responsibility is to [specific task].
```

**Example:**
```
You are a Policy Compliance Agent in an autonomous financial investigation system.
Your responsibility is to identify policy violations by analyzing evidence and
retrieving relevant policy citations from the compliance database.
```

### 2. Output Schema (Structured JSON)

**Always specify exact output format:**

```python
# Gemini 1.5 Flash supports structured output
response = llm.generate_content(
    prompt,
    generation_config={
        "temperature": 0,
        "response_mime_type": "application/json",
        "response_schema": TriageOutput  # Pydantic model
    }
)
```

**In prompt:**
```
You MUST respond with valid JSON matching this exact schema:
{
    "anomaly_detected": boolean,
    "investigation_level": "low" | "medium" | "deep",
    "reasons": [list of specific reasons],
    "confidence": float between 0.0 and 1.0
}
```

### 3. Specificity Over Generality

**BAD (vague):**
```
Analyze the transactions and determine if there's anything suspicious.
```

**GOOD (specific):**
```
Analyze the following transactions:
- Transaction ID: tx_123, Amount: $15,000, Merchant: Offshore Wire Services

Compare against the account baseline:
- Average transaction: $1,200
- Typical merchants: Local retail, groceries

Determine if the transaction amount or merchant type represents an anomaly.
Provide specific reasons referencing transaction IDs and numerical comparisons.
```

### 4. Examples (Few-Shot Learning)

**Include 2-3 examples in prompts:**

```
## Example 1: High-Risk Anomaly

Input:
- Transaction: $25,000 wire transfer
- Account average: $800
- Merchant: High-risk category

Output:
{
    "anomaly_detected": true,
    "investigation_level": "deep",
    "reasons": [
        "Transaction amount $25,000 is 31x above account average $800",
        "Merchant category 'wire_transfer' is high-risk"
    ],
    "confidence": 0.92
}

## Example 2: No Anomaly

Input:
- Transaction: $1,100 retail purchase
- Account average: $1,050
- Merchant: Verified retail store

Output:
{
    "anomaly_detected": false,
    "investigation_level": "low",
    "reasons": [
        "Transaction amount within 1.05x of baseline",
        "Merchant is verified low-risk category"
    ],
    "confidence": 0.88
}
```

### 5. Constraints and Rules

**Explicitly state what NOT to do:**

```
CRITICAL RULES:
1. NEVER use speculative language ("might", "possibly", "perhaps")
2. ALWAYS reference specific transaction IDs in reasons
3. NEVER generate tool calls not in the allowed list
4. ALWAYS provide confidence scores between 0.6 and 1.0
5. DO NOT make assumptions - base all conclusions on provided data
```

### 6. Chain-of-Thought (Internal Reasoning)

**For complex decisions, require reasoning steps:**

```
Before generating your final output, think through these steps:

1. What is the transaction amount relative to the baseline?
2. What is the merchant risk category?
3. Are there multiple transactions in a short timeframe?
4. What is the overall risk level?

Then, generate your JSON output.
```

**Implementation:**
```
<think>
Step 1: Transaction $15,000 vs baseline $1,200 = 12.5x increase
Step 2: Merchant "Offshore Wire" is high-risk category
Step 3: Only 1 transaction, no frequency anomaly
Step 4: Overall risk is HIGH due to amount and merchant
</think>

{
    "anomaly_detected": true,
    "investigation_level": "deep",
    ...
}
```

### 7. Temperature Settings

**Match temperature to task:**

| Agent | Temperature | Rationale |
|-------|-------------|-----------|
| Triage | 0 | Deterministic anomaly detection |
| Research | 0 | Deterministic tool selection |
| Policy | 0 | Exact policy matching |
| Risk | 0 | Consistent risk scoring |
| Guardrail | 0 | Strict validation |
| Report | 0.3 | Natural language generation |

```python
# Deterministic agents (temperature=0)
llm.generate_content(
    prompt,
    generation_config={"temperature": 0}
)

# Report agent (temperature=0.3)
llm.generate_content(
    prompt,
    generation_config={"temperature": 0.3}
)
```

## Prompt Template Structure

### Standard Template

```python
AGENT_PROMPT_TEMPLATE = """
# Role
You are a {agent_role} in a financial investigation system.

# Task
{task_description}

# Input Data
{input_data}

# Output Schema
You MUST respond with valid JSON matching this schema:
{output_schema}

# Examples
{few_shot_examples}

# Rules
{critical_rules}

# Your Response
Generate JSON output only (no explanation, no markdown):
"""
```

### Example: Triage Agent Prompt

```python
TRIAGE_PROMPT = """
# Role
You are a Financial Triage Agent responsible for detecting transaction anomalies.

# Task
Analyze the provided transactions and determine if an anomaly exists that warrants investigation.

# Input Data
Account ID: {account_id}
Transactions:
{transactions}

Account Baseline:
- Average transaction amount: ${average_amount}
- Typical merchant categories: {typical_merchants}
- Account age: {account_age_days} days

# Output Schema
{
    "anomaly_detected": boolean,
    "investigation_level": "low" | "medium" | "deep",
    "reasons": [list of specific reasons],
    "confidence": float (0.0-1.0)
}

# Examples
[... few-shot examples ...]

# Rules
1. NEVER use speculative language
2. ALWAYS reference specific transaction IDs
3. Confidence must be >= 0.6
4. Reasons must be specific (include amounts, IDs, categories)

# Your Response (JSON only):
"""
```

## Common Prompt Patterns

### Pattern 1: Evidence-Based Reasoning

**Require citations:**

```
For each conclusion you draw, you MUST reference specific evidence:

GOOD: "Transaction tx_123 amount $15,000 exceeds threshold"
BAD: "The transaction is large"

GOOD: "Merchant categorized as high-risk (fraud rate: 23%)"
BAD: "The merchant seems suspicious"
```

### Pattern 2: Tool Call Generation

**For Research Agent (tool calls):**

```
Available Tools:
1. transaction_tool(transaction_ids: list[str]) → Transaction details
2. merchant_tool(merchant_name: str) → Merchant risk category
3. rag_tool(query: str, top_k: int) → Policy documents
4. fred_tool(indicators: list[str]) → Economic data

Generate a list of tool calls based on the investigation level:
- LOW: 1-2 tool calls (transaction_tool only)
- MEDIUM: 2-4 tool calls (transaction + merchant or RAG)
- DEEP: 4+ tool calls (all relevant tools)

Output format:
{
    "tool_calls": [
        {"tool_name": "transaction_tool", "parameters": {"transaction_ids": ["tx_123"]}},
        {"tool_name": "merchant_tool", "parameters": {"merchant_name": "Offshore Wire"}}
    ]
}
```

### Pattern 3: Citation Extraction

**For Policy Agent:**

```
When identifying policy violations, you MUST:
1. Quote the EXACT text from the policy document
2. Include the policy section number
3. Reference the evidence that triggered the violation

Example violation:
{
    "policy_section": "AML Policy Section 3.2.1",
    "description": "Wire transfer exceeds $10,000 threshold without enhanced due diligence",
    "citation": "All wire transfers exceeding $10,000 must undergo enhanced due diligence and additional monitoring per regulatory requirements.",
    "severity": "high",
    "evidence_ids": ["evidence_0", "evidence_2"]
}

The citation MUST be a direct quote - do not paraphrase.
```

### Pattern 4: Risk Scoring

**For Risk Agent:**

```
Calculate risk score using these factors:

1. Policy Violations (40% weight):
   - critical: 1.0
   - high: 0.75
   - medium: 0.5
   - low: 0.25

2. Amount Anomaly (25% weight):
   - normalized_deviation = (amount - baseline) / (3 * std_dev)

3. Merchant Risk (20% weight):
   - high-risk: 0.8
   - medium-risk: 0.5
   - low-risk: 0.2

4. Historical Behavior (15% weight):
   - Based on account risk profile

Final score = weighted sum, rounded to 2 decimals

Contributing factors MUST reference specific evidence.
```

### Pattern 5: Guardrail Validation

**For Guardrail Agent:**

```
Validate the investigation findings against these rules:

1. Evidence Backing:
   - Every claim must reference specific evidence
   - Check: Do risk contributing factors cite evidence?

2. Citation Validation:
   - Every policy violation must have a citation
   - Check: Are citations direct quotes (not paraphrases)?

3. Confidence Threshold:
   - All confidence scores must be >= 0.6
   - Check: Triage confidence, Risk confidence

4. Speculative Language:
   - Detect: "might", "possibly", "perhaps", "could be"
   - If found: Add to issues list

5. Logical Consistency:
   - High risk score (>= 0.8) requires policy violations
   - Critical violations require high risk score (>= 0.7)

Output:
{
    "passed": boolean,
    "issues": [list of validation failures],
    "modifications_made": [],
    "retry_recommended": boolean
}
```

## Prompt Optimization Techniques

### 1. Token Efficiency

**Minimize token usage while maintaining clarity:**

```
# BAD (verbose)
"Please analyze the following transaction data very carefully and determine whether or not there exists any kind of anomalous behavior that would warrant further investigation..."

# GOOD (concise)
"Analyze these transactions. Determine if anomaly exists."
```

### 2. Structured Data Formatting

**Use tables for clarity:**

```
Transactions:
| ID     | Amount   | Merchant           | Category       | Timestamp           |
|--------|----------|-------------------|----------------|---------------------|
| tx_123 | $15,000  | Offshore Wire     | wire_transfer  | 2026-02-15 14:23:10 |
| tx_124 | $1,200   | Local Grocery     | retail         | 2026-02-15 09:15:33 |
```

### 3. Conditional Instructions

**Adapt prompt based on investigation level:**

```python
if investigation_level == "low":
    prompt += "Focus on transaction amounts only. Skip merchant analysis."
elif investigation_level == "deep":
    prompt += "Perform comprehensive analysis including merchant risk, frequency patterns, and historical behavior."
```

### 4. Error Prevention

**Anticipate common errors:**

```
Common mistakes to avoid:
- DO NOT include transaction IDs that don't exist in the input
- DO NOT reference evidence indices out of range
- DO NOT generate policy sections not in the RAG results
- DO NOT output confidence scores outside 0.0-1.0 range
```

## Prompt Versioning

**Track prompt changes:**

```python
# src/agents/prompts/triage.py
TRIAGE_PROMPT_V1 = """..."""  # Original

TRIAGE_PROMPT_V2 = """..."""  # Added few-shot examples

TRIAGE_PROMPT_CURRENT = TRIAGE_PROMPT_V2  # Active version

# Metadata
PROMPT_VERSION = "v2"
LAST_UPDATED = "2026-02-16"
CHANGES = "Added 3 few-shot examples for better accuracy"
```

## Testing Prompts

### Prompt Regression Tests

```python
def test_triage_prompt_output_format():
    """Ensure prompt produces valid JSON"""
    response = llm.generate_content(TRIAGE_PROMPT.format(...))
    output = TriageOutput.model_validate_json(response.text)
    assert output.confidence >= 0.6

def test_triage_prompt_no_hallucination():
    """Ensure prompt doesn't hallucinate transaction IDs"""
    input_tx_ids = ["tx_100", "tx_101"]
    response = llm.generate_content(TRIAGE_PROMPT.format(...))
    output = TriageOutput.model_validate_json(response.text)

    # Check all referenced IDs exist in input
    for reason in output.reasons:
        mentioned_ids = extract_transaction_ids(reason)
        assert all(tx_id in input_tx_ids for tx_id in mentioned_ids)
```

## Prompt Monitoring

**Log prompts and responses:**

```python
# Every LLM call logged to Langfuse
langfuse.generation(
    name="triage_agent",
    prompt=prompt,
    completion=response.text,
    model="gemini-1.5-flash",
    prompt_version=PROMPT_VERSION,
    metadata={"agent": "triage"}
)
```

**Analysis:**
- Identify prompts with high failure rates
- A/B test prompt variations
- Monitor confidence score distributions

---

**Related Files:**
- `.claude/prompts/triage_prompt.md`
- `.claude/prompts/research_prompt.md`
- `.claude/prompts/policy_prompt.md`
- `.claude/prompts/risk_prompt.md`
- `.claude/prompts/guardrail_prompt.md`
- `.claude/prompts/report_prompt.md`

**Status:** Specification Complete
