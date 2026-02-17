import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '../api/client';

export function CreateInvestigation() {
  const navigate = useNavigate();
  const [accountId, setAccountId] = useState('');
  const [transactionIds, setTransactionIds] = useState('');
  const [triggerReason, setTriggerReason] = useState('');

  const createMutation = useMutation({
    mutationFn: apiClient.createInvestigation.bind(apiClient),
    onSuccess: (data) => {
      navigate(`/investigations/${data.investigation_id}`);
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    const txIds = transactionIds
      .split(',')
      .map((id) => id.trim())
      .filter((id) => id.length > 0);

    createMutation.mutate({
      account_id: accountId,
      transaction_ids: txIds,
      trigger_reason: triggerReason,
    });
  };

  return (
    <div className="max-w-2xl">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Create Investigation</h1>
        <p className="mt-1 text-sm text-gray-600">
          Start a new financial investigation for suspicious activity
        </p>
      </div>

      <form onSubmit={handleSubmit} className="bg-white shadow-sm rounded-lg p-6 space-y-6">
        {/* Account ID */}
        <div>
          <label htmlFor="account-id" className="block text-sm font-medium text-gray-700">
            Account ID <span className="text-red-500">*</span>
          </label>
          <input
            type="text"
            id="account-id"
            required
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
            placeholder="ACC0001"
            className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
          />
          <p className="mt-1 text-sm text-gray-500">
            The account ID to investigate
          </p>
        </div>

        {/* Transaction IDs */}
        <div>
          <label htmlFor="transaction-ids" className="block text-sm font-medium text-gray-700">
            Transaction IDs <span className="text-red-500">*</span>
          </label>
          <input
            type="text"
            id="transaction-ids"
            required
            value={transactionIds}
            onChange={(e) => setTransactionIds(e.target.value)}
            placeholder="TX001, TX002, TX003"
            className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
          />
          <p className="mt-1 text-sm text-gray-500">
            Comma-separated list of transaction IDs
          </p>
        </div>

        {/* Trigger Reason */}
        <div>
          <label htmlFor="trigger-reason" className="block text-sm font-medium text-gray-700">
            Trigger Reason <span className="text-red-500">*</span>
          </label>
          <textarea
            id="trigger-reason"
            required
            rows={3}
            value={triggerReason}
            onChange={(e) => setTriggerReason(e.target.value)}
            placeholder="Large transaction spike detected in 24h window exceeding normal baseline by 300%"
            className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm"
          />
          <p className="mt-1 text-sm text-gray-500">
            Why was this investigation triggered?
          </p>
        </div>

        {/* Error Message */}
        {createMutation.isError && (
          <div className="bg-red-50 border border-red-200 rounded-md p-4">
            <p className="text-sm text-red-800">
              Failed to create investigation: {String(createMutation.error)}
            </p>
          </div>
        )}

        {/* Actions */}
        <div className="flex justify-end space-x-3">
          <button
            type="button"
            onClick={() => navigate('/investigations')}
            className="px-4 py-2 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={createMutation.isPending}
            className="inline-flex justify-center px-4 py-2 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {createMutation.isPending ? 'Creating...' : 'Create Investigation'}
          </button>
        </div>
      </form>
    </div>
  );
}
