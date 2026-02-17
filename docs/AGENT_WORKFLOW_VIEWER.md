# Agent Workflow Viewer - Interview Demo Guide

## Overview

The **Agent Workflow Viewer** is a real-time visualization component that shows the internal thinking process and execution flow of the multi-agent investigation system. This is perfect for demonstrating how the system works in technical interviews.

## Features

### 1. Real-Time Progress Tracking
- **Visual Timeline** - Shows all 6 agents in sequence with status indicators
- **Live Updates** - Auto-refreshes every 3 seconds while investigation is running
- **Status Indicators**:
  - 🔵 Blue pulsing = Currently executing
  - ✅ Green = Completed successfully
  - ❌ Red = Failed
  - ⚪ Gray = Not yet started

### 2. Agent Execution Details
Click on any agent in the timeline to see:
- **Execution Steps** - All actions performed by that agent
- **Tool Calls** - Which tools were invoked and their results
- **LLM Thinking** - Prompts sent and responses received (toggle "Show Thinking")

### 3. Execution Log
- Chronological log of all agent actions
- Latest action highlighted with pulse animation
- Timestamps for each step
- Auto-scrolls to latest activity

## How to Use in Interviews

### **Demo Scenario 1: Explain the Multi-Agent Architecture**

1. **Start an Investigation**:
   ```
   - Go to "New Investigation"
   - Account: ACC0001
   - Transactions: TX001, TX002, TX003
   - Trigger: "Large transaction spike detected"
   - Click "Create Investigation"
   ```

2. **Show the Real-Time Progress**:
   - Point to the **Agent Progress Timeline** at the top
   - Explain: "We have 6 specialized agents that run sequentially"
   - Watch as each agent lights up in real-time
   - Note the pulsing blue indicator showing which agent is currently running

3. **Explain Each Agent's Role**:
   - **🎯 Triage** (Blue): "Decides if the anomaly is worth investigating"
   - **🔍 Research** (Purple): "Collects evidence from multiple data sources"
   - **📋 Policy** (Indigo): "Checks against compliance policies using RAG"
   - **⚠️ Risk** (Orange): "Calculates weighted risk scores"
   - **🛡️ Guardrail** (Green): "Validates evidence quality and prevents hallucinations"
   - **📊 Report** (Gray): "Generates the final audit report"

### **Demo Scenario 2: Show Agent Thinking Process**

1. **Click on "🧠 Show Thinking"** button
   - This reveals the LLM prompts and responses
   - Explains how each agent "thinks" about the problem

2. **Click on an Agent** (e.g., TriageAgent):
   - Shows **Execution Steps**: "started", "analyzing", "completed"
   - Shows **Tool Calls**: Which tools were invoked (e.g., "get_account", "get_transactions")
   - Shows **LLM Thinking**: The actual prompt sent and response received

3. **Expand Tool Call Details**:
   - Click "View arguments & result"
   - Shows the exact parameters passed to the tool
   - Shows the data returned
   - Demonstrates transparency and auditability

### **Demo Scenario 3: Explain LangGraph Orchestration**

1. **Point to the Sequential Flow**:
   - "Notice how agents execute one after another"
   - "Each agent adds to the investigation state"
   - "Later agents use outputs from earlier agents"

2. **Show Conditional Routing**:
   - "If Triage dismisses the case, we skip directly to Report"
   - "If Guardrails fail, investigation is aborted"
   - "This is powered by LangGraph state machine"

3. **Explain State Accumulation**:
   - "Each agent reads from and writes to shared state"
   - "Evidence accumulates across agents"
   - "Final report synthesizes all findings"

### **Demo Scenario 4: Demonstrate Guardrails**

1. **Wait for GuardrailAgent to Execute**:
   - Click on **🛡️ GuardrailAgent** in timeline
   - Show **Execution Steps**:
     - "Validating evidence backing"
     - "Checking policy citations"
     - "Detecting speculative language"
     - "Validating consistency"

2. **Explain Safety Mechanisms**:
   - "Every claim must be backed by evidence"
   - "All violations must have policy citations"
   - "System detects speculative language like 'might' or 'possibly'"
   - "Prevents hallucinations before generating final report"

### **Demo Scenario 5: Show Real-Time Updates**

1. **Start Investigation and Watch Live**:
   - Keep the detail page open
   - Watch as the **Execution Log** grows in real-time
   - Point out the auto-scroll to latest activity
   - Show the pulsing animation on current activity

2. **Explain Asynchronous Execution**:
   - "API returns immediately with 'pending' status"
   - "Investigation runs in background"
   - "UI polls every 3 seconds for updates"
   - "User sees progress without blocking"

## Interview Talking Points

### **Technical Architecture**
- "We use LangGraph for agent orchestration"
- "Each agent is a specialized LLM with specific tools and temperature settings"
- "State is managed via TypedDict with operator.add for accumulation"
- "Conditional routing based on agent outputs"

### **Production-Grade Features**
- "Complete observability with OpenTelemetry tracing"
- "All LLM calls logged to Langfuse for cost tracking"
- "Prometheus metrics for performance monitoring"
- "Multi-layer guardrails prevent hallucinations"

### **Scalability**
- "Background task execution via FastAPI BackgroundTasks"
- "Can handle multiple concurrent investigations"
- "State checkpointing to PostgreSQL for persistence"
- "n8n workflow integration for automated alerting"

### **Explainability**
- "Every decision is traceable to specific evidence"
- "All tool calls and results are logged"
- "LLM prompts and responses are recorded"
- "Complete audit trail for regulatory compliance"

## Key Metrics to Highlight

When showing the workflow viewer, mention:

- **Average Investigation Time**: 10-16 seconds
- **Number of Agent Executions**: 6 agents
- **Tool Calls**: Typically 5-10 per investigation
- **LLM Calls**: ~6-8 calls (one per agent, sometimes more)
- **Evidence Items**: Usually 3-5 pieces per finding
- **Guardrail Checks**: 6 validation checks per investigation

## Common Interview Questions

**Q: How do you prevent hallucinations?**
**A**: Show the GuardrailAgent in action:
- "We have 5 validation checks"
- "Every numeric claim is verified against tool results"
- "All policy citations must match actual policy documents"
- "Speculative language is detected and flagged"
- Click "Show Thinking" to show actual validation logic

**Q: How do agents communicate?**
**A**: Point to the Execution Log:
- "All agents share a common state via LangGraph"
- "Each agent reads state, performs actions, updates state"
- "State includes accumulators for evidence, violations, patterns"
- Show how ResearchAgent findings appear in PolicyAgent decisions

**Q: How do you ensure consistency?**
**A**: Show GuardrailAgent's consistency checks:
- "We validate triage priority matches risk level"
- "Risk score must align with number of violations"
- "Confidence scores must exceed 0.6 threshold"
- Show in tool call results how these checks work

**Q: Can you show me the actual LLM prompts?**
**A**: Click "Show Thinking" and select an agent:
- Expand LLM call details
- Show the structured prompt format
- Explain temperature settings (0 for decisions, 0.3 for explanations)
- Show JSON response parsing

## Tips for Great Demos

1. **Prepare Data**: Use ACC0001 with TX001-TX003 (known to have violations)
2. **Start Early**: Create investigation before talking, let it run while explaining
3. **Use "Show Thinking"**: Toggle on for technical deep-dives
4. **Click Agents**: Interact with timeline to show details
5. **Scroll Log**: Show the chronological execution flow
6. **Highlight Real-Time**: Point out the pulsing animations
7. **Explain Trade-offs**: Discuss async execution, polling frequency, etc.

## Screenshot Locations (Conceptual)

For preparing slides:
- Timeline view with all 6 agents
- Clicked agent showing tool calls
- Execution log with scrolling activity
- LLM thinking expanded view
- Tool call arguments and results

## Code References

Point interviewers to:
- `ui/src/components/AgentWorkflowViewer.tsx` - Visualization component
- `src/agents/graph.py` - LangGraph orchestration
- `src/agents/guardrail_agent.py` - Safety validation
- `src/api/routes/investigations.py` - Background execution

---

**Pro Tip**: Start the demo by saying: "Let me show you what's happening under the hood in real-time..." Then click "Show Thinking" and watch their eyes light up! 🚀
