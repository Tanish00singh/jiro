from datetime import datetime, timedelta
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models import Project, Sprint, Issue, IssueStatus, sprint_issues, User
from backend.auth import get_current_user
from backend.routers.issues import check_project_access

router = APIRouter()

@router.get("/sprints/{id}/burndown", status_code=status.HTTP_200_OK)
async def get_sprint_burndown(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns daily open issue counts for the sprint from start_date to end_date.
    Formula: open on date = created <= date and (closed is null or closed > date)
    """
    # Fetch sprint
    sprint_stmt = select(Sprint).where(Sprint.id == id)
    sprint_res = await db.execute(sprint_stmt)
    sprint = sprint_res.scalar_one_or_none()
    if not sprint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")

    # Authorize access
    has_access = await check_project_access(sprint.project_id, current_user.id, db)
    if not has_access:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    # Fetch all issues in sprint
    stmt = (
        select(Issue)
        .join(sprint_issues, sprint_issues.c.issue_id == Issue.id)
        .where(sprint_issues.c.sprint_id == id, Issue.is_active == True)
    )
    result = await db.execute(stmt)
    issues = result.scalars().all()

    # Generate date range
    start_date = sprint.start_date.date()
    end_date = sprint.end_date.date()
    
    # Cap ending date at today if end_date is in the future
    today = datetime.utcnow().date()
    current_limit = min(end_date, today)

    burndown_data = []
    current_date = start_date

    while current_date <= end_date:
        open_count = 0
        closed_count = 0

        for issue in issues:
            created_date = issue.created_at.date()
            closed_date = issue.closed_at.date() if issue.closed_at else None

            # Open on this date?
            if created_date <= current_date:
                if closed_date is None or closed_date > current_date:
                    open_count += 1
                else:
                    closed_count += 1

        burndown_data.append({
            "date": current_date.isoformat(),
            "open_issues": open_count,
            "closed_issues": closed_count
        })
        current_date += timedelta(days=1)

    return burndown_data

@router.get("/projects/{id}/workload", status_code=status.HTTP_200_OK)
async def get_project_workload(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns open issues grouped by assignee and priority.
    """
    # Authorize
    has_access = await check_project_access(id, current_user.id, db)
    if not has_access:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    # Fetch active, open issues (non-DONE)
    stmt = (
        select(Issue)
        .options(selectinload(Issue.assignee))
        .where(
            Issue.project_id == id,
            Issue.is_active == True,
            Issue.status != IssueStatus.DONE
        )
    )
    res = await db.execute(stmt)
    issues = res.scalars().all()

    workload_map: Dict[str, Dict[str, int]] = {}

    for issue in issues:
        assignee_name = issue.assignee.full_name if issue.assignee else "Unassigned"
        priority_str = issue.priority.value

        if assignee_name not in workload_map:
            workload_map[assignee_name] = {
                "LOW": 0,
                "MEDIUM": 0,
                "HIGH": 0,
                "CRITICAL": 0,
                "total": 0
            }

        workload_map[assignee_name][priority_str] += 1
        workload_map[assignee_name]["total"] += 1

    # Format as list
    formatted_workload = []
    for assignee, counts in workload_map.items():
        formatted_workload.append({
            "assignee": assignee,
            **counts
        })

    return formatted_workload

@router.get("/projects/{id}/avg-close-time", status_code=status.HTTP_200_OK)
async def get_project_avg_close_time(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns average duration in hours from creation to closure (status=DONE), grouped by priority.
    """
    # Authorize
    has_access = await check_project_access(id, current_user.id, db)
    if not has_access:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    # Fetch closed issues (DONE and closed_at is set)
    stmt = select(Issue).where(
        Issue.project_id == id,
        Issue.is_active == True,
        Issue.status == IssueStatus.DONE,
        Issue.closed_at.isnot(None)
    )
    res = await db.execute(stmt)
    issues = res.scalars().all()

    priority_times: Dict[str, List[float]] = {
        "LOW": [],
        "MEDIUM": [],
        "HIGH": [],
        "CRITICAL": []
    }

    for issue in issues:
        duration = issue.closed_at - issue.created_at
        hours = duration.total_seconds() / 3600.0
        priority_times[issue.priority.value].append(hours)

    avg_close_times = {}
    for priority, times in priority_times.items():
        avg_close_times[priority] = sum(times) / len(times) if times else 0.0

    return avg_close_times
