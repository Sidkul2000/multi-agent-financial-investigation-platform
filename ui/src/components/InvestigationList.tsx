import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { format } from 'date-fns';
import { apiClient, Investigation } from '../api/client';
import { StatusBadge } from './StatusBadge';
import { RiskBadge } from './RiskBadge';

export function InvestigationList() {
  // Fetch investigations
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['investigations'],
    queryFn: () => apiClient.listInvestigations({ page: 1, page_size: 50 }),
    refetchInterval: 5000, // Refetch every 5 seconds
  });

  if (isLoading) {
    return (
      <div className="flex flex-col justify-center items-center h-96">
        <div className="spinner h-16 w-16 mb-4"></div>
        <p className="text-gray-500 font-medium">Loading investigations...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card bg-red-50 border-red-200">
        <div className="flex items-start">
          <div className="flex-shrink-0">
            <span className="text-3xl">⚠️</span>
          </div>
          <div className="ml-3 flex-1">
            <h3 className="text-sm font-medium text-red-800">Error Loading Investigations</h3>
            <p className="mt-2 text-sm text-red-700">{String(error)}</p>
            <button
              onClick={() => refetch()}
              className="mt-3 btn-primary bg-red-600 hover:bg-red-700 focus:ring-red-500"
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  const investigations = data?.investigations || [];

  return (
    <div className="animate-slide-in">
      {/* Header with Stats */}
      <div className="mb-8">
        <div className="flex justify-between items-center mb-4">
          <div>
            <h1 className="text-3xl font-bold bg-gradient-to-r from-gray-900 to-gray-600 bg-clip-text text-transparent">
              Investigations
            </h1>
            <p className="mt-2 text-sm text-gray-600">
              Monitor and analyze financial investigations in real-time
            </p>
          </div>
          <div className="card bg-gradient-to-br from-indigo-50 to-purple-50 border-indigo-200">
            <div className="text-center">
              <div className="text-3xl font-bold text-indigo-600">{data?.total || 0}</div>
              <div className="text-xs text-gray-600 font-medium mt-1">Total</div>
            </div>
          </div>
        </div>
      </div>

      {/* Investigations Table or Empty State */}
      {investigations.length === 0 ? (
        <div className="card text-center py-16">
          <div className="mx-auto w-24 h-24 bg-gradient-to-br from-indigo-50 to-purple-50 rounded-full flex items-center justify-center mb-6">
            <span className="text-5xl">🔍</span>
          </div>
          <h3 className="text-xl font-semibold text-gray-900 mb-2">No Investigations Yet</h3>
          <p className="text-gray-600 mb-6 max-w-md mx-auto">
            Start your first investigation to analyze suspicious financial activities and detect fraud patterns.
          </p>
          <Link
            to="/investigations/new"
            className="btn-primary inline-flex items-center space-x-2"
          >
            <span>+</span>
            <span>Create Your First Investigation</span>
          </Link>
        </div>
      ) : (
        <div className="table-container">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="table-header">
              <tr>
                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  Investigation
                </th>
                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  Account
                </th>
                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  Risk
                </th>
                <th className="px-6 py-4 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  Created
                </th>
                <th className="px-6 py-4 text-right text-xs font-semibold text-gray-600 uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {investigations.map((investigation) => (
                <InvestigationRow key={investigation.investigation_id} investigation={investigation} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function InvestigationRow({ investigation }: { investigation: Investigation }) {
  return (
    <tr className="table-row">
      <td className="px-6 py-4 whitespace-nowrap">
        <Link
          to={`/investigations/${investigation.investigation_id}`}
          className="text-sm font-semibold text-indigo-600 hover:text-indigo-900 transition-colors"
        >
          {investigation.investigation_id}
        </Link>
      </td>
      <td className="px-6 py-4 whitespace-nowrap">
        <div>
          <div className="text-sm font-medium text-gray-900">{investigation.account_id}</div>
          <div className="text-xs text-gray-500">
            {investigation.transaction_ids.length} transaction{investigation.transaction_ids.length !== 1 ? 's' : ''}
          </div>
        </div>
      </td>
      <td className="px-6 py-4 whitespace-nowrap">
        <StatusBadge status={investigation.status} />
      </td>
      <td className="px-6 py-4 whitespace-nowrap">
        {investigation.risk_level ? (
          <RiskBadge level={investigation.risk_level} score={investigation.risk_score} />
        ) : (
          <span className="text-sm text-gray-400">Pending</span>
        )}
      </td>
      <td className="px-6 py-4 whitespace-nowrap">
        <div className="text-sm text-gray-900">
          {format(new Date(investigation.created_at), 'MMM d, yyyy')}
        </div>
        <div className="text-xs text-gray-500">
          {format(new Date(investigation.created_at), 'HH:mm:ss')}
        </div>
      </td>
      <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
        <Link
          to={`/investigations/${investigation.investigation_id}`}
          className="inline-flex items-center px-3 py-1.5 rounded-lg text-indigo-600 hover:bg-indigo-50 transition-colors"
        >
          View Details →
        </Link>
      </td>
    </tr>
  );
}
