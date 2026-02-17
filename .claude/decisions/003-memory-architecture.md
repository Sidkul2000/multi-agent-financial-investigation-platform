# ADR 003: Multi-Tier Memory Architecture

## Status
**Accepted** - 2026-02-16

## Context

The investigation system requires multiple types of memory with different characteristics:

1. **Short-term memory** - Temporary state during investigation (conversation context, intermediate results)
2. **Long-term memory** - Permanent investigation records (audit trail, historical data)
3. **Vector memory** - Semantic search over policy documents (RAG retrieval)

### Requirements

- **Short-term**: Fast read/write, TTL-based expiry, 24-hour retention
- **Long-term**: ACID compliance, permanent storage, query capability
- **Vector**: High-dimensional embeddings, similarity search, read-only after indexing

### Access Patterns

- **Agents**: Read previous agent outputs from shared state
- **API**: Query investigation history
- **Policy retrieval**: Semantic search over embeddings
- **Audit**: Complete trace of all state changes

## Decision

**Implement a multi-tier memory architecture:**

1. **Short-term Memory**: **Redis**
   - Investigation state during execution
   - Agent conversation history
   - Tool call results (cached)
   - TTL: 24 hours

2. **Long-term Memory**: **PostgreSQL**
   - Investigation records (permanent)
   - Transaction data
   - Account profiles
   - LangGraph checkpoints
   - Audit logs

3. **Vector Memory**: **FAISS** (local) or **Chroma** (persistent)
   - Policy document embeddings
   - BGE-small-en-v1.5 embeddings (384 dimensions)
   - Read-only after initial indexing

## Implementation

### Redis (Short-term Memory)

```python
# src/memory/redis_memory.py
from redis import Redis
from pydantic import BaseModel
import json

class RedisMemory:
    def __init__(self, redis_url: str):
        self.client = Redis.from_url(redis_url, decode_responses=True)

    async def store_state(
        self,
        investigation_id: str,
        state: BaseModel,
        ttl: int = 86400  # 24 hours
    ):
        """Store investigation state with TTL"""
        key = f"investigation:{investigation_id}:state"
        value = state.model_dump_json()
        self.client.setex(key, ttl, value)

    async def get_state(
        self,
        investigation_id: str
    ) -> dict | None:
        """Retrieve investigation state"""
        key = f"investigation:{investigation_id}:state"
        value = self.client.get(key)
        return json.loads(value) if value else None

    async def cache_tool_result(
        self,
        tool_name: str,
        input_hash: str,
        result: dict,
        ttl: int = 3600  # 1 hour
    ):
        """Cache deterministic tool results"""
        key = f"tool:{tool_name}:{input_hash}"
        self.client.setex(key, ttl, json.dumps(result))
```

### PostgreSQL (Long-term Memory)

```python
# src/data/models/investigation.py
from sqlalchemy import Column, String, JSON, DateTime, Float
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(String, primary_key=True)
    account_id = Column(String, nullable=False, index=True)
    transaction_ids = Column(JSON, nullable=False)

    # Agent outputs
    triage_output = Column(JSON)
    evidence = Column(JSON)
    policy_violations = Column(JSON)
    risk_score = Column(Float, index=True)
    guardrail_result = Column(JSON)
    final_report = Column(JSON)

    # Execution trace
    agent_history = Column(JSON)
    tool_calls = Column(JSON)
    llm_calls = Column(JSON)

    # Timestamps
    created_at = Column(DateTime, nullable=False, index=True)
    completed_at = Column(DateTime)

    # Metadata
    status = Column(String, index=True)  # 'pending', 'completed', 'failed'
    error_message = Column(String, nullable=True)
```

```python
# src/data/repositories/investigation_repository.py
from sqlalchemy.orm import Session
from .models import Investigation

class InvestigationRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, investigation: Investigation) -> Investigation:
        self.db.add(investigation)
        self.db.commit()
        self.db.refresh(investigation)
        return investigation

    def find_by_id(self, investigation_id: str) -> Investigation | None:
        return self.db.query(Investigation).filter(
            Investigation.id == investigation_id
        ).first()

    def find_high_risk(self, threshold: float = 0.8) -> list[Investigation]:
        return self.db.query(Investigation).filter(
            Investigation.risk_score >= threshold
        ).order_by(Investigation.created_at.desc()).all()
```

### FAISS (Vector Memory)

```python
# src/memory/vector_store.py
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

class FAISSVectorStore:
    def __init__(self, embedding_model: str = "BAAI/bge-small-en-v1.5"):
        self.model = SentenceTransformer(embedding_model)
        self.index = None
        self.documents = []

    def build_index(self, documents: list[dict]):
        """Build FAISS index from documents"""
        texts = [doc["content"] for doc in documents]
        embeddings = self.model.encode(texts, convert_to_numpy=True)

        # Create FAISS index (L2 distance)
        dimension = embeddings.shape[1]  # 384 for BGE-small
        self.index = faiss.IndexFlatL2(dimension)
        self.index.add(embeddings)

        self.documents = documents

    def search(
        self,
        query: str,
        k: int = 5,
        min_score: float = 0.7
    ) -> list[dict]:
        """Semantic search with relevance filtering"""
        query_embedding = self.model.encode([query], convert_to_numpy=True)

        # Search
        distances, indices = self.index.search(query_embedding, k)

        # Convert L2 distance to similarity score (0-1)
        similarities = 1 / (1 + distances[0])

        # Filter by minimum score
        results = []
        for idx, score in zip(indices[0], similarities):
            if score >= min_score:
                results.append({
                    "document": self.documents[idx],
                    "score": float(score)
                })

        return results
```

### Memory Consolidation Pipeline

```python
# src/memory/consolidation.py
from datetime import datetime, timedelta

class MemoryConsolidation:
    """Hourly job to sync Redis → PostgreSQL"""

    async def consolidate(self):
        """
        1. Scan Redis for completed investigations
        2. Move to PostgreSQL
        3. Delete from Redis (except ongoing investigations)
        """
        # Find completed investigations in Redis
        keys = redis.keys("investigation:*:state")

        for key in keys:
            state = redis.get(key)
            if state["status"] == "completed":
                # Store in PostgreSQL
                investigation_repo.create(Investigation(**state))

                # Delete from Redis
                redis.delete(key)

    async def cleanup_expired(self):
        """Delete investigations older than 24 hours from Redis"""
        # Redis TTL handles this automatically
        pass
```

## Alternatives Considered

### 1. Single PostgreSQL for Everything
**Pros:**
- Simpler architecture (one database)
- ACID guarantees for all data

**Cons:**
- Slow for short-term state (high write latency)
- No TTL-based expiry
- Vector search requires pgvector extension
- Performance bottleneck

**Verdict:** ❌ Rejected - Not optimized for short-term state

### 2. Single Redis for Everything
**Pros:**
- Fast reads/writes
- Simple setup

**Cons:**
- No ACID guarantees
- Data loss risk (in-memory)
- No complex queries
- Not suitable for long-term storage

**Verdict:** ❌ Rejected - Cannot replace PostgreSQL for audit logs

### 3. MongoDB for Long-term Memory
**Pros:**
- Flexible schema
- Document-oriented (matches JSON state)

**Cons:**
- Less mature than PostgreSQL
- Weaker ACID guarantees
- Vector search requires Atlas (cloud)
- Additional technology to learn

**Verdict:** ❌ Rejected - PostgreSQL sufficient and more reliable

### 4. Pinecone/Weaviate for Vector Memory
**Pros:**
- Managed vector database
- Good performance

**Cons:**
- Requires external service (cloud dependency)
- Cost for API calls
- Network latency
- Violates "NO AWS usage" requirement

**Verdict:** ❌ Rejected - Must run locally (FAISS/Chroma)

## Rationale

Multi-tier memory is **optimal** because:

1. **Redis**: Perfect for short-term state (fast, TTL-based expiry)
2. **PostgreSQL**: Industry-standard for ACID compliance and audit logs
3. **FAISS**: Fast local vector search, no cloud dependencies
4. **Clear separation**: Each tier optimized for its use case
5. **Scalability**: Each tier scales independently

## Consequences

### Positive

✅ **Performance**: Fast short-term reads/writes (Redis)
✅ **Reliability**: ACID guarantees for audit logs (PostgreSQL)
✅ **Cost**: No cloud vector DB costs (FAISS local)
✅ **Compliance**: Complete audit trail in PostgreSQL
✅ **Scalability**: Independent scaling for each tier

### Negative

⚠️ **Complexity**: 3 separate storage systems to manage
⚠️ **Consistency**: Data exists in multiple places temporarily
⚠️ **Synchronization**: Consolidation pipeline required

### Mitigation Strategies

1. **Complexity**: Docker Compose manages all services together
2. **Consistency**: Consolidation pipeline runs hourly
3. **Monitoring**: Health checks for each storage system

## Memory Lifecycle

```
Investigation Created
    ↓
State stored in Redis (TTL: 24h)
    ↓
Agents read/write state from Redis
    ↓
Investigation Completed
    ↓
Consolidation Pipeline runs (hourly)
    ↓
State moved to PostgreSQL (permanent)
    ↓
Redis state deleted
    ↓
Audit queries run on PostgreSQL
```

## Validation

### Success Criteria

- ✅ Redis read/write latency < 10ms
- ✅ PostgreSQL query latency < 100ms
- ✅ FAISS vector search < 200ms
- ✅ Consolidation pipeline completes < 5 minutes
- ✅ No data loss during consolidation

### Test Cases

1. **Short-term storage**: State stored in Redis with TTL
2. **Long-term storage**: Investigation moved to PostgreSQL
3. **Vector search**: Policy retrieval returns top-5 results
4. **Consolidation**: Completed investigations synced hourly
5. **TTL expiry**: Redis keys deleted after 24 hours

## References

- [Redis Documentation](https://redis.io/docs/)
- [PostgreSQL JSON Support](https://www.postgresql.org/docs/current/datatype-json.html)
- [FAISS Documentation](https://github.com/facebookresearch/faiss/wiki)
- [LangGraph Checkpointing](https://python.langchain.com/docs/langgraph/checkpointing)

## Related Decisions

- ADR 001: LangGraph Orchestration (uses PostgreSQL for checkpoints)
- ADR 002: n8n Workflow Integration (uses Redis for workflow state)
- ADR 004: Tool Execution Sandbox (uses Redis for tool result caching)

---

**Decision Made By**: Architecture Team
**Date**: 2026-02-16
**Review Date**: 2026-05-16 (3 months)
