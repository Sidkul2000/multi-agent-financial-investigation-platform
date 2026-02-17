import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useParams, Link } from 'react-router-dom';
import { format } from 'date-fns';
import { apiClient } from '../api/client';
import { StatusBadge } from './StatusBadge';
import { RiskBadge } from './RiskBadge';
import { AgentWorkflowViewer } from './AgentWorkflowViewer';
import { ComplianceActionPanel } from './ComplianceActionPanel';

// ── Guardrail Checks Panel ────────────────────────────────────────────────────
function GuardrailChecksPanel({
  checks, passed, confidence, evidenceQuality,
}: {
  checks: Array<{ check_name: string; passed: boolean; severity: string; message: string; details?: any }>;
  passed: boolean;
  confidence?: number;
  evidenceQuality?: string;
}) {
  const [open, setOpen] = useState(true);
  const failCount = checks.filter(c => !c.passed).length;

  return (
    <div className="bg-white shadow-sm rounded-lg overflow-hidden">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full px-6 py-4 flex items-center justify-between hover:bg-gray-50 transition-colors"
      >
        <div className="flex items-center gap-2">
          <h2 className="text-lg font-medium text-gray-900">Security & Guardrail Checks</h2>
          <span className={`px-2 py-0.5 text-xs font-semibold rounded-full border uppercase ${
            passed ? 'bg-green-100 text-green-700 border-green-200' : 'bg-red-100 text-red-700 border-red-200'
          }`}>
            {passed ? 'PASSED' : `${failCount} FAILED`}
          </span>
        </div>
        <span className="text-gray-400 text-sm">{open ? '▲' : '▼'}</span>
      </button>
      {open && (
        <div className="px-6 pb-5 border-t border-gray-100">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-3">
            {checks.map((check, i) => (
              <div
                key={i}
                className={`flex items-start gap-3 rounded-lg px-4 py-3 border ${
                  check.passed ? 'bg-green-50 border-green-100' : 'bg-red-50 border-red-100'
                }`}
              >
                <span className="text-lg flex-shrink-0 mt-0.5">{check.passed ? '✅' : '❌'}</span>
                <div className="min-w-0">
                  <div className={`text-sm font-semibold ${check.passed ? 'text-green-800' : 'text-red-800'}`}>
                    {check.check_name}
                  </div>
                  <div className={`text-xs mt-0.5 ${check.passed ? 'text-green-700' : 'text-red-700'}`}>
                    {check.message}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <p className="text-xs text-gray-400 mt-3 italic">
            6 automated safety checks run by the Guardrail Agent before report generation.
            Validates evidence backing, confidence thresholds, citation presence,
            speculative language, cross-agent consistency, and risk calculation validity.
          </p>
        </div>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────

const SEVERITY_STYLES: Record<string, string> = {
  critical: 'bg-red-100 text-red-700 border-red-200',
  high:     'bg-orange-100 text-orange-700 border-orange-200',
  medium:   'bg-yellow-100 text-yellow-700 border-yellow-200',
  low:      'bg-green-100 text-green-700 border-green-200',
};

// Normalize severity which may arrive as a string OR a number (0.0–1.0)
function normalizeSeverity(raw: string | number | undefined): string {
  if (raw === undefined || raw === null) return 'low';
  if (typeof raw === 'number') {
    if (raw >= 0.9) return 'critical';
    if (raw >= 0.7) return 'high';
    if (raw >= 0.4) return 'medium';
    return 'low';
  }
  return String(raw).toLowerCase();
}

export function InvestigationDetail() {
  const { id } = useParams<{ id: string }>();
  const [patternsOpen, setPatternsOpen] = useState(false);
  const [violationsOpen, setViolationsOpen] = useState(false);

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

      {/* Execution Metrics Bar */}
      {investigation.status === 'completed' && (
        <div className="bg-white shadow-sm rounded-lg px-6 py-4">
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">Execution Metrics</h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            {/* Duration */}
            <div className="text-center">
              <div className="text-2xl font-bold text-gray-900">
                {investigation.completed_at && investigation.created_at
                  ? (() => {
                      const ms = new Date(investigation.completed_at).getTime() - new Date(investigation.created_at).getTime();
                      return ms >= 60000 ? `${(ms / 60000).toFixed(1)}m` : `${(ms / 1000).toFixed(1)}s`;
                    })()
                  : '—'}
              </div>
              <div className="text-xs text-gray-500 mt-0.5">Duration</div>
            </div>
            {/* Investigation type */}
            <div className="text-center">
              <div className="text-2xl font-bold text-gray-900 uppercase">
                {(investigation.investigation_type || '—').toUpperCase()}
              </div>
              <div className="text-xs text-gray-500 mt-0.5">Type</div>
            </div>
            {/* Confidence */}
            <div className="text-center">
              <div className={`text-2xl font-bold ${
                (investigation.confidence_score ?? 0) >= 0.8 ? 'text-green-600' :
                (investigation.confidence_score ?? 0) >= 0.6 ? 'text-yellow-600' : 'text-red-600'
              }`}>
                {investigation.confidence_score != null
                  ? `${(investigation.confidence_score * 100).toFixed(0)}%`
                  : '—'}
              </div>
              <div className="text-xs text-gray-500 mt-0.5">Confidence</div>
            </div>
            {/* Evidence quality */}
            <div className="text-center">
              <div className={`text-2xl font-bold ${
                investigation.evidence_quality === 'strong' ? 'text-green-600' :
                investigation.evidence_quality === 'moderate' ? 'text-yellow-600' : 'text-red-600'
              }`}>
                {investigation.evidence_quality
                  ? investigation.evidence_quality.charAt(0).toUpperCase() + investigation.evidence_quality.slice(1)
                  : '—'}
              </div>
              <div className="text-xs text-gray-500 mt-0.5">Evidence</div>
            </div>
          </div>
        </div>
      )}

      {/* Agent Workflow Viewer */}
      <AgentWorkflowViewer
        agentHistory={investigation.agent_history || []}
        llmCalls={investigation.llm_calls || []}
        toolCalls={investigation.tool_calls || []}
        ragRetrievals={investigation.rag_retrievals || []}
        status={investigation.status}
      />

      {/* Security & Guardrail Checks */}
      {investigation.guardrail_checks && investigation.guardrail_checks.length > 0 && (
        <GuardrailChecksPanel
          checks={investigation.guardrail_checks}
          passed={investigation.guardrail_passed ?? false}
          confidence={investigation.confidence_score}
          evidenceQuality={investigation.evidence_quality}
        />
      )}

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
          <button
            onClick={() => setPatternsOpen(o => !o)}
            className="w-full px-6 py-4 flex items-center justify-between hover:bg-gray-50 transition-colors"
          >
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-medium text-gray-900">Suspicious Patterns</h2>
              <span className="text-sm font-normal text-gray-500">
                ({investigation.suspicious_patterns.length})
              </span>
              {/* highest severity badge */}
              {(() => {
                const worst = investigation.suspicious_patterns.reduce((acc, p) => {
                  const s = normalizeSeverity(p.severity as any);
                  const rank: Record<string, number> = { critical: 3, high: 2, medium: 1, low: 0 };
                  return (rank[s] ?? 0) > (rank[acc] ?? 0) ? s : acc;
                }, 'low');
                return (
                  <span className={`px-2 py-0.5 text-xs font-semibold rounded-full border uppercase ${SEVERITY_STYLES[worst] ?? SEVERITY_STYLES.low}`}>
                    {worst}
                  </span>
                );
              })()}
            </div>
            <span className="text-gray-400 text-sm">{patternsOpen ? '▲' : '▼'}</span>
          </button>
          {patternsOpen && (
            <div className="px-6 pb-4 border-t border-gray-100">
              <ul className="space-y-2 mt-3">
                {investigation.suspicious_patterns.map((pattern, index) => {
                  const sev = normalizeSeverity(pattern.severity as any);
                  const sevStyle = SEVERITY_STYLES[sev] ?? SEVERITY_STYLES.low;
                  return (
                    <li key={index} className="flex items-start gap-3 border border-gray-100 rounded-lg px-4 py-3">
                      <span className={`mt-0.5 px-2 py-0.5 text-xs font-semibold rounded-full border uppercase ${sevStyle} flex-shrink-0`}>
                        {sev}
                      </span>
                      <div>
                        <div className="text-sm font-semibold text-gray-800">
                          {(pattern.pattern_type ?? '').replace(/_/g, ' ')}
                        </div>
                        <div className="text-sm text-gray-600 mt-0.5">{pattern.description}</div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Policy Violations */}
      {investigation.policy_violations && investigation.policy_violations.length > 0 && (
        <div className="bg-white shadow-sm rounded-lg overflow-hidden">
          <button
            onClick={() => setViolationsOpen(o => !o)}
            className="w-full px-6 py-4 flex items-center justify-between hover:bg-gray-50 transition-colors"
          >
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-medium text-gray-900">Policy Violations</h2>
              <span className="text-sm font-normal text-gray-500">
                ({investigation.policy_violations.length})
              </span>
              {(() => {
                const worst = investigation.policy_violations.reduce((acc, v) => {
                  const s = normalizeSeverity(v.severity as any);
                  const rank: Record<string, number> = { critical: 3, high: 2, medium: 1, low: 0 };
                  return (rank[s] ?? 0) > (rank[acc] ?? 0) ? s : acc;
                }, 'low');
                return (
                  <span className={`px-2 py-0.5 text-xs font-semibold rounded-full border uppercase ${SEVERITY_STYLES[worst] ?? SEVERITY_STYLES.low}`}>
                    {worst}
                  </span>
                );
              })()}
            </div>
            <span className="text-gray-400 text-sm">{violationsOpen ? '▲' : '▼'}</span>
          </button>
          {violationsOpen && (
            <div className="px-6 pb-4 border-t border-gray-100">
              <ul className="space-y-2 mt-3">
                {investigation.policy_violations.map((violation, index) => {
                  const sev = normalizeSeverity(violation.severity as any);
                  const sevStyle = SEVERITY_STYLES[sev] ?? SEVERITY_STYLES.low;
                  return (
                    <li key={index} className="border border-gray-100 rounded-lg px-4 py-3 space-y-1.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className={`px-2 py-0.5 text-xs font-semibold rounded-full border uppercase ${sevStyle}`}>
                          {sev}
                        </span>
                        <span className="text-sm font-semibold text-gray-800">{violation.violation_type}</span>
                      </div>
                      {violation.description && (
                        <p className="text-sm text-gray-600">{violation.description}</p>
                      )}
                      {violation.policy_citation && (
                        <p className="text-xs text-gray-400 italic">
                          <span className="font-medium text-gray-500 not-italic">Citation: </span>
                          {violation.policy_citation}
                        </p>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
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

      {/* Compliance Action Panel — shown only when investigation is completed */}
      {investigation.status === 'completed' && (
        <ComplianceActionPanel
          investigationId={investigation.investigation_id}
          existingAction={(investigation as any).compliance_action ?? null}
        />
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
