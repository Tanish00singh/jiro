import React, { useState, useEffect, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import api from '../api/axios';
import Kanban from '../components/Kanban';
import IssueDetail from '../components/IssueDetail';
import BurndownChart from '../components/BurndownChart';
import WorkloadChart from '../components/WorkloadChart';

const ProjectDetail = () => {
  const { id } = useParams();
  const [project, setProject] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  
  // Sprint state
  const [sprints, setSprints] = useState([]);
  const [selectedSprintId, setSelectedSprintId] = useState('');
  const [sprintProgress, setSprintProgress] = useState(null);
  const [showSprintModal, setShowSprintModal] = useState(false);
  const [sprintName, setSprintName] = useState('');
  const [sprintStart, setSprintStart] = useState('');
  const [sprintEnd, setSprintEnd] = useState('');

  // Ticket creation modal state
  const [showIssueModal, setShowIssueModal] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [newAssigneeId, setNewAssigneeId] = useState('');
  const [users, setUsers] = useState([]);

  // Webhook modal state
  const [showWebhookModal, setShowWebhookModal] = useState(false);
  const [webhookUrl, setWebhookUrl] = useState('');
  const [webhookEvent, setWebhookEvent] = useState('issue.done');

  // Currently selected ticket
  const [selectedIssueId, setSelectedIssueId] = useState(null);

  // Ref to trigger refetches in Kanban component
  const triggerKanbanRefresh = useRef(null);

  useEffect(() => {
    fetchProjectDetail();
    fetchProjectSprints();
    fetchUsers();
  }, [id]);

  const fetchProjectDetail = async () => {
    try {
      setLoading(true);
      const res = await api.get(`/projects/${id}`);
      setProject(res.data);
    } catch (err) {
      console.error(err);
      setError('Project not found or access denied.');
    } finally {
      setLoading(false);
    }
  };

  const fetchProjectSprints = async () => {
    try {
      const res = await api.get(`/projects/${id}/sprints`);
      setSprints(res.data);
      if (res.data.length > 0) {
        setSelectedSprintId(res.data[0].id.toString());
      }
    } catch (err) {
      console.error('Failed to fetch sprints:', err);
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

  // Helper to fetch sprint statistics
  const fetchSprintStats = async (sprintId) => {
    if (!sprintId) {
      setSprintProgress(null);
      return;
    }
    try {
      const res = await api.get(`/sprints/${sprintId}/progress`);
      setSprintProgress(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    if (selectedSprintId) {
      fetchSprintStats(selectedSprintId);
    }
  }, [selectedSprintId]);

  const handleCreateSprint = async (e) => {
    e.preventDefault();
    if (!sprintName.trim()) return;

    try {
      const res = await api.post(`/projects/${id}/sprints`, {
        name: sprintName,
        start_date: new Date(sprintStart).toISOString(),
        end_date: new Date(sprintEnd).toISOString()
      });
      setShowSprintModal(false);
      setSprintName('');
      setSprintStart('');
      setSprintEnd('');
      
      // Reload sprints
      const detailRes = await api.get(`/projects/${id}`);
      // Assuming details list or we refresh
      window.location.reload();
    } catch (err) {
      console.error(err);
      alert('Failed to create sprint.');
    }
  };

  const handleCreateIssue = async (e) => {
    e.preventDefault();
    if (!newTitle.trim()) return;

    try {
      await api.post(`/projects/${id}/issues`, {
        title: newTitle,
        description: newDesc,
        assignee_id: newAssigneeId ? parseInt(newAssigneeId) : null,
        status: 'TODO'
      });
      setShowIssueModal(false);
      setNewTitle('');
      setNewDesc('');
      setNewAssigneeId('');

      // Refresh Kanban
      if (triggerKanbanRefresh.current) {
        triggerKanbanRefresh.current();
      }
    } catch (err) {
      console.error(err);
      alert('Failed to create ticket: ' + (err.response?.data?.detail || err.message));
    }
  };

  const handleRegisterWebhook = async (e) => {
    e.preventDefault();
    if (!webhookUrl.trim()) return;

    try {
      await api.post(`/projects/${id}/webhooks`, {
        url: webhookUrl,
        event_type: webhookEvent
      });
      setShowWebhookModal(false);
      setWebhookUrl('');
      alert('Webhook registered successfully!');
    } catch (err) {
      console.error(err);
      alert('Failed to register webhook.');
    }
  };

  const handleCSVExport = () => {
    // Redirect browser to download CSV
    const token = localStorage.getItem('token');
    window.open(`http://localhost:8000/api/v1/projects/${id}/export.csv?token=${token}`, '_blank');
  };

  if (loading) {
    return <div className="min-h-screen bg-[var(--color-bg-main)] flex items-center justify-center text-[var(--color-text-muted)]">Loading Project Details...</div>;
  }

  if (error || !project) {
    return (
      <div className="min-h-screen bg-[var(--color-bg-main)] flex flex-col items-center justify-center px-4">
        <p className="text-red-400 font-bold mb-4">{error || 'Access Denied'}</p>
        <Link to="/projects" className="px-5 py-2 rounded bg-[var(--color-brand-primary)] text-white text-sm font-semibold">
          Back to Dashboard
        </Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--color-bg-main)]">
      {/* Top Navbar */}
      <nav className="glass-panel border-b border-[var(--color-border-subtle)] px-6 py-4 flex items-center justify-between sticky top-0 z-40">
        <div className="flex items-center space-x-3">
          <Link to="/projects" className="text-sm font-bold text-[var(--color-brand-primary)] hover:underline flex items-center space-x-1">
            <span>← Dashboard</span>
          </Link>
          <span className="text-gray-600">/</span>
          <span className="text-sm font-semibold">{project.name}</span>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={() => setShowWebhookModal(true)}
            className="px-3.5 py-1.5 text-xs font-semibold bg-[var(--color-bg-card)] border border-[var(--color-border-subtle)] rounded hover:border-[var(--color-brand-primary)]/50 transition-all cursor-pointer"
          >
            Webhooks
          </button>
          <button
            onClick={handleCSVExport}
            className="px-3.5 py-1.5 text-xs font-semibold bg-[var(--color-bg-card)] border border-[var(--color-border-subtle)] rounded hover:border-[var(--color-brand-primary)]/50 transition-all cursor-pointer"
          >
            Export CSV
          </button>
        </div>
      </nav>

      {/* Main Container */}
      <main className="max-w-7xl mx-auto px-6 py-10">
        
        {/* Title Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
          <div>
            <h1 className="text-4xl font-extrabold tracking-tight">{project.name}</h1>
            <p className="text-sm text-[var(--color-text-muted)] mt-1">{project.description}</p>
          </div>
          <button
            onClick={() => setShowIssueModal(true)}
            className="px-5 py-3 rounded-lg bg-gradient-to-r from-[var(--color-brand-primary)] to-[var(--color-brand-secondary)] hover:opacity-95 font-semibold text-white glow-btn shadow-md transition-all cursor-pointer"
          >
            + Create Ticket
          </button>
        </div>

        {/* Dashboard Analytics Section */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-10">
          
          {/* Burndown Chart Card */}
          <div className="glass-panel p-6 rounded-xl border border-[var(--color-border-subtle)]">
            <div className="flex items-center justify-between mb-6">
              <h3 className="font-bold text-lg">Burndown Chart</h3>
              <div className="flex items-center space-x-3">
                {/* Sprint select dropdown */}
                <select
                  value={selectedSprintId}
                  onChange={(e) => setSelectedSprintId(e.target.value)}
                  className="px-3 py-1 rounded bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] text-xs text-[var(--color-text-main)]"
                >
                  <option value="">Select Sprint</option>
                  {sprints.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.status})
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => setShowSprintModal(true)}
                  className="px-2.5 py-1 text-[10px] font-bold bg-[var(--color-brand-primary-glow)] text-[var(--color-brand-primary)] rounded hover:opacity-90"
                >
                  + Sprint
                </button>
              </div>
            </div>

            {selectedSprintId ? (
              <div>
                {sprintProgress && (
                  <div className="mb-4 bg-black/20 p-3 rounded border border-[var(--color-border-subtle)] text-xs flex justify-between">
                    <span>Total Issues: {sprintProgress.total}</span>
                    <span>Completed: {sprintProgress.done}</span>
                    <span className="font-bold text-[var(--color-brand-primary)]">Progress: {Math.round(sprintProgress.percentage)}%</span>
                  </div>
                )}
                <BurndownChart sprintId={parseInt(selectedSprintId)} />
              </div>
            ) : (
              <div className="h-64 flex items-center justify-center border border-[var(--color-border-subtle)]/40 border-dashed rounded text-xs text-[var(--color-text-dark)]">
                Select a sprint to view burndown statistics
              </div>
            )}
          </div>

          {/* Workload Card */}
          <div className="glass-panel p-6 rounded-xl border border-[var(--color-border-subtle)]">
            <h3 className="font-bold text-lg mb-6">Assignee Workload</h3>
            <WorkloadChart projectId={project.id} />
          </div>
        </div>

        {/* Kanban Board Heading */}
        <h2 className="text-2xl font-bold tracking-tight mb-4 border-b border-[var(--color-border-subtle)] pb-2 flex items-center space-x-2">
          <span>Active Kanban Board</span>
        </h2>

        {/* KANBAN BOARD */}
        <Kanban
          projectId={project.id}
          onSelectIssue={setSelectedIssueId}
          triggerRefreshRef={triggerKanbanRefresh}
        />

      </main>

      {/* DETAIL MODAL */}
      {selectedIssueId && (
        <IssueDetail
          issueId={selectedIssueId}
          onClose={() => setSelectedIssueId(null)}
          onRefreshKanban={() => {
            if (triggerKanbanRefresh.current) triggerKanbanRefresh.current();
          }}
        />
      )}

      {/* CREATE TICKET MODAL */}
      {showIssueModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="w-full max-w-md glass-panel p-8 rounded-xl border border-[var(--color-border-subtle)]">
            <h3 className="text-2xl font-bold mb-6">Create New Ticket</h3>
            <form onSubmit={handleCreateIssue} className="space-y-5">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Title</label>
                <input
                  type="text"
                  required
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                  placeholder="e.g. Fix memory leak"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Description</label>
                <textarea
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm h-24"
                  placeholder="Provide context..."
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Assignee</label>
                <select
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                  value={newAssigneeId}
                  onChange={(e) => setNewAssigneeId(e.target.value)}
                >
                  <option value="">Unassigned</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.full_name}
                    </option>
                  ))}
                </select>
                <p className="text-[10px] text-[var(--color-text-dark)] mt-2">
                  * Note: Priority will be automatically calculated on creation using the AI Classifier.
                </p>
              </div>
              <div className="flex space-x-3 justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setShowIssueModal(false)}
                  className="px-4 py-2 text-sm font-semibold border border-[var(--color-border-subtle)] rounded-lg hover:bg-white/5"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-lg bg-[var(--color-brand-primary)] hover:opacity-90 font-semibold text-white"
                >
                  Create
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CREATE SPRINT MODAL */}
      {showSprintModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="w-full max-w-md glass-panel p-8 rounded-xl border border-[var(--color-border-subtle)]">
            <h3 className="text-2xl font-bold mb-6">Create New Sprint</h3>
            <form onSubmit={handleCreateSprint} className="space-y-5">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Sprint Name</label>
                <input
                  type="text"
                  required
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                  placeholder="e.g. Sprint 3 - ML Models"
                  value={sprintName}
                  onChange={(e) => setSprintName(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Start Date</label>
                <input
                  type="date"
                  required
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm text-[var(--color-text-muted)]"
                  value={sprintStart}
                  onChange={(e) => setSprintStart(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">End Date</label>
                <input
                  type="date"
                  required
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm text-[var(--color-text-muted)]"
                  value={sprintEnd}
                  onChange={(e) => setSprintEnd(e.target.value)}
                />
              </div>
              <div className="flex space-x-3 justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setShowSprintModal(false)}
                  className="px-4 py-2 text-sm font-semibold border border-[var(--color-border-subtle)] rounded-lg hover:bg-white/5"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-lg bg-[var(--color-brand-primary)] hover:opacity-90 font-semibold text-white"
                >
                  Create
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* WEBHOOK REGISTER MODAL */}
      {showWebhookModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="w-full max-w-md glass-panel p-8 rounded-xl border border-[var(--color-border-subtle)]">
            <h3 className="text-2xl font-bold mb-6">Register Webhook</h3>
            <form onSubmit={handleRegisterWebhook} className="space-y-5">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Target Listener URL</label>
                <input
                  type="url"
                  required
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                  placeholder="https://webhook.site/your-unique-id"
                  value={webhookUrl}
                  onChange={(e) => setWebhookUrl(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Event Type Trigger</label>
                <select
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                  value={webhookEvent}
                  onChange={(e) => setWebhookEvent(e.target.value)}
                >
                  <option value="issue.done">Issue Done (status to DONE)</option>
                  <option value="issue.created">Issue Created (status to TODO)</option>
                </select>
              </div>
              <div className="flex space-x-3 justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setShowWebhookModal(false)}
                  className="px-4 py-2 text-sm font-semibold border border-[var(--color-border-subtle)] rounded-lg hover:bg-white/5"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-lg bg-[var(--color-brand-primary)] hover:opacity-90 font-semibold text-white"
                >
                  Register
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
};

export default ProjectDetail;
