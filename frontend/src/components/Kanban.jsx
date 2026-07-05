import React, { useState, useEffect } from 'react';
import { DragDropContext, Droppable, Draggable } from '@hello-pangea/dnd';
import api from '../api/axios';
import PriorityBadge from './PriorityBadge';

const COLUMNS_ORDER = ['TODO', 'IN_PROGRESS', 'IN_REVIEW', 'DONE'];
const COLUMN_TITLES = {
  TODO: 'To Do',
  IN_PROGRESS: 'In Progress',
  IN_REVIEW: 'In Review',
  DONE: 'Done'
};

const Kanban = ({ projectId, onSelectIssue, triggerRefreshRef }) => {
  const [issuesByStatus, setIssuesByStatus] = useState({
    TODO: [],
    IN_PROGRESS: [],
    IN_REVIEW: [],
    DONE: []
  });
  const [loading, setLoading] = useState(true);

  const fetchIssues = async () => {
    try {
      setLoading(true);
      const res = await api.get(`/projects/${projectId}/issues?limit=100`);
      
      const organized = {
        TODO: [],
        IN_PROGRESS: [],
        IN_REVIEW: [],
        DONE: []
      };

      res.data.forEach((issue) => {
        if (organized[issue.status]) {
          organized[issue.status].push(issue);
        }
      });

      setIssuesByStatus(organized);
    } catch (err) {
      console.error('Failed to fetch project issues:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchIssues();
  }, [projectId]);

  // Hook parent trigger to force refresh
  if (triggerRefreshRef) {
    triggerRefreshRef.current = fetchIssues;
  }

  const onDragEnd = async (result) => {
    const { destination, source, draggableId } = result;

    if (!destination) return;

    // Dropped in same position
    if (
      destination.droppableId === source.droppableId &&
      destination.index === source.index
    ) {
      return;
    }

    const sourceStatus = source.droppableId;
    const destStatus = destination.droppableId;

    // Optimistically update state
    const sourceList = Array.from(issuesByStatus[sourceStatus]);
    const destList = Array.from(issuesByStatus[destStatus]);
    
    // Find the item
    const [movedIssue] = sourceList.splice(source.index, 1);
    
    // Update its status field locally
    const updatedIssue = { ...movedIssue, status: destStatus };

    if (sourceStatus === destStatus) {
      sourceList.splice(destination.index, 0, updatedIssue);
      setIssuesByStatus({
        ...issuesByStatus,
        [sourceStatus]: sourceList
      });
    } else {
      destList.splice(destination.index, 0, updatedIssue);
      setIssuesByStatus({
        ...issuesByStatus,
        [sourceStatus]: sourceList,
        [destStatus]: destList
      });

      // API Call to persist status change
      try {
        await api.patch(`/issues/${movedIssue.id}`, {
          status: destStatus
        });
      } catch (err) {
        console.error('Failed to update status on server:', err);
        // Rollback state on error
        fetchIssues();
        alert('Failed to update issue status. Transaction rolled back.');
      }
    }
  };

  if (loading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6 py-6 h-[60vh]">
        {COLUMNS_ORDER.map((c) => (
          <div key={c} className="h-full rounded-xl bg-[var(--color-bg-card)] border border-[var(--color-border-subtle)] animate-pulse"></div>
        ))}
      </div>
    );
  }

  return (
    <DragDropContext onDragEnd={onDragEnd}>
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6 py-6 min-h-[65vh] items-start">
        {COLUMNS_ORDER.map((statusKey) => {
          const items = issuesByStatus[statusKey] || [];
          return (
            <div
              key={statusKey}
              className="flex flex-col h-full bg-[var(--color-bg-card)] rounded-xl border border-[var(--color-border-subtle)] overflow-hidden min-h-[500px]"
            >
              {/* Column Header */}
              <div className="px-4 py-3 flex items-center justify-between border-b border-[var(--color-border-subtle)] bg-black/10">
                <span className="font-bold text-sm text-[var(--color-text-main)] uppercase tracking-wider">
                  {COLUMN_TITLES[statusKey]}
                </span>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-extrabold bg-[var(--color-border-subtle)] text-[var(--color-text-muted)]">
                  {items.length}
                </span>
              </div>

              {/* Droppable Issue List Container */}
              <Droppable droppableId={statusKey}>
                {(provided, snapshot) => (
                  <div
                    ref={provided.innerRef}
                    {...provided.droppableProps}
                    className={`flex-grow p-3 space-y-3 transition-colors min-h-[400px] ${
                      snapshot.isDraggingOver ? 'bg-violet-950/5' : ''
                    }`}
                  >
                    {items.map((issue, index) => (
                      <Draggable
                        key={issue.id.toString()}
                        draggableId={issue.id.toString()}
                        index={index}
                      >
                        {(provided, snapshot) => (
                          <div
                            ref={provided.innerRef}
                            {...provided.draggableProps}
                            {...provided.dragHandleProps}
                            onClick={() => onSelectIssue(issue.id)}
                            className={`p-4 rounded-lg bg-[var(--color-bg-main)] border border-[var(--color-border-subtle)] hover:border-[var(--color-brand-primary)]/40 hover:shadow-lg transition-all cursor-pointer relative overflow-hidden group select-none ${
                              snapshot.isDragging ? 'border-[var(--color-brand-primary)] shadow-2xl scale-[1.02]' : ''
                            }`}
                          >
                            <h4 className="font-semibold text-sm leading-snug group-hover:text-[var(--color-brand-primary)] transition-all line-clamp-2">
                              {issue.title}
                            </h4>
                            
                            {issue.description && (
                              <p className="text-xs text-[var(--color-text-dark)] mt-1.5 line-clamp-2">
                                {issue.description}
                              </p>
                            )}

                            <div className="flex items-center justify-between mt-4 pt-3 border-t border-[var(--color-border-subtle)]/40">
                              <span className="text-[10px] text-[var(--color-text-dark)] font-bold">
                                #{issue.id}
                              </span>
                              <PriorityBadge
                                priority={issue.priority}
                                confidence={issue.priority_confidence}
                              />
                            </div>
                          </div>
                        )}
                      </Draggable>
                    ))}
                    {provided.placeholder}
                  </div>
                )}
              </Droppable>
            </div>
          );
        })}
      </div>
    </DragDropContext>
  );
};

export default Kanban;
