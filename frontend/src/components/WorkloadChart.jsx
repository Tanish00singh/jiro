import React, { useState, useEffect } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import api from '../api/axios';

const WorkloadChart = ({ projectId }) => {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (projectId) {
      fetchWorkloadData();
    }
  }, [projectId]);

  const fetchWorkloadData = async () => {
    try {
      setLoading(true);
      const res = await api.get(`/projects/${projectId}/workload`);
      setData(res.data);
    } catch (err) {
      console.error('Failed to fetch workload data:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="h-64 rounded bg-[var(--color-bg-card)] border border-[var(--color-border-subtle)] animate-pulse flex items-center justify-center text-xs text-[var(--color-text-dark)]">Loading Workload Chart...</div>;
  }

  if (data.length === 0) {
    return <div className="h-64 rounded border border-[var(--color-border-subtle)] flex items-center justify-center text-xs text-[var(--color-text-dark)]">No active workload data.</div>;
  }

  return (
    <div className="w-full h-72">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis 
            dataKey="assignee" 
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
          <Bar dataKey="LOW" stackId="a" fill="hsl(150, 70%, 40%)" />
          <Bar dataKey="MEDIUM" stackId="a" fill="hsl(45, 90%, 55%)" />
          <Bar dataKey="HIGH" stackId="a" fill="hsl(20, 90%, 60%)" />
          <Bar dataKey="CRITICAL" stackId="a" fill="hsl(355, 85%, 55%)" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
};

export default WorkloadChart;
