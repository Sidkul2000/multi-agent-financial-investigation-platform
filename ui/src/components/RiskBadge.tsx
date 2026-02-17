interface RiskBadgeProps {
  level: string;
  score?: number;
}

export function RiskBadge({ level, score }: RiskBadgeProps) {
  const styles = {
    low: 'bg-green-100 text-green-800 border-green-200',
    medium: 'bg-yellow-100 text-yellow-800 border-yellow-200',
    high: 'bg-orange-100 text-orange-800 border-orange-200',
    critical: 'bg-red-100 text-red-800 border-red-200',
  };

  const style = styles[level.toLowerCase() as keyof typeof styles] || 'bg-gray-100 text-gray-800 border-gray-200';

  return (
    <div className="flex items-center space-x-2">
      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${style}`}>
        {level.toUpperCase()}
      </span>
      {score !== undefined && (
        <span className="text-xs text-gray-500">
          {(score * 100).toFixed(0)}%
        </span>
      )}
    </div>
  );
}
