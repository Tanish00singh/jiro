import React, { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import api from '../api/axios';

const BurndownChart = ({ sprintId }) => {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (sprintId) {
      fetchBurndownData();
    }
  }, [sprintId]);

  const fetchBurndownData = async () => {
    try {
      setLoading(true);
      const res = await api.get(`/sprints/${sprintId}/burndown`);
      
      // Map keys to pretty labels
      const formatted = res.data.map(day => ({
        name: new Date(day.date).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }),
        'Open Issues': day.open_issues,
        'Closed Issues': day.closed_issues
      }));
      
      setData(formatted);
    } catch (err) {
      console.error('Failed to fetch burndown data:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="h-64 rounded bg-[var(--color-bg-card)] border border-[var(--color-border-subtle)] animate-pulse flex items-center justify-center text-xs text-[var(--color-text-dark)]">Loading Burndown Chart...</div>;
  }

  if (data.length === 0) {
    return <div className="h-64 rounded border border-[var(--color-border-subtle)] flex items-center justify-center text-xs text-[var(--color-text-dark)]">No Burndown data available.</div>;
  }

  return (
    <div className="w-full h-72">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={data}
          margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis 
            dataKey="name" 
            stroke="rgba(255,255,255,0.4)" 
            tick={{ fill: 'rgba(255,255,255,0.6)', fontSize: 10 }}
          />
          <YAxis 
            stroke="rgba(255,255,255,0.4)" 
            tick={{ fill: 'rgba(255,255,255,0.6)', fontSize: 10 }}
            allowDecimals={false}
          />
          <Tooltip 
            contentStyle={{ 
              backgroundColor: '#1b1b2b', 
              borderColor: 'rgba(255,255,255,0.1)',
              borderRadius: '8px',
              color: '#fff' 
            }}
          />
          <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '10px' }} />
          <Line 
            type="monotone" 
            dataKey="Open Issues" 
            stroke="hsl(260, 95%, 68%)" 
            strokeWidth={3}
            activeDot={{ r: 8 }} 
          />
          <Line 
            type="monotone" 
            dataKey="Closed Issues" 
            stroke="hsl(150, 80%, 45%)" 
            strokeWidth={2}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};

export default BurndownChart;
