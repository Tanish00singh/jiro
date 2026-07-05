import React, { useState, useEffect } from 'react';
import api from '../api/axios';

const DuplicateWarning = ({ similarIds, onSelectIssue }) => {
  const [similarIssues, setSimilarIssues] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (similarIds && similarIds.length > 0) {
      fetchSimilarTitles();
    } else {
      setSimilarIssues([]);
    }
  }, [similarIds]);

  const fetchSimilarTitles = async () => {
    try {
      setLoading(true);
      // Fetch details for each similar issue ID
      const promises = similarIds.map(async (id) => {
        try {
          const res = await api.get(`/issues/${id}`);
          return res.data;
        } catch {
          return { id, title: `Issue #${id}` };
        }
      });
      const data = await Promise.all(promises);
      setSimilarIssues(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  if (!similarIds || similarIds.length === 0) return null;

  return (
    <div className="p-4 bg-amber-950/40 border border-amber-500/20 text-amber-400 rounded-lg text-sm flex flex-col md:flex-row md:items-center justify-between gap-3">
      <div className="flex items-start space-x-2">
        <svg className="w-5 h-5 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
        </svg>
        <div>
          <span className="font-bold">Potential Duplicate Detected!</span> This ticket resembles the following active issues:
          <div className="flex flex-wrap gap-2 mt-2">
            {similarIssues.map((issue) => (
              <button
                key={issue.id}
                type="button"
                onClick={() => onSelectIssue(issue.id)}
                className="px-2.5 py-1 rounded bg-amber-500/10 hover:bg-amber-500/20 text-xs font-semibold underline decoration-dotted cursor-pointer"
              >
                #{issue.id}: {issue.title}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default DuplicateWarning;
