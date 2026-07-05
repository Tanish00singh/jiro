import React, { useState, useEffect } from 'react';
import api from '../api/axios';
import PriorityBadge from './PriorityBadge';
import DuplicateWarning from './DuplicateWarning';

const IssueDetail = ({ issueId, onClose, onRefreshKanban }) => {
  const [issue, setIssue] = useState(null);
  const [comments, setComments] = useState([]);
  const [newComment, setNewComment] = useState('');
  
  // AI summary state
  const [summary, setSummary] = useState('');
  const [summarising, setSummarising] = useState(false);
  const [summaryError, setSummaryError] = useState('');

  // Editing state
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [status, setStatus] = useState('');
  const [priority, setPriority] = useState('');
  const [assigneeId, setAssigneeId] = useState('');
  const [users, setUsers] = useState([]);
  
  // Similar issues state
  const [similarIds, setSimilarIds] = useState([]);
  
  const currentUser = JSON.parse(localStorage.getItem('user') || '{}');

  useEffect(() => {
    fetchIssueDetails();
    fetchUsers();
  }, [issueId]);

  const fetchIssueDetails = async () => {
    try {
      const res = await api.get(`/issues/${issueId}`);
      const data = res.data;
      setIssue(data);
      setTitle(data.title);
      setDescription(data.description || '');
      setStatus(data.status);
      setPriority(data.priority);
      setAssigneeId(data.assignee_id ? data.assignee_id.toString() : '');
      setSummary(''); // Reset summary when shifting tickets
      
      // Fetch comments
      const commentRes = await api.get(`/issues/${issueId}/comments`);
      setComments(commentRes.data);

      // Check for similar issues on demand
      const similarRes = await api.get(`/issues/${issueId}/similar`);
      setSimilarIds(similarRes.data.map(i => i.id));
    } catch (err) {
      console.error(err);
      alert('Failed to fetch issue details.');
    }
  };

  const fetchUsers = async () => {
    try {
      const res = await api.get('/admin/users');
      setUsers(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const handleUpdate = async (field, val) => {
    try {
      const payload = {};
      if (field === 'assignee_id') {
        payload[field] = val ? parseInt(val) : 0; // 0 resets assignee
      } else {
        payload[field] = val;
      }

      await api.patch(`/issues/${issueId}`, payload);
      
      // Refresh local details
      fetchIssueDetails();
      if (onRefreshKanban) onRefreshKanban();
    } catch (err) {
      console.error(err);
      alert('Failed to update issue: ' + (err.response?.data?.detail || err.message));
    }
  };

  const handleSummarise = async () => {
    setSummaryError('');
    setSummary('');
    setSummarising(true);
    try {
      const res = await api.post(`/issues/${issueId}/summarise`);
      setSummary(res.data.summary);
    } catch (err) {
      console.error(err);
      setSummaryError(err.response?.data?.detail || 'Failed to generate AI summary.');
    } finally {
      setSummarising(false);
    }
  };

  const handlePostComment = async (e) => {
    e.preventDefault();
    if (!newComment.trim()) return;

    try {
      await api.post(`/issues/${issueId}/comments`, {
        body: newComment
      });
      setNewComment('');
      
      // Refresh comments list
      const commentRes = await api.get(`/issues/${issueId}/comments`);
      setComments(commentRes.data);
    } catch (err) {
      console.error(err);
      alert('Failed to add comment.');
    }
  };

  const handleDeleteComment = async (commentId) => {
    try {
      await api.delete(`/comments/${commentId}`);
      // Refresh comments
      setComments(comments.filter(c => c.id !== commentId));
    } catch (err) {
      console.error(err);
      alert(err.response?.data?.detail || 'Failed to delete comment.');
    }
  };

  const handleDeleteIssue = async () => {
    if (!window.confirm('Are you sure you want to delete this issue?')) return;

    try {
      await api.delete(`/issues/${issueId}`);
      if (onRefreshKanban) onRefreshKanban();
      onClose();
    } catch (err) {
      console.error(err);
      alert('Failed to delete issue.');
    }
  };

  if (!issue) return null;

  return (
    <div className="fixed inset-0 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4 z-50 overflow-y-auto">
      <div className="w-full max-w-4xl bg-[var(--color-bg-card)] rounded-2xl border border-[var(--color-border-subtle)] shadow-2xl flex flex-col md:flex-row overflow-hidden max-h-[90vh]">
        
        {/* Main Details and Comments Panel */}
        <div className="flex-grow p-6 md:p-8 overflow-y-auto max-h-[60vh] md:max-h-none border-b md:border-b-0 md:border-r border-[var(--color-border-subtle)] md:w-2/3">
          <div className="flex items-center justify-between mb-4">
            <span className="text-xs text-[var(--color-text-dark)] uppercase tracking-wider font-extrabold">
              Issue #{issue.id}
            </span>
            <button
              onClick={handleDeleteIssue}
              className="text-xs font-semibold text-red-500 hover:text-red-400 bg-red-950/20 hover:bg-red-950/40 px-3 py-1 rounded transition-all cursor-pointer"
            >
              Delete
            </button>
          </div>

          {/* Title Editor */}
          <input
            type="text"
            className="w-full bg-transparent text-2xl font-bold border-b border-transparent focus:border-[var(--color-brand-primary)] outline-none pb-1 mb-4 text-[var(--color-text-main)]"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={() => title.trim() !== issue.title && handleUpdate('title', title)}
          />

          {/* Duplicate Banner */}
          <div className="mb-6">
            <DuplicateWarning
              similarIds={similarIds}
              onSelectIssue={fetchIssueDetails}
            />
          </div>

          {/* Description Editor */}
          <div className="mb-8">
            <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">
              Description
            </label>
            <textarea
              className="w-full px-4 py-3 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm h-32"
              placeholder="Provide context and requirements..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              onBlur={() => description !== (issue.description || '') && handleUpdate('description', description)}
            />
          </div>

          {/* AI SUMMARISE CARD */}
          <div className="mb-8 p-5 rounded-xl border border-[var(--color-border-subtle)] bg-violet-950/5 relative overflow-hidden">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center space-x-2">
                <svg className="w-5 h-5 text-[var(--color-brand-primary)]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                </svg>
                <span className="font-bold text-sm text-[var(--color-text-main)]">AI Issue Summariser</span>
              </div>
              <button
                onClick={handleSummarise}
                disabled={summarising}
                className="px-3.5 py-1.5 rounded-lg bg-[var(--color-brand-primary)] text-xs text-white font-semibold hover:opacity-90 transition-all cursor-pointer disabled:opacity-50"
              >
                {summarising ? 'Summarising...' : 'Generate Summary'}
              </button>
            </div>

            {summary && (
              <p className="text-sm text-[var(--color-text-muted)] leading-relaxed bg-black/20 p-3.5 rounded-lg border border-[var(--color-border-subtle)] animate-pulse">
                {summary}
              </p>
            )}

            {summaryError && (
              <p className="text-xs text-red-400 bg-red-950/20 p-2.5 rounded border border-red-500/20">
                {summaryError}
              </p>
            )}

            {!summary && !summarising && !summaryError && (
              <p className="text-xs text-[var(--color-text-dark)]">
                Ask Claude to summarise long descriptions into a clean, 2-sentence breakdown.
              </p>
            )}
          </div>

          {/* COMMENTS THREAD */}
          <div>
            <h4 className="font-bold text-base mb-4 border-b border-[var(--color-border-subtle)] pb-2">
              Comments ({comments.length})
            </h4>

            {/* Comment Form */}
            <form onSubmit={handlePostComment} className="mb-6 flex gap-2">
              <input
                type="text"
                required
                className="flex-grow px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                placeholder="Write a comment..."
                value={newComment}
                onChange={(e) => setNewComment(e.target.value)}
              />
              <button
                type="submit"
                className="px-5 py-2.5 bg-[var(--color-brand-primary)] text-sm font-semibold rounded-lg text-white hover:opacity-90 transition-all cursor-pointer"
              >
                Comment
              </button>
            </form>

            {/* Comments List */}
            <div className="space-y-4">
              {comments.length === 0 ? (
                <p className="text-xs text-[var(--color-text-dark)] py-4">No comments on this issue yet.</p>
              ) : (
                comments.map((c) => (
                  <div key={c.id} className="p-3.5 rounded-lg bg-black/15 border border-[var(--color-border-subtle)] flex justify-between items-start gap-4">
                    <div>
                      <p className="text-xs font-semibold text-[var(--color-brand-primary)] mb-1">
                        User #{c.author_id}
                      </p>
                      <p className="text-sm text-[var(--color-text-main)] leading-relaxed">
                        {c.body}
                      </p>
                      <span className="text-[9px] text-[var(--color-text-dark)] block mt-2">
                        {new Date(c.created_at).toLocaleString()}
                      </span>
                    </div>
                    {c.author_id === currentUser.id && (
                      <button
                        onClick={() => handleDeleteComment(c.id)}
                        className="text-xs text-red-500 hover:text-red-400 opacity-60 hover:opacity-100 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Sidebar Controls Panel */}
        <div className="p-6 md:p-8 bg-black/10 md:w-1/3 flex flex-col justify-between max-h-[30vh] md:max-h-none">
          <div className="space-y-6">
            <h3 className="font-bold text-lg border-b border-[var(--color-border-subtle)] pb-2 mb-2">Properties</h3>
            
            {/* Status Selector */}
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Status</label>
              <select
                className="w-full px-3 py-2 rounded bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] text-sm text-[var(--color-text-main)]"
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value);
                  handleUpdate('status', e.target.value);
                }}
              >
                <option value="TODO">To Do</option>
                <option value="IN_PROGRESS">In Progress</option>
                <option value="IN_REVIEW">In Review</option>
                <option value="DONE">Done</option>
              </select>
            </div>

            {/* Priority Selector */}
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Priority</label>
              <select
                className="w-full px-3 py-2 rounded bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] text-sm text-[var(--color-text-main)] mb-2"
                value={priority}
                onChange={(e) => {
                  setPriority(e.target.value);
                  handleUpdate('priority', e.target.value);
                }}
              >
                <option value="LOW">Low</option>
                <option value="MEDIUM">Medium</option>
                <option value="HIGH">High</option>
                <option value="CRITICAL">Critical</option>
              </select>
              <div className="flex justify-start">
                <PriorityBadge priority={issue.priority} confidence={issue.priority_confidence} />
              </div>
            </div>

            {/* Assignee Selector */}
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Assignee</label>
              <select
                className="w-full px-3 py-2 rounded bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] text-sm text-[var(--color-text-main)]"
                value={assigneeId}
                onChange={(e) => {
                  setAssigneeId(e.target.value);
                  handleUpdate('assignee_id', e.target.value);
                }}
              >
                <option value="">Unassigned</option>
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.full_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="mt-8 pt-4 border-t border-[var(--color-border-subtle)]">
            <button
              onClick={onClose}
              className="w-full py-2.5 rounded-lg border border-[var(--color-border-subtle)] font-bold hover:bg-white/5 transition-all text-sm cursor-pointer text-center"
            >
              Close Ticket
            </button>
          </div>
        </div>

      </div>
    </div>
  );
};

export default IssueDetail;
