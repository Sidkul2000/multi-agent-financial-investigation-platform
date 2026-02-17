import { useState } from 'react';

interface AgentStep {
  agent: string;
  action: string;
  timestamp: string;
  details?: any;
  status?: string;
}

interface LLMCall {
  agent: string;
  prompt: string;
  response: string;
  tokens?: number;
  latency_ms?: number;
  timestamp: string;
}

interface ToolCall {
  agent: string;
  tool: string;
  arguments: any;
  result: any;
  timestamp: string;
}

interface RAGItem {
  source?: string;
  label?: string;
  summary?: string;
  citation?: string;
  relevance?: number;
  snippet?: string;
}

interface RAGRetrieval {
  agent: string;
  type: 'database' | 'vector_store';
  label: string;
  queries?: string[];
  items: RAGItem[];
}

interface AgentWorkflowViewerProps {
  agentHistory: AgentStep[];
  llmCalls?: LLMCall[];
  toolCalls?: ToolCall[];
  ragRetrievals?: RAGRetrieval[];
  status: string;
}

const AGENT_META: Record<string, { icon: string; label: string }> = {
  TriageAgent:    { icon: '🎯', label: 'Triage' },
  ResearchAgent:  { icon: '🔍', label: 'Research' },
  PolicyAgent:    { icon: '📋', label: 'Policy' },
  RiskAgent:      { icon: '⚠️', label: 'Risk' },
  GuardrailAgent: { icon: '🛡️', label: 'Guardrail' },
  ReportAgent:    { icon: '📊', label: 'Report' },
};

const AGENT_ORDER = ['TriageAgent', 'ResearchAgent', 'PolicyAgent', 'RiskAgent', 'GuardrailAgent', 'ReportAgent'];

export function AgentWorkflowViewer({
  agentHistory,
  llmCalls = [],
  toolCalls = [],
  ragRetrievals = [],
  status,
}: AgentWorkflowViewerProps) {
  const [expanded, setExpanded] = useState(true);
  const [showThinking, setShowThinking] = useState(false);
  const [expandedAgent, setExpandedAgent] = useState<string | null>(null);

  // Deduplicate: keep only the LAST entry per agent (most meaningful)
  const lastEntryByAgent = new Map<string, AgentStep>();
  for (const step of agentHistory) {
    lastEntryByAgent.set(step.agent, step);
  }

  const completedAgents = new Set(lastEntryByAgent.keys());

  const getAgentStatus = (agentName: string): 'done' | 'running' | 'idle' => {
    if (!completedAgents.has(agentName)) return 'idle';
    if (
      status === 'running' &&
      agentHistory.length > 0 &&
      agentHistory[agentHistory.length - 1].agent === agentName
    ) {
      return 'running';
    }
    return 'done';
  };

  const getAgentToolCalls = (agentName: string) =>
    toolCalls.filter(c => c.agent === agentName);

  const getAgentLLMCalls = (agentName: string) =>
    llmCalls.filter(c => c.agent === agentName);

  const getAgentRAG = (agentName: string) =>
    ragRetrievals.filter(r => r.agent === agentName);

  const getSummary = (agentName: string): string => {
    const entry = lastEntryByAgent.get(agentName);
    if (!entry) return '';
    const d = entry.details;
    if (typeof d === 'string') return d;
    if (d && typeof d === 'object') return JSON.stringify(d).substring(0, 140);
    return '';
  };

  const hasThinking = llmCalls.length > 0;

  return (
    <div className="bg-white shadow-sm rounded-lg overflow-hidden">
      {/* Header */}
      <div
        className="px-6 py-4 border-b border-gray-200 flex items-center justify-between cursor-pointer hover:bg-gray-50"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center space-x-3">
          <h2 className="text-lg font-medium text-gray-900">Agent Pipeline</h2>
          {status === 'running' && (
            <span className="flex items-center space-x-1.5">
              <span className="animate-pulse w-2 h-2 bg-blue-500 rounded-full" />
              <span className="text-sm text-blue-600 font-medium">Running</span>
            </span>
          )}
          {status === 'completed' && (
            <span className="text-sm text-green-600 font-medium">✓ Completed</span>
          )}
        </div>
        <div className="flex items-center space-x-2" onClick={e => e.stopPropagation()}>
          {hasThinking && (
            <button
              onClick={() => setShowThinking(!showThinking)}
              title="Show the full LLM prompts and responses for each agent — how it reasoned about the evidence"
              className={`px-3 py-1 text-xs font-medium rounded-md border transition-colors ${
                showThinking
                  ? 'bg-indigo-100 text-indigo-700 border-indigo-300'
                  : 'bg-gray-50 text-gray-600 border-gray-200 hover:bg-gray-100'
              }`}
            >
              🧠 {showThinking ? 'Hide Agent Thinking' : 'Show Agent Thinking'}
            </button>
          )}
          <span className="text-gray-400 text-sm cursor-pointer" onClick={() => setExpanded(!expanded)}>
            {expanded ? '▼' : '▶'}
          </span>
        </div>
      </div>

      {expanded && (
        <div className="px-6 py-5 space-y-5">
          {/* ── Pipeline Progress Bar ── */}
          <div className="flex items-center">
            {AGENT_ORDER.map((agentName, idx) => {
              const meta = AGENT_META[agentName] ?? { icon: '🤖', label: agentName.replace('Agent', '') };
              const agentStatus = getAgentStatus(agentName);

              return (
                <div key={agentName} className="flex items-center flex-1 min-w-0">
                  <button
                    onClick={() => setExpandedAgent(expandedAgent === agentName ? null : agentName)}
                    disabled={agentStatus === 'idle'}
                    title={agentStatus === 'idle' ? `${meta.label} not yet run` : `${meta.label} — click for details`}
                    className={`flex flex-col items-center space-y-1 p-2 rounded-lg transition-all flex-shrink-0 ${
                      agentStatus === 'idle' ? 'cursor-default' :
                      expandedAgent === agentName ? 'bg-indigo-50 ring-2 ring-indigo-400' : 'hover:bg-gray-50'
                    }`}
                  >
                    <div className={`w-10 h-10 rounded-full flex items-center justify-center text-lg ${
                      agentStatus === 'running' ? 'bg-blue-100 ring-2 ring-blue-500 animate-pulse' :
                      agentStatus === 'done'    ? 'bg-green-100' :
                                                  'bg-gray-100 opacity-40'
                    }`}>
                      {meta.icon}
                    </div>
                    <span className={`text-xs font-medium whitespace-nowrap ${agentStatus === 'idle' ? 'text-gray-400' : 'text-gray-700'}`}>
                      {meta.label}
                    </span>
                    {agentStatus === 'running' && <span className="text-xs text-blue-600">Running…</span>}
                    {agentStatus === 'done'    && <span className="text-xs text-green-600 font-semibold">✓</span>}
                  </button>
                  {idx < AGENT_ORDER.length - 1 && (
                    <div className={`flex-1 h-0.5 mx-1 rounded-full ${agentStatus === 'done' ? 'bg-green-400' : 'bg-gray-200'}`} />
                  )}
                </div>
              );
            })}
          </div>

          {/* ── Agent Result Cards ── */}
          {agentHistory.length === 0 ? (
            <p className="text-sm text-gray-400 italic text-center py-4">
              Waiting for investigation to start…
            </p>
          ) : (
            <div className="space-y-2">
              {AGENT_ORDER.filter(a => completedAgents.has(a)).map((agentName) => {
                const meta = AGENT_META[agentName] ?? { icon: '🤖', label: agentName };
                const summary = getSummary(agentName);
                const agentToolCalls = getAgentToolCalls(agentName);
                const agentLLMCalls = getAgentLLMCalls(agentName);
                const agentRAG = getAgentRAG(agentName);
                const lastEntry = lastEntryByAgent.get(agentName)!;
                const isOpen = expandedAgent === agentName;

                return (
                  <div key={agentName} className="border border-gray-200 rounded-lg overflow-hidden">
                    {/* Card row — always visible */}
                    <button
                      onClick={() => setExpandedAgent(isOpen ? null : agentName)}
                      className="w-full flex items-center space-x-3 px-4 py-3 text-left hover:bg-gray-50 transition-colors"
                    >
                      <span className="text-xl flex-shrink-0">{meta.icon}</span>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-sm font-semibold text-gray-800">{meta.label}</span>
                          {summary && (
                            <span className="text-sm text-gray-500 truncate max-w-[480px]" title={summary}>
                              — {summary}
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center space-x-2 flex-shrink-0">
                        <span className="text-xs text-gray-400">
                          {new Date(lastEntry.timestamp).toLocaleTimeString()}
                        </span>
                        {agentToolCalls.length > 0 && (
                          <span className="text-xs bg-purple-50 text-purple-600 px-1.5 py-0.5 rounded font-medium">
                            🔧 {agentToolCalls.length}
                          </span>
                        )}
                        {agentRAG.length > 0 && (
                          <span className="text-xs bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded font-medium">
                            🗄 RAG
                          </span>
                        )}
                        {agentLLMCalls.length > 0 && (
                          <span className="text-xs bg-indigo-50 text-indigo-600 px-1.5 py-0.5 rounded font-medium">
                            🧠 {agentLLMCalls.length}
                          </span>
                        )}
                        <span className="text-xs text-green-600 font-semibold">✓</span>
                        <span className="text-gray-300 text-xs">{isOpen ? '▲' : '▼'}</span>
                      </div>
                    </button>

                    {/* Expanded Details */}
                    {isOpen && (
                      <div className="border-t border-gray-100 bg-gray-50 px-4 py-3 space-y-4">
                        {/* Summary */}
                        {summary && (
                          <div className="text-sm text-gray-700 bg-white border border-gray-200 rounded px-3 py-2">
                            {summary}
                          </div>
                        )}

                        {/* ── RAG / Data Retrieved ── */}
                        {agentRAG.map((retrieval, ri) => (
                          <div key={ri}>
                            <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1">
                              {retrieval.type === 'vector_store' ? '🗄' : '🗃'} {retrieval.label}
                            </p>

                            {/* Queries (vector store only) */}
                            {retrieval.queries && retrieval.queries.length > 0 && (
                              <div className="mb-2">
                                <p className="text-xs text-gray-400 mb-1">Search queries issued:</p>
                                <div className="flex flex-wrap gap-1">
                                  {retrieval.queries.map((q, qi) => (
                                    <span key={qi} className="text-xs bg-blue-50 text-blue-700 border border-blue-100 rounded px-2 py-0.5">
                                      {q}
                                    </span>
                                  ))}
                                </div>
                              </div>
                            )}

                            {/* Items */}
                            <div className="space-y-1">
                              {retrieval.items.map((item, ii) => (
                                <div key={ii} className="bg-white border border-gray-200 rounded px-3 py-2">
                                  {/* Database item */}
                                  {retrieval.type === 'database' && (
                                    <div>
                                      <span className="text-xs font-medium text-gray-700">{item.label}</span>
                                      {item.summary && (
                                        <p className="text-xs text-gray-500 mt-0.5">{item.summary}</p>
                                      )}
                                    </div>
                                  )}
                                  {/* Vector store item */}
                                  {retrieval.type === 'vector_store' && (
                                    <div>
                                      <div className="flex items-center justify-between gap-2">
                                        <span className="text-xs font-medium text-gray-700">{item.citation}</span>
                                        {item.relevance !== undefined && (
                                          <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${
                                            item.relevance >= 0.8 ? 'bg-green-100 text-green-700' :
                                            item.relevance >= 0.6 ? 'bg-yellow-100 text-yellow-700' :
                                            'bg-gray-100 text-gray-500'
                                          }`}>
                                            {(item.relevance * 100).toFixed(0)}% match
                                          </span>
                                        )}
                                      </div>
                                      {item.snippet && (
                                        <p className="text-xs text-gray-500 mt-1 italic line-clamp-2">{item.snippet}</p>
                                      )}
                                    </div>
                                  )}
                                </div>
                              ))}
                              {retrieval.items.length === 0 && (
                                <p className="text-xs text-gray-400 italic">No items retrieved</p>
                              )}
                            </div>
                          </div>
                        ))}

                        {/* ── Tool Calls ── */}
                        {agentToolCalls.length > 0 && (
                          <div>
                            <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">
                              Tool Calls ({agentToolCalls.length})
                            </p>
                            <div className="space-y-1">
                              {agentToolCalls.map((call, i) => (
                                <details key={i} className="bg-white rounded border border-gray-200">
                                  <summary className="px-3 py-2 text-sm text-gray-700 cursor-pointer hover:bg-gray-50 flex items-center space-x-2">
                                    <span className="text-gray-400">🔧</span>
                                    <span className="font-medium">{call.tool}</span>
                                    <span className="text-gray-400 text-xs ml-auto">expand</span>
                                  </summary>
                                  <div className="px-3 pb-3 space-y-2">
                                    <div>
                                      <p className="text-xs font-medium text-gray-500 mb-0.5">Arguments</p>
                                      <pre className="text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto max-h-24">
                                        {JSON.stringify(call.arguments, null, 2)}
                                      </pre>
                                    </div>
                                    <div>
                                      <p className="text-xs font-medium text-gray-500 mb-0.5">Result (first 30 items)</p>
                                      <pre className="text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto max-h-32">
                                        {JSON.stringify(
                                          Array.isArray(call.result) ? call.result.slice(0, 30) : call.result,
                                          null, 2
                                        )}
                                      </pre>
                                    </div>
                                  </div>
                                </details>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* ── LLM Thinking (only when toggle enabled) ── */}
                        {showThinking && agentLLMCalls.length > 0 && (
                          <div>
                            <p className="text-xs font-semibold text-indigo-500 uppercase tracking-wide mb-2 flex items-center gap-1">
                              🧠 Agent Reasoning ({agentLLMCalls.length} LLM call{agentLLMCalls.length > 1 ? 's' : ''})
                            </p>
                            {agentLLMCalls.map((call, i) => (
                              <details key={i} className="bg-indigo-50 rounded border border-indigo-100 mb-1">
                                <summary className="px-3 py-2 text-sm text-indigo-700 cursor-pointer hover:bg-indigo-100 flex items-center gap-2">
                                  <span>Call #{i + 1}</span>
                                  {call.tokens && (
                                    <span className="text-xs text-indigo-400">{call.tokens} tokens</span>
                                  )}
                                  {call.latency_ms && (
                                    <span className="text-xs text-indigo-400">{call.latency_ms}ms</span>
                                  )}
                                  <span className="text-xs text-indigo-300 ml-auto">expand</span>
                                </summary>
                                <div className="px-3 pb-3 space-y-2">
                                  <div>
                                    <p className="text-xs font-medium text-indigo-600 mb-0.5">Prompt (what agent was asked)</p>
                                    <pre className="text-xs text-gray-700 bg-white border border-indigo-100 p-2 rounded overflow-x-auto max-h-48 whitespace-pre-wrap">
                                      {call.prompt}
                                    </pre>
                                  </div>
                                  <div>
                                    <p className="text-xs font-medium text-indigo-600 mb-0.5">Response (how agent reasoned)</p>
                                    <pre className="text-xs text-gray-700 bg-white border border-indigo-100 p-2 rounded overflow-x-auto max-h-48 whitespace-pre-wrap">
                                      {call.response}
                                    </pre>
                                  </div>
                                </div>
                              </details>
                            ))}
                          </div>
                        )}

                        {/* Nudge to enable thinking if it's available but hidden */}
                        {!showThinking && agentLLMCalls.length > 0 && (
                          <p className="text-xs text-gray-400 italic">
                            💡 Enable <strong>Show Agent Thinking</strong> above to see the full LLM reasoning for this agent.
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
