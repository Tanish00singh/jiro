import React from 'react';

const PRIORITY_COLORS = {
  LOW: 'bg-emerald-950/30 text-emerald-400 border-emerald-500/20',
  MEDIUM: 'bg-amber-950/30 text-amber-400 border-amber-500/20',
  HIGH: 'bg-orange-950/30 text-orange-400 border-orange-500/20',
  CRITICAL: 'bg-red-950/30 text-red-400 border-red-500/20'
};

const PriorityBadge = ({ priority, confidence }) => {
  const colorClass = PRIORITY_COLORS[priority] || 'bg-gray-950/30 text-gray-400 border-gray-500/20';
  
  // Format confidence percentage (e.g., 0.945 -> 95%)
  const showConfidence = confidence !== null && confidence !== undefined && confidence < 1.0;
  const confidencePercent = showConfidence ? `${Math.round(confidence * 100)}%` : '';

  return (
    <span className={`px-2 py-0.5 rounded text-[10px] font-bold border flex items-center space-x-1 ${colorClass}`}>
      <span>{priority}</span>
      {showConfidence && (
        <span className="opacity-75 font-medium text-[8px] tracking-tight">
          AI {confidencePercent}
        </span>
      )}
    </span>
  );
};

export default PriorityBadge;
