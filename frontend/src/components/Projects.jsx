import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import api from '../api/axios';

const Projects = () => {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  
  // Modals state
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');
  const [newProjectDesc, setNewProjectDesc] = useState('');
  
  const [showMemberModal, setShowMemberModal] = useState(false);
  const [selectedProjId, setSelectedProjId] = useState(null);
  const [usersList, setUsersList] = useState([]);
  const [selectedUserId, setSelectedUserId] = useState('');
  const [memberError, setMemberError] = useState('');
  const [memberSuccess, setMemberSuccess] = useState('');

  const navigate = useNavigate();
  const currentUser = JSON.parse(localStorage.getItem('user') || '{}');

  useEffect(() => {
    fetchProjects();
  }, []);

  const fetchProjects = async () => {
    try {
      setLoading(true);
      const res = await api.get('/projects');
      
      // For each project, fetch its detail to get open issues count
      const detailPromises = res.data.map(async (p) => {
        try {
          const detailRes = await api.get(`/projects/${p.id}`);
          return detailRes.data;
        } catch {
          return { ...p, open_issues_count: 0 };
        }
      });

      const detailedProjects = await Promise.all(detailPromises);
      setProjects(detailedProjects);
    } catch (err) {
      console.error(err);
      setError('Failed to fetch projects.');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateProject = async (e) => {
    e.preventDefault();
    if (!newProjectName.trim()) return;

    try {
      const res = await api.post('/projects', {
        name: newProjectName,
        description: newProjectDesc
      });
      setShowCreateModal(false);
      setNewProjectName('');
      setNewProjectDesc('');
      fetchProjects();
    } catch (err) {
      console.error(err);
      alert('Failed to create project: ' + (err.response?.data?.detail || err.message));
    }
  };

  const openManageMembers = async (e, projId) => {
    e.preventDefault();
    e.stopPropagation();
    setSelectedProjId(projId);
    setMemberError('');
    setMemberSuccess('');
    setShowMemberModal(true);
    
    try {
      const res = await api.get('/admin/users'); // Note: fallbacks to list users or logs error if not admin
      setUsersList(res.data);
      if (res.data.length > 0) {
        setSelectedUserId(res.data[0].id.toString());
      }
    } catch (err) {
      // Fallback: If not admin, we could load a default endpoint if we had one.
      // But since /admin/users requires admin role, we let the user know.
      console.error(err);
      setMemberError('Only administrators can manage project memberships.');
    }
  };

  const handleAddMember = async (e) => {
    e.preventDefault();
    setMemberError('');
    setMemberSuccess('');
    if (!selectedUserId || !selectedProjId) return;

    try {
      await api.post(`/projects/${selectedProjId}/members`, {
        user_id: parseInt(selectedUserId)
      });
      setMemberSuccess('User added successfully!');
      setTimeout(() => {
        setShowMemberModal(false);
      }, 1500);
    } catch (err) {
      console.error(err);
      setMemberError(err.response?.data?.detail || 'Failed to add user to project.');
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    navigate('/login');
  };

  return (
    <div className="min-h-screen bg-[var(--color-bg-main)]">
      {/* Decorative Glow elements */}
      <div className="absolute top-0 right-1/4 w-96 h-96 bg-[var(--color-brand-primary)] opacity-5 rounded-full blur-[120px] pointer-events-none"></div>

      {/* Top Navbar */}
      <nav className="glass-panel border-b border-[var(--color-border-subtle)] px-6 py-4 flex items-center justify-between sticky top-0 z-40">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-[var(--color-brand-primary)] to-[var(--color-brand-secondary)] flex items-center justify-center font-bold text-white shadow-md">
            J
          </div>
          <span className="text-xl font-extrabold tracking-wide gradient-text">JiraClone</span>
        </div>
        <div className="flex items-center space-x-6">
          <div className="text-right">
            <p className="text-sm font-semibold text-[var(--color-text-main)]">{currentUser.full_name}</p>
            <p className="text-xs text-[var(--color-text-dark)] uppercase tracking-wider font-bold">{currentUser.role}</p>
          </div>
          <button
            onClick={handleLogout}
            className="px-4 py-2 text-sm font-semibold text-[var(--color-text-muted)] hover:text-white bg-[var(--color-bg-card)] border border-[var(--color-border-subtle)] hover:border-red-500/30 rounded-lg hover:bg-red-950/20 transition-all cursor-pointer"
          >
            Logout
          </button>
        </div>
      </nav>

      {/* Dashboard Content */}
      <main className="max-w-7xl mx-auto px-6 py-10">
        <div className="flex flex-col md:flex-row md:items-center justify-between mb-10 gap-4">
          <div>
            <h1 className="text-4xl font-extrabold tracking-tight">Dashboard</h1>
            <p className="text-[var(--color-text-muted)] text-sm mt-1">
              Manage your software projects, assignees, sprints, and issues.
            </p>
          </div>
          <button
            onClick={() => setShowCreateModal(true)}
            className="px-5 py-3 rounded-lg bg-gradient-to-r from-[var(--color-brand-primary)] to-[var(--color-brand-secondary)] hover:opacity-95 font-semibold text-white glow-btn shadow-md flex items-center space-x-2 transition-all cursor-pointer self-start"
          >
            <span>+ Create Project</span>
          </button>
        </div>

        {error && (
          <div className="mb-8 p-4 rounded-lg bg-red-950/30 border border-red-500/20 text-red-400">
            {error}
          </div>
        )}

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-48 rounded-xl bg-[var(--color-bg-card)] border border-[var(--color-border-subtle)] animate-pulse"></div>
            ))}
          </div>
        ) : projects.length === 0 ? (
          <div className="glass-panel rounded-2xl p-12 text-center max-w-lg mx-auto border border-[var(--color-border-subtle)] mt-12">
            <h3 className="text-2xl font-bold mb-2">No projects found</h3>
            <p className="text-[var(--color-text-muted)] text-sm mb-6">
              You are not a member of any projects. Create a project to get started!
            </p>
            <button
              onClick={() => setShowCreateModal(true)}
              className="px-6 py-2.5 rounded-lg bg-[var(--color-brand-primary)] hover:opacity-90 font-semibold text-white transition-all cursor-pointer"
            >
              Get Started
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {projects.map((project) => (
              <Link to={`/projects/${project.id}`} key={project.id}>
                <div className="glass-card rounded-xl p-6 h-full flex flex-col justify-between group cursor-pointer relative overflow-hidden">
                  <div className="absolute top-0 right-0 w-24 h-24 bg-gradient-to-tr from-[var(--color-brand-primary)] to-[var(--color-brand-secondary)] opacity-0 group-hover:opacity-5 rounded-full blur-xl transition-all"></div>
                  
                  <div>
                    <div className="flex items-start justify-between mb-4">
                      <h3 className="text-xl font-bold tracking-tight group-hover:text-[var(--color-brand-primary)] transition-all">
                        {project.name}
                      </h3>
                      {project.owner_id === currentUser.id && (
                        <button
                          onClick={(e) => openManageMembers(e, project.id)}
                          className="px-2 py-1 text-xs font-semibold bg-[var(--color-border-subtle)] hover:bg-[var(--color-brand-primary)] hover:text-white rounded text-[var(--color-text-muted)] transition-all"
                          title="Invite Members"
                        >
                          + Invite
                        </button>
                      )}
                    </div>
                    <p className="text-sm text-[var(--color-text-muted)] line-clamp-3 mb-6">
                      {project.description || 'No description provided.'}
                    </p>
                  </div>

                  <div className="flex items-center justify-between border-t border-[var(--color-border-subtle)] pt-4 mt-auto">
                    <span className="text-xs text-[var(--color-text-dark)]">
                      Created: {new Date(project.created_at).toLocaleDateString()}
                    </span>
                    <span className="px-3 py-1 rounded-full text-xs font-bold bg-[var(--color-brand-primary-glow)] text-[var(--color-brand-primary)]">
                      {project.open_issues_count} Open Issues
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </main>

      {/* CREATE PROJECT MODAL */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50 animate-fade-in">
          <div className="w-full max-w-md glass-panel p-8 rounded-xl border border-[var(--color-border-subtle)]">
            <h3 className="text-2xl font-bold mb-6">Create New Project</h3>
            <form onSubmit={handleCreateProject} className="space-y-5">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Project Name</label>
                <input
                  type="text"
                  required
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                  placeholder="e.g. Jira Engine"
                  value={newProjectName}
                  onChange={(e) => setNewProjectName(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Description</label>
                <textarea
                  className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm h-24"
                  placeholder="Project specifications..."
                  value={newProjectDesc}
                  onChange={(e) => setNewProjectDesc(e.target.value)}
                />
              </div>
              <div className="flex space-x-3 justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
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

      {/* MANAGE MEMBERS MODAL */}
      {showMemberModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="w-full max-w-md glass-panel p-8 rounded-xl border border-[var(--color-border-subtle)]">
            <h3 className="text-2xl font-bold mb-4 font-sans">Invite Member to Project</h3>
            {memberError && (
              <div className="mb-4 p-3 rounded-lg bg-red-950/40 border border-red-500/20 text-red-400 text-xs">
                {memberError}
              </div>
            )}
            {memberSuccess && (
              <div className="mb-4 p-3 rounded-lg bg-emerald-950/40 border border-emerald-500/20 text-emerald-400 text-xs">
                {memberSuccess}
              </div>
            )}
            
            {!memberError || usersList.length > 0 ? (
              <form onSubmit={handleAddMember} className="space-y-5">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-2">Select User</label>
                  <select
                    className="w-full px-4 py-2.5 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] focus:border-[var(--color-brand-primary)] outline-none text-sm"
                    value={selectedUserId}
                    onChange={(e) => setSelectedUserId(e.target.value)}
                  >
                    {usersList.map((user) => (
                      <option key={user.id} value={user.id}>
                        {user.full_name} ({user.email})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex space-x-3 justify-end pt-2">
                  <button
                    type="button"
                    onClick={() => setShowMemberModal(false)}
                    className="px-4 py-2 text-sm font-semibold border border-[var(--color-border-subtle)] rounded-lg hover:bg-white/5"
                  >
                    Close
                  </button>
                  <button
                    type="submit"
                    disabled={usersList.length === 0}
                    className="px-5 py-2 rounded-lg bg-[var(--color-brand-primary)] hover:opacity-90 font-semibold text-white disabled:opacity-50"
                  >
                    Invite
                  </button>
                </div>
              </form>
            ) : (
              <div className="flex justify-end mt-4">
                <button
                  type="button"
                  onClick={() => setShowMemberModal(false)}
                  className="px-4 py-2 text-sm font-semibold border border-[var(--color-border-subtle)] rounded-lg hover:bg-white/5"
                >
                  Close
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default Projects;
