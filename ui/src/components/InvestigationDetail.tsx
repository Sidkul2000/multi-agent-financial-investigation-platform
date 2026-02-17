import { useQuery } from '@tanstack/react-query';
import { useParams, Link } from 'react-router-dom';
import { format } from 'date-fns';
import { apiClient } from '../api/client';
import { StatusBadge } from './StatusBadge';
import { RiskBadge } from './RiskBadge';
import { AgentWorkflowViewer } from './AgentWorkflowViewer';

export function InvestigationDetail() {
  const { id } = useParams<{ id: string }>();

  const { data: investigation, isLoading, error } = useQuery({
    queryKey: ['investigation', id],
    queryFn: () => apiClient.getInvestigation(id!),
    enabled: !!id,
    refetchInterval: (data) => {
      // Stop refetching once completed or failed
      if (data?.status === 'completed' || data?.status === 'failed') {
        return false;
      }
      return 3000; // Refetch every 3 seconds while pending/running
    },
  });

  if (isLoading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600"></div>
      </div>
    );
  }

  if (error || !investigation) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4">
        <p className="text-red-800">Error loading investigation</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <Link to="/investigations" className="text-sm text-indigo-600 hover:text-indigo-900 mb-2 inline-block">
            ← Back to investigations
          </Link>
          <h1 className="text-2xl font-bold text-gray-900">{investigation.investigation_id}</h1>
        </div>
        <StatusBadge status={investigation.status} />
      </div>

      {/* Overview Card */}
      <div className="bg-white shadow-sm rounded-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">Overview</h2>
        </div>
        <div className="px-6 py-4">
          <dl className="grid grid-cols-1 gap-x-4 gap-y-4 sm:grid-cols-2">
            <div>
              <dt className="text-sm font-medium text-gray-500">Account ID</dt>
              <dd className="mt-1 text-sm text-gray-900">{investigation.account_id}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Trigger Reason</dt>
              <dd className="mt-1 text-sm text-gray-900">{investigation.trigger_reason}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Created</dt>
              <dd className="mt-1 text-sm text-gray-900">
                {format(new Date(investigation.created_at), 'MMM d, yyyy HH:mm:ss')}
              </dd>
            </div>
            {investigation.completed_at && (
              <div>
                <dt className="text-sm font-medium text-gray-500">Completed</dt>
                <dd className="mt-1 text-sm text-gray-900">
                  {format(new Date(investigation.completed_at), 'MMM d, yyyy HH:mm:ss')}
                </dd>
              </div>
            )}
            <div>
              <dt className="text-sm font-medium text-gray-500">Transactions</dt>
              <dd className="mt-1 text-sm text-gray-900">{investigation.transaction_ids.length} transactions</dd>
            </div>
            {investigation.triage_decision && (
              <div>
                <dt className="text-sm font-medium text-gray-500">Triage Decision</dt>
                <dd className="mt-1 text-sm text-gray-900">{investigation.triage_decision}</dd>
              </div>
            )}
          </dl>
        </div>
      </div>

      {/* Agent Workflow Viewer - NEW! */}
      <AgentWorkflowViewer
        agentHistory={investigation.agent_history || []}
        llmCalls={investigation.llm_calls || []}
        toolCalls={investigation.tool_calls || []}
        status={investigation.status}
      />

      {/* Risk Assessment */}
      {investigation.risk_level && (
        <div className="bg-white shadow-sm rounded-lg overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200">
            <h2 className="text-lg font-medium text-gray-900">Risk Assessment</h2>
          </div>
          <div className="px-6 py-4">
            <div className="flex items-center space-x-4">
              <RiskBadge level={investigation.risk_level} score={investigation.risk_score} />
              {investigation.confidence_score !== undefined && (
                <div className="text-sm text-gray-600">
                  Confidence: {(investigation.confidence_score * 100).toFixed(0)}%
                </div>
              )}
              {investigation.guardrail_passed !== undefined && (
                <div className="text-sm">
                  Guardrails: <span className={investigation.guardrail_passed ? 'text-green-600' : 'text-red-600'}>
                    {investigation.guardrail_passed ? 'PASSED' : 'FAILED'}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Suspicious Patterns */}
      {investigation.suspicious_patterns && investigation.suspicious_patterns.length > 0 && (
        <div className="bg-white shadow-sm rounded-lg overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200">
            <h2 className="text-lg font-medium text-gray-900">
              Suspicious Patterns ({investigation.suspicious_patterns.length})
            </h2>
          </div>
          <div className="px-6 py-4">
            <ul className="space-y-3">
              {investigation.suspicious_patterns.map((pattern, index) => (
                <li key={index} className="border-l-4 border-orange-400 pl-4 py-2">
                  <div className="font-medium text-gray-900">{pattern.pattern_type}</div>
                  <div className="text-sm text-gray-600 mt-1">{pattern.description}</div>
                  <div className="text-xs text-gray-500 mt-1">Severity: {pattern.severity}</div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Policy Violations */}
      {investigation.policy_violations && investigation.policy_violations.length > 0 && (
        <div className="bg-white shadow-sm rounded-lg overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200">
            <h2 className="text-lg font-medium text-gray-900">
              Policy Violations ({investigation.policy_violations.length})
            </h2>
          </div>
          <div className="px-6 py-4">
            <ul className="space-y-4">
              {investigation.policy_violations.map((violation, index) => (
                <li key={index} className="border-l-4 border-red-400 pl-4 py-2">
                  <div className="font-medium text-gray-900">{violation.violation_type}</div>
                  <div className="text-sm text-gray-600 mt-1">{violation.description}</div>
                  <div className="text-xs text-gray-500 mt-2">
                    <span className="font-medium">Citation:</span> {violation.policy_citation}
                  </div>
                  <div className="text-xs text-gray-500 mt-1">Severity: {violation.severity}</div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Final Report */}
      {investigation.final_report && (
        <div className="bg-white shadow-sm rounded-lg overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200">
            <h2 className="text-lg font-medium text-gray-900">Final Report</h2>
          </div>
          <div className="px-6 py-4 space-y-4">
            {investigation.final_report.recommendations && (
              <div>
                <h3 className="font-medium text-gray-900 mb-2">Recommendations</h3>
                <ul className="list-disc list-inside space-y-1 text-sm text-gray-700">
                  {investigation.final_report.recommendations.map((rec, index) => (
                    <li key={index}>{rec}</li>
                  ))}
                </ul>
              </div>
            )}
            {investigation.final_report.next_steps && (
              <div>
                <h3 className="font-medium text-gray-900 mb-2">Next Steps</h3>
                <ul className="list-disc list-inside space-y-1 text-sm text-gray-700">
                  {investigation.final_report.next_steps.map((step, index) => (
                    <li key={index}>{step}</li>
                  ))}
                </ul>
              </div>
            )}
            {investigation.final_report.conclusion && (
              <div>
                <h3 className="font-medium text-gray-900 mb-2">Conclusion</h3>
                <p className="text-sm text-gray-700">{investigation.final_report.conclusion}</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Error Message */}
      {investigation.error_message && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <h3 className="text-sm font-medium text-red-800 mb-2">Error</h3>
          <p className="text-sm text-red-700">{investigation.error_message}</p>
        </div>
      )}
    </div>
  );
}
