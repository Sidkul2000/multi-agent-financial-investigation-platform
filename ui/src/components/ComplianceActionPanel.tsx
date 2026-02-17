import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient, ComplianceActionRequest } from '../api/client';
import { format } from 'date-fns';

interface ComplianceActionPanelProps {
  investigationId: string;
  existingAction?: {
    action_type: string;
    notes: string;
    officer_name: string;
    recorded_at: string;
  } | null;
}

const ACTIONS: Array<{
  id: ComplianceActionRequest['action_type'];
  label: string;
  icon: string;
  color: string;
  selectedColor: string;
  description: string;
}> = [
  {
    id: 'file_sar',
    label: 'File SAR',
    icon: '📋',
    color: 'bg-orange-50 border-orange-200 text-orange-700 hover:bg-orange-100',
    selectedColor: 'bg-orange-500 border-orange-500 text-white',
    description: 'Submit a Suspicious Activity Report to FinCEN',
  },
  {
    id: 'freeze_account',
    label: 'Freeze Account',
    icon: '🔒',
    color: 'bg-red-50 border-red-200 text-red-700 hover:bg-red-100',
    selectedColor: 'bg-red-500 border-red-500 text-white',
    description: 'Immediately restrict all account activity',
  },
  {
    id: 'close_no_action',
    label: 'Close — No Action',
    icon: '✓',
    color: 'bg-green-50 border-green-200 text-green-700 hover:bg-green-100',
    selectedColor: 'bg-green-500 border-green-500 text-white',
    description: 'Close investigation, no compliance action required',
  },
  {
    id: 'escalate',
    label: 'Escalate',
    icon: '⬆',
    color: 'bg-purple-50 border-purple-200 text-purple-700 hover:bg-purple-100',
    selectedColor: 'bg-purple-500 border-purple-500 text-white',
    description: 'Escalate to senior compliance officer or BSA team',
  },
  {
    id: 'request_info',
    label: 'Request Info',
    icon: 'ℹ',
    color: 'bg-blue-50 border-blue-200 text-blue-700 hover:bg-blue-100',
    selectedColor: 'bg-blue-500 border-blue-500 text-white',
    description: 'Request additional documentation from account holder',
  },
];

const ACTION_LABELS: Record<string, string> = {
  file_sar: 'Filed SAR',
  freeze_account: 'Account Frozen',
  close_no_action: 'Closed — No Action',
  escalate: 'Escalated',
  request_info: 'Info Requested',
};

export function ComplianceActionPanel({ investigationId, existingAction }: ComplianceActionPanelProps) {
  const [selectedAction, setSelectedAction] = useState<ComplianceActionRequest['action_type'] | null>(null);
  const [notes, setNotes] = useState('');
  const [officerName, setOfficerName] = useState('');
  const [formError, setFormError] = useState('');

  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: (req: ComplianceActionRequest) =>
      apiClient.recordComplianceAction(investigationId, req),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['investigation', investigationId] });
      setFormError('');
    },
    onError: (err: any) => {
      setFormError(err?.response?.data?.detail || 'Failed to record action. Please try again.');
    },
  });

  // If an action was already recorded, show the result
  if (existingAction) {
    const actionMeta = ACTIONS.find(a => a.id === existingAction.action_type);
    return (
      <div className="bg-white shadow-sm rounded-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">Compliance Decision</h2>
        </div>
        <div className="px-6 py-5">
          <div className="flex items-start space-x-4 p-4 bg-green-50 border border-green-200 rounded-lg">
            <div className="text-2xl">{actionMeta?.icon ?? '✓'}</div>
            <div className="flex-1">
              <div className="flex items-center gap-3">
                <span className="text-sm font-semibold text-green-800">
                  {ACTION_LABELS[existingAction.action_type] ?? existingAction.action_type}
                </span>
                <span className="text-xs text-green-600">
                  {format(new Date(existingAction.recorded_at), 'MMM d, yyyy HH:mm')}
                  {existingAction.officer_name && ` · ${existingAction.officer_name}`}
                </span>
              </div>
              {existingAction.notes && (
                <p className="text-sm text-green-700 mt-1">{existingAction.notes}</p>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  const handleSubmit = () => {
    if (!selectedAction) {
      setFormError('Please select a compliance action.');
      return;
    }
    if (!officerName.trim()) {
      setFormError('Officer name is required.');
      return;
    }
    setFormError('');
    mutation.mutate({
      action_type: selectedAction,
      notes: notes.trim(),
      officer_name: officerName.trim(),
    });
  };

  return (
    <div className="bg-white shadow-sm rounded-lg overflow-hidden">
      <div className="px-6 py-4 border-b border-gray-200">
        <h2 className="text-lg font-medium text-gray-900">Compliance Decision</h2>
        <p className="text-sm text-gray-500 mt-0.5">Select an action and record your compliance decision.</p>
      </div>
      <div className="px-6 py-5 space-y-5">
        {/* Action buttons */}
        <div>
          <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Action</p>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {ACTIONS.map((action) => {
              const isSelected = selectedAction === action.id;
              return (
                <button
                  key={action.id}
                  onClick={() => { setSelectedAction(action.id); setFormError(''); }}
                  disabled={mutation.isPending}
                  title={action.description}
                  className={`flex items-center space-x-2 px-3 py-2.5 rounded-lg border text-sm font-medium transition-all ${
                    isSelected ? action.selectedColor : action.color
                  } disabled:opacity-50`}
                >
                  <span>{action.icon}</span>
                  <span>{action.label}</span>
                </button>
              );
            })}
          </div>
          {selectedAction && (
            <p className="text-xs text-gray-500 mt-2 italic">
              {ACTIONS.find(a => a.id === selectedAction)?.description}
            </p>
          )}
        </div>

        {/* Officer name + notes */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">
              Officer Name <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              value={officerName}
              onChange={(e) => setOfficerName(e.target.value)}
              placeholder="e.g. J. Smith"
              disabled={mutation.isPending}
              className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:border-transparent disabled:bg-gray-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">
              Notes
            </label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional notes or justification"
              disabled={mutation.isPending}
              className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:border-transparent disabled:bg-gray-50"
            />
          </div>
        </div>

        {/* Error */}
        {formError && (
          <p className="text-sm text-red-600">{formError}</p>
        )}

        {/* Submit */}
        <div className="flex items-center justify-between">
          <button
            onClick={handleSubmit}
            disabled={mutation.isPending || !selectedAction}
            className="px-5 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-300 text-white text-sm font-medium rounded-md transition-colors"
          >
            {mutation.isPending ? 'Recording…' : 'Record Decision'}
          </button>
          {mutation.isError && !formError && (
            <span className="text-sm text-red-600">Failed — please retry</span>
          )}
        </div>
      </div>
    </div>
  );
}
