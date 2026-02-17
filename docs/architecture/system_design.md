# System Architecture Design

## Document Information

**Document Version**: 1.0
**Last Updated**: 2026-02-16
**Status**: Architecture Phase Complete
**Authors**: Architecture Team

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [System Overview](#system-overview)
3. [Architecture Principles](#architecture-principles)
4. [Component Architecture](#component-architecture)
5. [Data Flow](#data-flow)
6. [Technology Stack](#technology-stack)
7. [Security & Compliance](#security--compliance)
8. [Scalability](#scalability)
9. [Deployment](#deployment)

---

## Executive Summary

The Multi-Agent Financial Investigation Platform is a production-grade autonomous system for analyzing suspicious financial activity. It replaces manual investigation workflows with a goal-driven agent pipeline that:

- Detects anomalous financial behavior
- Gathers evidence from multiple data sources
- Checks policy compliance with citations
- Assigns risk severity scores
- Validates reasoning to prevent hallucinations
- Produces auditable investigation reports

**Key Characteristics:**
- **Autonomous**: Agents pursue investigation goals without human intervention
- **Auditable**: Complete traces stored for regulatory compliance
- **Safe**: Multi-layer guardrails prevent hallucinations
- **Deterministic**: Same inputs produce consistent outputs
- **Observable**: Full tracing, logging, and metrics

---

## System Overview

### High-Level Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                         User Interface                        │
│                    (Streamlit / Web Dashboard)                │
└────────────────────────────┬─────────────────────────────────┘
                             │ HTTP REST
                             ▼
┌──────────────────────────────────────────────────────────────┐
│                      FastAPI Gateway                          │
│          (Request validation, authentication, routing)        │
└────────────────────────────┬─────────────────────────────────┘
                             │ Webhook
                             ▼
┌──────────────────────────────────────────────────────────────┐
│                  n8n Workflow Orchestrator                    │
│      (Async execution, retries, alerts, post-processing)     │
└────────────────────────────┬─────────────────────────────────┘
                             │ HTTP API
                             ▼
┌──────────────────────────────────────────────────────────────┐
│             LangGraph Multi-Agent Runtime                     │
│                                                               │
│  ┌──────┐  ┌──────────┐  ┌──────┐  ┌──────┐  ┌──────────┐  │
│  │Triage│→│ Research │→│Policy│→│ Risk │→│Guardrail │  │
│  └──────┘  └──────────┘  └──────┘  └──────┘  └──────────┘  │
│                                          │                    │
│                                          ▼                    │
│                                    ┌──────────┐              │
│                                    │  Report  │              │
│                                    └──────────┘              │
└────────────────────────────┬─────────────────────────────────┘
                             │
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
┌─────────────────┐  ┌──────────────┐  ┌─────────────────┐
│   PostgreSQL    │  │    Redis     │  │  FAISS/Chroma   │
│  (Long-term)    │  │(Short-term)  │  │   (Vector DB)   │
└─────────────────┘  └──────────────┘  └─────────────────┘

         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
┌─────────────────┐  ┌──────────────┐  ┌─────────────────┐
│  OpenTelemetry  │  │   Langfuse   │  │   Prometheus    │
│    (Traces)     │  │ (LLM Logs)   │  │   (Metrics)     │
└─────────────────┘  └──────────────┘  └─────────────────┘
```

### Request Flow

```
1. User submits investigation request
   ↓
2. FastAPI validates schema, generates request_id
   ↓
3. FastAPI triggers n8n webhook
   ↓
4. n8n stores request in Redis (TTL: 24h)
   ↓
5. n8n calls LangGraph pipeline
   ↓
6. LangGraph executes agent pipeline:
   - Triage → anomaly detection
   - Research → evidence collection (tools)
   - Policy → compliance check (RAG)
   - Risk → severity scoring
   - Guardrail → validation
   - Report → final report generation
   ↓
7. LangGraph saves report to PostgreSQL
   ↓
8. LangGraph exports investigation_trace.json
   ↓
9. n8n sends conditional alerts (if high-risk)
   ↓
10. n8n returns response to FastAPI
   ↓
11. FastAPI returns to user with investigation_id
```

---

## Architecture Principles

### 1. Separation of Concerns

**Workflow Layer (n8n):**
- Orchestrates async investigations
- Handles retries and error recovery
- Manages external integrations (email, Slack)
- Conditional alerting

**Agent Layer (LangGraph):**
- Sequential agent execution
- State management
- Tool execution
- Evidence gathering

**Data Layer:**
- PostgreSQL: Permanent storage
- Redis: Temporary state
- FAISS/Chroma: Semantic search

### 2. Observability First

Every component must be traceable:
- OpenTelemetry: Distributed tracing
- Langfuse: LLM call logging
- Prometheus: Performance metrics
- investigation_trace.json: Audit trail

### 3. Safety by Design

**Multi-Layer Safety:**
- Tool Execution Sandbox: LLMs never directly execute tools
- Schema Validation: Pydantic models enforce types
- Guardrail Agent: Validates all outputs before reporting
- Confidence Thresholds: Reject low-confidence outputs
- Temperature Control: 0 for decisions, 0.3 for explanations

### 4. Determinism

**Ensure consistent outputs:**
- Temperature: 0 for decision-making agents
- Tool execution: Deterministic (no randomness)
- State checkpointing: PostgreSQL persistence
- Retry logic: Fixed limits (max 2 retries)

### 5. Auditability

**Complete audit trail:**
- All agent decisions logged
- All tool calls recorded (inputs + outputs)
- All LLM calls tracked (prompts + responses + tokens)
- State changes persisted to PostgreSQL
- investigation_trace.json exported for every investigation

---

## Component Architecture

### 1. FastAPI Gateway

**Responsibilities:**
- HTTP REST API endpoints
- Request schema validation (Pydantic)
- Authentication & authorization
- Rate limiting
- n8n webhook triggering

**Key Endpoints:**
```
POST   /api/v1/investigations          # Create investigation
GET    /api/v1/investigations/{id}     # Get status
GET    /api/v1/investigations/{id}/trace  # Download audit trace
POST   /api/v1/webhooks/n8n            # n8n callbacks
GET    /health                          # Health check
```

**Technology:** FastAPI, Pydantic, uvicorn

### 2. n8n Workflow Orchestrator

**Responsibilities:**
- Async investigation execution
- State management in Redis
- Retry logic (exponential backoff)
- Conditional alerting
- External integrations

**Workflow Nodes:**
1. Webhook Trigger
2. Request Validation
3. Redis State Storage
4. LangGraph Pipeline Invocation
5. Status Polling
6. Report Storage (PostgreSQL)
7. Trace Export
8. Conditional Alerts (high-risk)

**Technology:** n8n self-hosted

### 3. LangGraph Multi-Agent Runtime

**Responsibilities:**
- Agent orchestration
- State management (InvestigationState)
- Conditional routing
- Checkpointing (PostgreSQL)

**Agent Pipeline:**

```
    START
      │
   ┌──▼──┐
   │TRIAGE│ (anomaly detection)
   └──┬──┘
      ├─ No anomaly → END
      │
      ▼ Anomaly detected
  ┌────────┐
  │RESEARCH│ (evidence collection via tools)
  └───┬────┘
      ▼
  ┌──────┐
  │POLICY│ (compliance check via RAG)
  └───┬──┘
      ▼
  ┌────┐
  │RISK│ (severity scoring)
  └──┬─┘
      ▼
  ┌─────────┐
  │GUARDRAIL│ (validation)
  └────┬────┘
       ├─ Passed → Report
       ├─ Failed (retry < 2) → RESEARCH
       └─ Failed (retry >= 2) → END (failed)
       │
       ▼ Passed
   ┌──────┐
   │REPORT│ (final report generation)
   └───┬──┘
       │
      END
```

**Technology:** LangGraph, LangChain (minimal)

### 4. Agents

#### Triage Agent
- **Input:** transaction_ids, account_id
- **Processing:** Anomaly detection
- **Tools:** transaction_tool
- **Output:** TriageOutput (anomaly_detected, investigation_level, reasons, confidence)
- **Temperature:** 0 (deterministic)

#### Research Agent
- **Input:** TriageOutput
- **Processing:** Evidence collection via tools
- **Tools:** transaction_tool, rag_tool, fred_tool, merchant_tool
- **Output:** Evidence list (accumulated)
- **Temperature:** 0 (deterministic)

#### Policy Agent
- **Input:** Evidence list
- **Processing:** RAG retrieval + violation detection
- **Tools:** rag_tool (policy corpus)
- **Output:** PolicyViolation list (with citations)
- **Temperature:** 0 (deterministic)

#### Risk Agent
- **Input:** Evidence, PolicyViolations, TriageOutput
- **Processing:** Risk score calculation
- **Tools:** None (uses formula)
- **Output:** RiskScore (score, recommended_action, contributing_factors, confidence)
- **Temperature:** 0 (deterministic)

#### Guardrail Agent
- **Input:** All previous agent outputs
- **Processing:** Multi-layer validation
- **Checks:** Evidence backing, citations, confidence threshold, speculative language, logical consistency
- **Output:** GuardrailResult (passed, issues, retry_recommended)
- **Temperature:** 0 (deterministic)

#### Report Agent
- **Input:** All previous agent outputs
- **Processing:** Report synthesis
- **Tools:** None (synthesis only)
- **Output:** FinalReport (summary, risk_level, decision, reasoning_steps, evidence, violations)
- **Temperature:** 0.3 (natural language generation)

### 5. Tool Execution Sandbox

**Purpose:** Prevent LLMs from directly executing tools

**Architecture:**
```
┌─────────┐   Generates Tool Call (JSON)   ┌──────────────┐
│   LLM   │ ─────────────────────────────> │Tool Executor │
│(Gemini) │                                 │  (Sandbox)   │
└─────────┘                                 └──────┬───────┘
                                                   │
                                      ┌────────────┼────────────┐
                                      ▼            ▼            ▼
                               ┌──────────┐ ┌──────────┐ ┌──────────┐
                               │ Validate │ │ Execute  │ │  Trace   │
                               │  Schema  │ │   Tool   │ │   Log    │
                               └──────────┘ └──────────┘ └──────────┘
                                                   │
                                                   ▼
                                         Return Result to LLM
```

**Key Features:**
- Input schema validation (Pydantic)
- Output schema validation (Pydantic)
- Tool allow-list (prevent hallucinated tools)
- Complete tracing (OpenTelemetry + Langfuse)
- Error handling

**Tools:**
1. **transaction_tool**: Query transaction database
2. **rag_tool**: Policy document retrieval (semantic search)
3. **fred_tool**: FRED API (economic indicators)
4. **merchant_tool**: Merchant risk categorization

### 6. Memory Systems

#### Short-Term Memory (Redis)
- **Purpose:** Investigation state during execution
- **TTL:** 24 hours
- **Data:** Request state, agent conversation history, tool results (cached)
- **Access Pattern:** Read-heavy during investigation

#### Long-Term Memory (PostgreSQL)
- **Purpose:** Permanent investigation records
- **Retention:** Permanent (audit compliance)
- **Data:** Investigation reports, risk scores, agent history, LangGraph checkpoints
- **Schema:**
  ```sql
  CREATE TABLE investigations (
      id VARCHAR(255) PRIMARY KEY,
      account_id VARCHAR(255) NOT NULL,
      transaction_ids JSONB NOT NULL,
      triage_output JSONB,
      evidence JSONB,
      policy_violations JSONB,
      risk_score FLOAT,
      final_report JSONB,
      agent_history JSONB,
      tool_calls JSONB,
      llm_calls JSONB,
      status VARCHAR(50),
      created_at TIMESTAMP NOT NULL,
      completed_at TIMESTAMP,
      INDEX idx_account_id (account_id),
      INDEX idx_risk_score (risk_score),
      INDEX idx_created_at (created_at)
  );
  ```

#### Vector Memory (FAISS/Chroma)
- **Purpose:** Semantic search over policy documents
- **Embeddings:** BAAI/bge-small-en-v1.5 (384 dimensions)
- **Index Type:** FAISS Flat L2 (exact search)
- **Documents:** Policy corpus (~50 documents, chunked to 500 tokens)
- **Access Pattern:** Read-only (indexed once during setup)

### 7. RAG System

**Architecture:**
```
Policy Documents (Markdown)
      │
      ▼
┌───────────┐
│ Chunking  │ (500 tokens, 50 overlap)
└─────┬─────┘
      ▼
┌────────────┐
│ Embedding  │ (BGE-small-en-v1.5)
└──────┬─────┘
       ▼
┌─────────────┐
│FAISS Index  │
└──────┬──────┘
       │
       ▼ (at query time)
┌──────────────┐
│Semantic Search│ (top-k=5, min_score=0.7)
└───────┬──────┘
        ▼
┌────────────────┐
│Citation Extract│ (section numbers + quotes)
└────────┬───────┘
         ▼
    Policy Agent
```

**Key Features:**
- Chunking strategy: 500 tokens/chunk, 50 token overlap
- Metadata: policy_name, section_number, source_file
- Retrieval: Top-5 most relevant chunks
- Citation extraction: Direct quotes from chunks

### 8. Observability Stack

#### OpenTelemetry + Jaeger
- **Purpose:** Distributed tracing
- **Spans:** Request, agent execution, tool calls, database queries
- **Export:** OTLP gRPC to Jaeger
- **UI:** Jaeger UI (http://localhost:16686)

#### Langfuse
- **Purpose:** LLM observability
- **Logged:** All LLM calls (prompts, responses, tokens, cost)
- **Metadata:** agent name, request_id, temperature
- **UI:** Langfuse dashboard (http://localhost:3000)

#### Prometheus + Grafana
- **Purpose:** Performance metrics
- **Metrics:**
  - investigations_total (by status)
  - investigation_duration_seconds (histogram)
  - agent_latency_seconds (histogram, by agent)
  - llm_tokens_total (counter, by type)
  - tool_calls_total (counter, by tool, status)
- **UI:** Grafana dashboards (http://localhost:3001)

#### investigation_trace.json
- **Purpose:** Complete audit trail
- **Contents:**
  - All agent decisions
  - All tool calls (inputs + outputs)
  - All LLM calls (prompts + responses + tokens)
  - Risk scores
  - Guardrail results
  - Total cost
- **Storage:** Exported to file system, referenced in PostgreSQL

---

## Data Flow

### Investigation Lifecycle

```
1. Investigation Created
   │
   ├─> FastAPI generates request_id
   ├─> n8n stores in Redis (TTL: 24h)
   └─> Status: PENDING
   │
2. Triage Agent
   │
   ├─> Reads transaction data
   ├─> Detects anomaly (or not)
   ├─> State saved to PostgreSQL (checkpoint)
   └─> If no anomaly → END (Status: COMPLETED)
   │
3. Research Agent (if anomaly detected)
   │
   ├─> Generates tool calls based on investigation_level
   ├─> Tool executor validates schemas
   ├─> Tools executed (cached in Redis)
   ├─> Evidence accumulated
   └─> State saved to PostgreSQL (checkpoint)
   │
4. Policy Agent
   │
   ├─> RAG retrieval from FAISS
   ├─> Violation detection
   ├─> Citation extraction
   └─> State saved to PostgreSQL (checkpoint)
   │
5. Risk Agent
   │
   ├─> Risk score calculation (formula-based)
   ├─> Recommended action assignment
   └─> State saved to PostgreSQL (checkpoint)
   │
6. Guardrail Agent
   │
   ├─> Multi-layer validation
   ├─> If FAILED and retry < 2 → RESEARCH (loop back)
   ├─> If FAILED and retry >= 2 → END (Status: FAILED)
   └─> If PASSED → Continue
   │
7. Report Agent
   │
   ├─> Synthesize final report
   ├─> Store report in PostgreSQL
   ├─> Export investigation_trace.json
   └─> Status: COMPLETED
   │
8. n8n Post-Processing
   │
   ├─> If risk_score >= 0.8 → Send alert (email/Slack)
   ├─> Update Redis status
   └─> Return response to FastAPI
```

### State Transitions

```
InvestigationState {
    // Initially
    request_id: "inv_123"
    status: "pending"

    // After Triage
    triage_output: {...}
    agent_history: ["triage"]

    // After Research
    evidence: [Evidence(...), Evidence(...)]
    agent_history: ["triage", "research"]
    tool_calls: [...]

    // After Policy
    policy_violations: [PolicyViolation(...)]
    agent_history: [..., "policy"]

    // After Risk
    risk_score: RiskScore(...)
    agent_history: [..., "risk"]

    // After Guardrail (passed)
    guardrail_result: GuardrailResult(passed=true)
    agent_history: [..., "guardrail"]

    // After Report
    final_report: FinalReport(...)
    status: "completed"
    completed_at: "2026-02-16T10:35:22Z"
}
```

---

## Technology Stack

| Component | Technology | Version | Purpose |
|-----------|------------|---------|---------|
| **Runtime** | Python | 3.11+ | Main language |
| **LLM** | Google Gemini 1.5 Flash | Latest | Reasoning model |
| **Embeddings** | BAAI/bge-small-en-v1.5 | Latest | Semantic search |
| **Classifier** | DistilBERT | Latest | Optional classification |
| **Orchestration** | LangGraph | 0.x | Multi-agent pipeline |
| **API** | FastAPI | 0.110+ | REST gateway |
| **Workflow** | n8n | Latest | Async orchestration |
| **Database** | PostgreSQL | 15+ | Long-term storage |
| **Cache** | Redis | 7+ | Short-term memory |
| **Vector DB** | FAISS/Chroma | Latest | Semantic search |
| **Tracing** | OpenTelemetry | Latest | Distributed tracing |
| **LLM Logging** | Langfuse | Latest | LLM observability |
| **Metrics** | Prometheus | Latest | Performance monitoring |
| **Dashboards** | Grafana | Latest | Visualization |
| **Migrations** | Alembic | Latest | Database schema |
| **Testing** | Pytest | Latest | Unit/integration tests |
| **Type Checking** | Mypy | Latest | Static analysis |
| **Linting** | Ruff | Latest | Code quality |
| **Formatting** | Black | Latest | Code formatting |
| **Container** | Docker | Latest | Deployment |

---

## Security & Compliance

### Authentication & Authorization
- API key authentication (FastAPI)
- n8n webhook authentication
- Role-based access control (planned)

### Data Security
- Encryption at rest (PostgreSQL)
- Encryption in transit (TLS)
- Secret management (environment variables, Vault planned)

### Audit Compliance
- Complete investigation traces
- All agent decisions logged
- All tool calls recorded
- All LLM calls tracked
- Immutable audit trail in PostgreSQL

### Guardrails
- LLMs never directly execute tools
- Schema validation (Pydantic)
- Confidence thresholds (>= 0.6)
- Hallucination detection
- Speculative language rejection

---

## Scalability

### Horizontal Scaling
- **FastAPI**: Stateless, can scale horizontally
- **n8n**: Can run multiple instances
- **LangGraph**: Stateless agent execution
- **PostgreSQL**: Read replicas for queries
- **Redis**: Clustering for high availability

### Performance Targets
- Agent latency: < 2s per agent
- Query performance: < 100ms
- RAG retrieval: < 200ms
- Investigation throughput: > 10/minute

### Optimization Strategies
- Tool result caching (Redis)
- Connection pooling (PostgreSQL, Redis)
- Parallel tool execution (Research Agent)
- Vector index optimization (FAISS)

---

## Deployment

### Local Development
```bash
docker-compose up -d  # All services
poetry run uvicorn src.api.main:app --reload
```

### Production (Planned)
- **Platform**: Kubernetes
- **CI/CD**: GitHub Actions
- **Secrets**: HashiCorp Vault
- **Monitoring**: Prometheus + Grafana
- **Logging**: ELK Stack

---

**Document Status**: Complete
**Next Steps**: Implementation Phase 2 (Infrastructure)
