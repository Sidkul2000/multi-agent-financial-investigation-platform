# Quick Start Guide

Get the multi-agent investigation platform running in **5 minutes**.

## Prerequisites

- **Python 3.12+**
- **Poetry** (`pip install poetry`)
- **Node.js 18+** and npm

## Step 1: Install Dependencies

```bash
# Install Python dependencies
poetry install

# Install UI dependencies
cd ui && npm install && cd ..
```

**Note:** If you see errors about `chromadb` requiring C++ build tools, that's fine - we use FAISS instead.

## Step 2: Configure Environment

Your `.env` file should have:

```env
# REQUIRED
GOOGLE_API_KEY=your_actual_google_gemini_key

# OPTIONAL (for LLM observability)
LANGFUSE_SECRET_KEY=your_key
LANGFUSE_PUBLIC_KEY=your_key
LANGFUSE_HOST=https://cloud.langfuse.com
```

Get your Google Gemini API key: https://aistudio.google.com/app/apikey

## Step 3: Start the System

### Using the Startup Script (Recommended)

```bash
poetry run python start_api.py
```

This validates your environment and starts the API on http://localhost:8000

### Manual Start

**Terminal 1 - API:**
```bash
poetry run uvicorn src.api.main:app --reload
```

**Terminal 2 - UI (new terminal):**
```bash
cd ui
npm run dev
```

UI will be at http://localhost:5173

## Step 4: Test It!

1. **Open UI**: http://localhost:5173
2. **Create Investigation**:
   - Account: `ACC0001`
   - Transactions: `TX001, TX002, TX003`
   - Trigger: `Large transaction spike detected`
3. **Watch Real-Time Execution**:
   - Agent Progress Timeline shows live status
   - Click "🧠 Show Thinking" to see LLM reasoning
   - Click any agent to see tool calls and execution details

## Troubleshooting

### Error: "Module not found"
```bash
poetry install --no-root
```

### Error: "cors_origins ... too many errors"
This has been fixed! Just restart the API.

### Error: "langgraph.checkpoint.postgres"
This has been fixed! The system works without PostgreSQL.

### Warning: Deprecation warnings from langchain_google_genai
Safe to ignore - doesn't affect functionality.

### Port 8000 or 5173 already in use
Kill the existing process or change ports:
```bash
# Find and kill process on Windows
netstat -ano | findstr :8000
taskkill /PID <PID> /F
```

## What Works Right Now

✅ **Complete multi-agent pipeline** - All 6 agents (Triage → Research → Policy → Risk → Guardrail → Report)
✅ **LangGraph orchestration** - State machine with conditional routing
✅ **FastAPI REST API** - Full CRUD operations
✅ **React UI** - Real-time updates, workflow viewer
✅ **Agent Workflow Viewer** - Perfect for interview demos!
✅ **Hallucination detection** - Multi-layer guardrails
✅ **Observability** - OpenTelemetry + Langfuse + Prometheus (optional)

## What's Optional

These are NOT required for demos/interviews:

- PostgreSQL persistence (using in-memory storage)
- Redis caching
- n8n workflow integration
- RAG policy retrieval
- FRED economic data tool

## Interview Demo Tips

The **Agent Workflow Viewer** is perfect for showing how the system works:

1. Start an investigation with ACC0001
2. Keep detail page open to show real-time progress
3. Toggle "Show Thinking" to reveal LLM prompts/responses
4. Click agent icons to show tool calls
5. Scroll execution log to show chronological flow

See `docs/AGENT_WORKFLOW_VIEWER.md` for complete talking points!

## API Documentation

http://localhost:8000/docs - Interactive Swagger UI
http://localhost:8000/redoc - ReDoc documentation

## Getting Help

- Check `docs/AGENT_WORKFLOW_VIEWER.md` for interview tips
- Check `.env` file for correct API keys
- Make sure port 8000 and 5173 are free
- Use the startup script for better error messages

That's it! You're ready to demo the system. 🚀
