# ADR 004: Tool Execution Sandbox

## Status
**Accepted** - 2026-02-16

## Context

The multi-agent system uses tools to interact with external systems:
- **Transaction Tool**: Query transaction database
- **RAG Tool**: Policy document retrieval
- **FRED Tool**: Economic indicator lookup
- **Merchant Tool**: Merchant categorization

### Safety Requirements

❌ **LLMs must NEVER directly execute tools**

Allowing direct tool execution risks:
1. **Hallucinated tool calls** (LLM invents non-existent tools)
2. **Invalid parameters** (wrong types, missing required fields)
3. **SQL injection** (malicious inputs)
4. **Infinite loops** (LLM calls tool recursively)
5. **Rate limit violations** (external API abuse)

### Design Goals

- Strict schema validation (Pydantic)
- Tool allow-lists (no arbitrary tool execution)
- Deterministic execution (same input → same output)
- Complete tracing (log every tool call)
- Error handling (graceful failures)

## Decision

**Implement a Tool Execution Sandbox that separates LLM reasoning from tool execution.**

### Architecture

```
┌──────────┐    Generate Tool Call (JSON)    ┌─────────────┐
│   LLM    │ ──────────────────────────────> │Tool Executor│
│ (Gemini) │                                  │  (Sandbox)  │
└──────────┘                                  └─────────────┘
                                                     │
                                                     ▼
                                              ┌─────────────┐
                                              │  Validate   │
                                              │   Schema    │
                                              └─────────────┘
                                                     │
                                                     ▼
                                              ┌─────────────┐
                                              │  Execute    │
                                              │    Tool     │
                                              └─────────────┘
                                                     │
                                                     ▼
                                              ┌─────────────┐
                                              │   Trace     │
                                              │   Log       │
                                              └─────────────┘
                                                     │
                                                     ▼
                                              Return Result to LLM
```

## Implementation

### Tool Interface

```python
# src/tools/base.py
from abc import ABC, abstractmethod
from pydantic import BaseModel
from typing import Generic, TypeVar

TInput = TypeVar("TInput", bound=BaseModel)
TOutput = TypeVar("TOutput", bound=BaseModel)

class BaseTool(ABC, Generic[TInput, TOutput]):
    """Base tool interface with strict schema validation"""

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name for LLM"""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description for LLM"""
        pass

    @property
    @abstractmethod
    def input_schema(self) -> type[TInput]:
        """Pydantic input schema"""
        pass

    @property
    @abstractmethod
    def output_schema(self) -> type[TOutput]:
        """Pydantic output schema"""
        pass

    @abstractmethod
    async def execute(self, input: TInput) -> TOutput:
        """Execute tool with validated input"""
        pass
```

### Tool Executor (Sandbox)

```python
# src/tools/executor.py
from pydantic import ValidationError
from .base import BaseTool
from ..observability.tracing import trace_span
from ..observability.logging import log_tool_call

class ToolExecutor:
    """Safe tool execution with schema validation"""

    def __init__(self, tools: list[BaseTool]):
        self.tools = {tool.name: tool for tool in tools}

    @trace_span("tool_executor.execute")
    async def execute(
        self,
        tool_name: str,
        tool_input: dict,
        request_id: str
    ) -> dict:
        """
        Execute tool with validation and tracing.

        Steps:
        1. Check tool exists (prevent hallucinated tools)
        2. Validate input schema (Pydantic)
        3. Execute tool
        4. Validate output schema (Pydantic)
        5. Log to observability systems
        6. Return result
        """
        # 1. Check tool exists
        if tool_name not in self.tools:
            raise ToolNotFoundError(
                f"Tool '{tool_name}' not found. Available: {list(self.tools.keys())}"
            )

        tool = self.tools[tool_name]

        # 2. Validate input schema
        try:
            validated_input = tool.input_schema.model_validate(tool_input)
        except ValidationError as e:
            raise ToolInputValidationError(
                f"Invalid input for tool '{tool_name}': {e}"
            )

        # 3. Execute tool
        try:
            result = await tool.execute(validated_input)
        except Exception as e:
            # Log error but don't crash
            log_tool_call(
                tool_name=tool_name,
                input=tool_input,
                output=None,
                error=str(e),
                request_id=request_id
            )
            raise ToolExecutionError(
                f"Tool '{tool_name}' execution failed: {e}"
            )

        # 4. Validate output schema
        try:
            validated_output = tool.output_schema.model_validate(result)
        except ValidationError as e:
            raise ToolOutputValidationError(
                f"Invalid output from tool '{tool_name}': {e}"
            )

        # 5. Log to observability
        log_tool_call(
            tool_name=tool_name,
            input=validated_input.model_dump(),
            output=validated_output.model_dump(),
            error=None,
            request_id=request_id
        )

        # 6. Return result
        return validated_output.model_dump()
```

### Tool Registry

```python
# src/tools/registry.py
from .implementations.transaction_tool import TransactionTool
from .implementations.rag_tool import RAGTool
from .implementations.fred_tool import FREDTool
from .implementations.merchant_tool import MerchantTool

# Tool allow-list (only these tools can be executed)
ALLOWED_TOOLS = [
    TransactionTool(),
    RAGTool(),
    FREDTool(),
    MerchantTool()
]

def get_tool_executor() -> ToolExecutor:
    """Get tool executor with allowed tools"""
    return ToolExecutor(tools=ALLOWED_TOOLS)
```

### Example Tool Implementation

```python
# src/tools/implementations/transaction_tool.py
from pydantic import BaseModel, Field
from ..base import BaseTool

class TransactionToolInput(BaseModel):
    transaction_ids: list[str] = Field(..., min_length=1)
    account_id: str | None = None

class Transaction(BaseModel):
    id: str
    account_id: str
    amount: float
    merchant: str
    timestamp: str
    category: str

class TransactionToolOutput(BaseModel):
    transactions: list[Transaction]
    count: int

class TransactionTool(BaseTool[TransactionToolInput, TransactionToolOutput]):
    @property
    def name(self) -> str:
        return "transaction_lookup"

    @property
    def description(self) -> str:
        return "Query transaction database by transaction IDs or account ID"

    @property
    def input_schema(self) -> type[TransactionToolInput]:
        return TransactionToolInput

    @property
    def output_schema(self) -> type[TransactionToolOutput]:
        return TransactionToolOutput

    async def execute(
        self,
        input: TransactionToolInput
    ) -> TransactionToolOutput:
        # Query database (read-only)
        transactions = await transaction_repository.find_by_ids(
            input.transaction_ids
        )

        return TransactionToolOutput(
            transactions=transactions,
            count=len(transactions)
        )
```

### Agent Integration

```python
# src/agents/nodes/research_agent.py
from ...tools.registry import get_tool_executor

class ResearchAgent:
    def __init__(self):
        self.tool_executor = get_tool_executor()

    async def run(self, state: InvestigationState) -> InvestigationState:
        # LLM generates tool call
        llm_response = await self.llm.generate_content(
            prompt=build_prompt(state),
            response_schema=ToolCallList  # Structured output
        )

        # Parse tool calls
        tool_calls = ToolCallList.model_validate_json(llm_response.text)

        # Execute each tool via executor (sandboxed)
        evidence = []
        for tool_call in tool_calls.calls:
            result = await self.tool_executor.execute(
                tool_name=tool_call.tool_name,
                tool_input=tool_call.parameters,
                request_id=state["request_id"]
            )
            evidence.append(Evidence(
                source=tool_call.tool_name,
                content=result,
                timestamp=now()
            ))

        # Update state
        state["evidence"].extend(evidence)
        state["tool_calls"].append({
            "agent": "research",
            "tools": [tc.model_dump() for tc in tool_calls.calls]
        })

        return state
```

## Alternatives Considered

### 1. Direct LLM Tool Execution
**Approach:** LLM directly calls Python functions

**Cons:**
- ❌ No schema validation
- ❌ Hallucinated tool calls crash system
- ❌ Security vulnerabilities (code injection)
- ❌ No tracing

**Verdict:** ❌ Rejected - Unsafe for production

### 2. OpenAI Function Calling
**Approach:** Use OpenAI's native function calling

**Cons:**
- ❌ Locked to OpenAI API
- ❌ We're using Gemini (requirement violation)
- ❌ Less control over execution

**Verdict:** ❌ Rejected - Not compatible with Gemini

### 3. LangChain Tools
**Approach:** Use LangChain's built-in tool framework

**Pros:**
- ✅ Pre-built integrations

**Cons:**
- ⚠️ Less type safety
- ⚠️ Harder to customize validation
- ⚠️ Not Pydantic-first

**Verdict:** ⚠️ Partially adopted - Use our custom tools, compatible with LangChain

## Rationale

Tool Execution Sandbox is **essential** because:

1. **Safety**: Prevents hallucinated tool calls from crashing system
2. **Validation**: Pydantic schemas catch errors before execution
3. **Tracing**: Complete audit trail of all tool calls
4. **Determinism**: Same input always produces same output
5. **Security**: SQL injection and code injection prevented
6. **Debugging**: Tool call logs help debug agent failures

## Consequences

### Positive

✅ **Type safety**: Pydantic validation prevents runtime errors
✅ **Security**: No arbitrary code execution
✅ **Auditability**: All tool calls logged
✅ **Debuggability**: Tool call traces in investigation_trace.json
✅ **Reliability**: Graceful error handling

### Negative

⚠️ **Boilerplate**: Each tool requires input/output schemas
⚠️ **Latency**: Validation adds ~5-10ms per tool call
⚠️ **Complexity**: Extra layer between LLM and tools

### Mitigation Strategies

1. **Boilerplate**: Create tool templates and code generators
2. **Latency**: Acceptable for production safety (5-10ms negligible)
3. **Complexity**: Clear separation of concerns aids debugging

## Validation

### Success Criteria

- ✅ All tool calls validated before execution
- ✅ Hallucinated tools rejected with clear error
- ✅ Invalid parameters rejected before execution
- ✅ Tool execution time logged
- ✅ Tool errors handled gracefully

### Test Cases

1. **Valid tool call**: Input validated, tool executed, output returned
2. **Invalid tool name**: ToolNotFoundError raised
3. **Invalid input**: ToolInputValidationError raised
4. **Tool execution error**: Graceful error, logged
5. **Invalid output**: ToolOutputValidationError raised

## References

- [Pydantic Validation](https://docs.pydantic.dev/latest/concepts/validators/)
- [LangChain Tools](https://python.langchain.com/docs/modules/agents/tools/)
- [Gemini Function Calling](https://ai.google.dev/docs/function_calling)

## Related Decisions

- ADR 001: LangGraph Orchestration (agents use tools)
- ADR 005: Observability Stack (tool call tracing)
- ADR 007: Guardrails (validate tool inferences)

---

**Decision Made By**: Architecture Team
**Date**: 2026-02-16
**Review Date**: 2026-05-16 (3 months)
