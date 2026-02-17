import { useState, useEffect, useRef } from 'react';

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
  timestamp: string;
}

interface ToolCall {
  tool: string;
  arguments: any;
  result: any;
  timestamp: string;
}

interface AgentWorkflowViewerProps {
  agentHistory: AgentStep[];
  llmCalls?: LLMCall[];
  toolCalls?: ToolCall[];
  status: string;
}

export function AgentWorkflowViewer({
  agentHistory,
  llmCalls = [],
  toolCalls = [],
  status
}: AgentWorkflowViewerProps) {
  const [expanded, setExpanded] = useState(true);
  const [showThinking, setShowThinking] = useState(false);
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when new steps arrive
  useEffect(() => {
    if (expanded && bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [agentHistory, expanded]);

  const agents = [
    { name: 'TriageAgent', icon: '🎯', color: 'blue' },
    { name: 'ResearchAgent', icon: '🔍', color: 'purple' },
    { name: 'PolicyAgent', icon: '📋', color: 'indigo' },
    { name: 'RiskAgent', icon: '⚠️', color: 'orange' },
    { name: 'GuardrailAgent', icon: '🛡️', color: 'green' },
    { name: 'ReportAgent', icon: '📊', color: 'gray' },
  ];

  const getAgentInfo = (agentName: string) => {
    return agents.find(a => a.name === agentName) || {
      name: agentName,
      icon: '🤖',
      color: 'gray'
    };
  };

  const getAgentSteps = (agentName: string) => {
    return agentHistory.filter(step => step.agent === agentName);
  };

  const getAgentLLMCalls = (agentName: string) => {
    return llmCalls.filter(call => call.agent === agentName);
  };

  const getAgentToolCalls = (agentName: string) => {
    // Find tool calls during agent execution
    const agentSteps = getAgentSteps(agentName);
    if (agentSteps.length === 0) return [];

    const agentStart = new Date(agentSteps[0].timestamp).getTime();
    const agentEnd = agentSteps.length > 1
      ? new Date(agentSteps[agentSteps.length - 1].timestamp).getTime()
      : Date.now();

    return toolCalls.filter(call => {
      const callTime = new Date(call.timestamp).getTime();
      return callTime >= agentStart && callTime <= agentEnd;
    });
  };

  return (
    <div className="bg-white shadow-sm rounded-lg overflow-hidden">
      {/* Header */}
      <div
        className="px-6 py-4 border-b border-gray-200 flex items-center justify-between cursor-pointer hover:bg-gray-50"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center space-x-3">
          <h2 className="text-lg font-medium text-gray-900">
            Agent Workflow Execution
          </h2>
          {status === 'running' && (
            <span className="flex items-center space-x-1">
              <span className="animate-pulse w-2 h-2 bg-blue-500 rounded-full"></span>
              <span className="text-sm text-blue-600">Running</span>
            </span>
          )}
        </div>
        <div className="flex items-center space-x-2">
          <button
            onClick={(e) => {
              e.stopPropagation();
              setShowThinking(!showThinking);
            }}
            className={`px-3 py-1 text-xs font-medium rounded-md ${
              showThinking
                ? 'bg-indigo-100 text-indigo-700'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            {showThinking ? '🧠 Thinking Visible' : '🧠 Show Thinking'}
          </button>
          <span className="text-gray-400">
            {expanded ? '▼' : '▶'}
          </span>
        </div>
      </div>

      {/* Content */}
      {expanded && (
        <div className="px-6 py-4">
          {/* Agent Progress Timeline */}
          <div className="mb-6">
            <h3 className="text-sm font-medium text-gray-700 mb-3">Progress</h3>
            <div className="flex items-center space-x-2">
              {agents.map((agent, index) => {
                const agentSteps = getAgentSteps(agent.name);
                const isActive = agentSteps.length > 0 &&
                  agentSteps[agentSteps.length - 1].action === 'started';
                const isComplete = agentSteps.some(step => step.action === 'completed');
                const hasFailed = agentSteps.some(step => step.action === 'failed');

                return (
                  <div key={agent.name} className="flex items-center flex-1">
                    <button
                      onClick={() => setSelectedAgent(
                        selectedAgent === agent.name ? null : agent.name
                      )}
                      className={`flex flex-col items-center space-y-1 p-2 rounded-lg transition-all ${
                        selectedAgent === agent.name
                          ? 'bg-indigo-50 ring-2 ring-indigo-500'
                          : 'hover:bg-gray-50'
                      }`}
                    >
                      <div className={`w-10 h-10 rounded-full flex items-center justify-center text-lg ${
                        isActive
                          ? `bg-blue-100 ring-2 ring-blue-500 animate-pulse`
                          : isComplete
                          ? 'bg-green-100 text-green-700'
                          : hasFailed
                          ? 'bg-red-100 text-red-700'
                          : 'bg-gray-100 text-gray-400'
                      }`}>
                        {agent.icon}
                      </div>
                      <span className="text-xs font-medium text-gray-700">
                        {agent.name.replace('Agent', '')}
                      </span>
                      {isActive && (
                        <span className="text-xs text-blue-600">Running...</span>
                      )}
                      {isComplete && (
                        <span className="text-xs text-green-600">✓ Done</span>
                      )}
                    </button>
                    {index < agents.length - 1 && (
                      <div className={`flex-1 h-0.5 ${
                        isComplete ? 'bg-green-500' : 'bg-gray-200'
                      }`} />
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Selected Agent Details */}
          {selectedAgent && (
            <div className="mb-6 p-4 bg-indigo-50 border border-indigo-200 rounded-lg">
              <h3 className="text-sm font-medium text-indigo-900 mb-3">
                {getAgentInfo(selectedAgent).icon} {selectedAgent} Details
              </h3>

              {/* Agent Steps */}
              <div className="space-y-2 mb-4">
                <p className="text-xs font-medium text-indigo-700">Execution Steps:</p>
                {getAgentSteps(selectedAgent).map((step, index) => (
                  <div key={index} className="text-sm text-indigo-800 pl-4 border-l-2 border-indigo-300">
                    <span className="font-medium">{step.action}</span>
                    {step.details && (
                      <pre className="text-xs mt-1 text-indigo-600 overflow-x-auto">
                        {JSON.stringify(step.details, null, 2)}
                      </pre>
                    )}
                  </div>
                ))}
              </div>

              {/* Tool Calls */}
              {getAgentToolCalls(selectedAgent).length > 0 && (
                <div className="space-y-2 mb-4">
                  <p className="text-xs font-medium text-indigo-700">Tool Calls:</p>
                  {getAgentToolCalls(selectedAgent).map((call, index) => (
                    <div key={index} className="text-sm bg-white p-2 rounded border border-indigo-200">
                      <span className="font-medium text-indigo-900">🔧 {call.tool}</span>
                      <details className="mt-1">
                        <summary className="text-xs text-indigo-600 cursor-pointer hover:text-indigo-800">
                          View arguments & result
                        </summary>
                        <div className="mt-2 space-y-2">
                          <div>
                            <p className="text-xs font-medium text-gray-700">Arguments:</p>
                            <pre className="text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto">
                              {JSON.stringify(call.arguments, null, 2)}
                            </pre>
                          </div>
                          <div>
                            <p className="text-xs font-medium text-gray-700">Result:</p>
                            <pre className="text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto max-h-32">
                              {JSON.stringify(call.result, null, 2)}
                            </pre>
                          </div>
                        </div>
                      </details>
                    </div>
                  ))}
                </div>
              )}

              {/* LLM Thinking */}
              {showThinking && getAgentLLMCalls(selectedAgent).length > 0 && (
                <div className="space-y-2">
                  <p className="text-xs font-medium text-indigo-700">🧠 LLM Thinking:</p>
                  {getAgentLLMCalls(selectedAgent).map((call, index) => (
                    <div key={index} className="text-sm bg-white p-3 rounded border border-indigo-200">
                      <details>
                        <summary className="font-medium text-indigo-900 cursor-pointer hover:text-indigo-700">
                          Call #{index + 1} {call.tokens && `(${call.tokens} tokens)`}
                        </summary>
                        <div className="mt-2 space-y-2">
                          <div>
                            <p className="text-xs font-medium text-gray-700">Prompt:</p>
                            <pre className="text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto max-h-32">
                              {call.prompt}
                            </pre>
                          </div>
                          <div>
                            <p className="text-xs font-medium text-gray-700">Response:</p>
                            <pre className="text-xs text-gray-600 bg-gray-50 p-2 rounded overflow-x-auto max-h-32">
                              {call.response}
                            </pre>
                          </div>
                        </div>
                      </details>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Real-time Execution Log */}
          <div className="space-y-3 max-h-96 overflow-y-auto">
            <h3 className="text-sm font-medium text-gray-700 sticky top-0 bg-white pb-2">
              Execution Log
            </h3>

            {agentHistory.length === 0 ? (
              <p className="text-sm text-gray-500 italic">
                Waiting for investigation to start...
              </p>
            ) : (
              <>
                {agentHistory.map((step, index) => {
                  const agentInfo = getAgentInfo(step.agent);
                  const isLatest = index === agentHistory.length - 1;

                  return (
                    <div
                      key={index}
                      className={`flex items-start space-x-3 p-3 rounded-lg transition-all ${
                        isLatest && status === 'running'
                          ? 'bg-blue-50 border border-blue-200 animate-pulse-slow'
                          : 'bg-gray-50'
                      }`}
                    >
                      <div className={`text-2xl flex-shrink-0`}>
                        {agentInfo.icon}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between">
                          <p className="text-sm font-medium text-gray-900">
                            {step.agent}
                          </p>
                          <span className="text-xs text-gray-500">
                            {new Date(step.timestamp).toLocaleTimeString()}
                          </span>
                        </div>
                        <p className="text-sm text-gray-700 mt-1">
                          <span className="font-medium capitalize">{step.action}</span>
                          {step.details && (
                            <span className="text-gray-600">
                              {' '}- {typeof step.details === 'string'
                                ? step.details
                                : JSON.stringify(step.details).substring(0, 100)}
                            </span>
                          )}
                        </p>
                        {step.status && (
                          <span className={`inline-block mt-1 px-2 py-0.5 text-xs rounded ${
                            step.status === 'success'
                              ? 'bg-green-100 text-green-700'
                              : step.status === 'error'
                              ? 'bg-red-100 text-red-700'
                              : 'bg-gray-100 text-gray-700'
                          }`}>
                            {step.status}
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
                <div ref={bottomRef} />
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
