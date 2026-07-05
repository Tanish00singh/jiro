import csv
import io
import json
from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models import (
    Project,
    ProjectMember,
    User,
    Issue,
    IssueStatus,
    AuditLog,
    Webhook,
    Sprint,
    sprint_issues,
    SprintStatus,
    WebhookEventType
)
from backend.schemas import (
    ProjectCreate,
    ProjectResponse,
    ProjectDetailResponse,
    ProjectMemberAdd,
    AuditLogResponse,
    WebhookCreate,
    WebhookResponse,
    SprintCreate,
    SprintResponse
)
from backend.auth import get_current_user
from backend.audit import log_audit

router = APIRouter()

# --- PROJECT CRUD ---

@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_in: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new project. The current authenticated user becomes the project owner.
    """
    new_project = Project(
        name=project_in.name,
        description=project_in.description,
        owner_id=current_user.id
    )
    db.add(new_project)
    await db.flush()

    # Log audit event
    await log_audit(
        db=db,
        action="create",
        entity_type="project",
        entity_id=new_project.id,
        user_id=current_user.id,
        new_value=json.dumps({"name": new_project.name, "description": new_project.description})
    )

    await db.commit()
    await db.refresh(new_project)
    return new_project

@router.get("/projects", response_model=List[ProjectResponse])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all active projects where the current user is the owner OR a project member.
    """
    # Select projects where owner_id = user OR user is in project_members association table
    stmt = (
        select(Project)
        .where(
            Project.is_active == True,
            (Project.owner_id == current_user.id) |
            Project.id.in_(
                select(ProjectMember.project_id)
                .where(ProjectMember.user_id == current_user.id)
            )
        )
        .order_by(Project.id)
    )
    result = await db.execute(stmt)
    return result.scalars().all()

@router.get("/projects/{id}", response_model=ProjectDetailResponse)
async def get_project(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve project details, including a count of open issues (non-DONE issues).
    Access is restricted to project owner and project members.
    """
    # Fetch project
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or inactive"
        )

    # Check authorization (owner or member)
    is_owner = project.owner_id == current_user.id
    member_stmt = select(ProjectMember).where(
        ProjectMember.project_id == id,
        ProjectMember.user_id == current_user.id
    )
    member_res = await db.execute(member_stmt)
    is_member = member_res.scalar_one_or_none() is not None

    if not is_owner and not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this project"
        )

    # Count open issues (non-DONE active issues)
    count_stmt = select(func.count(Issue.id)).where(
        Issue.project_id == id,
        Issue.is_active == True,
        Issue.status != IssueStatus.DONE
    )
    count_res = await db.execute(count_stmt)
    open_issues_count = count_res.scalar() or 0

    # Return detail response
    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        owner_id=project.owner_id,
        is_active=project.is_active,
        created_at=project.created_at,
        open_issues_count=open_issues_count
    )

@router.put("/projects/{id}", response_model=ProjectResponse)
async def update_project(
    id: int,
    project_in: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update project name/description. Restricted to the project owner.
    """
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can update this project"
        )

    old_val = json.dumps({"name": project.name, "description": project.description})
    
    # Update fields
    project.name = project_in.name
    project.description = project_in.description
    
    new_val = json.dumps({"name": project.name, "description": project.description})

    # Log audit log
    await log_audit(
        db=db,
        action="update",
        entity_type="project",
        entity_id=project.id,
        user_id=current_user.id,
        old_value=old_val,
        new_value=new_val
    )

    await db.commit()
    await db.refresh(project)
    return project

@router.delete("/projects/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Soft delete a project (sets is_active to False). Restricted to the owner.
    """
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can delete this project"
        )

    # Soft delete
    project.is_active = False

    await log_audit(
        db=db,
        action="delete",
        entity_type="project",
        entity_id=project.id,
        user_id=current_user.id,
        old_value=json.dumps({"is_active": True}),
        new_value=json.dumps({"is_active": False})
    )

    await db.commit()
    return

# --- PROJECT MEMBERSHIP ---

@router.post("/projects/{id}/members", status_code=status.HTTP_201_CREATED)
async def add_member(
    id: int,
    member_in: ProjectMemberAdd,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Add a user to project members. Restricted to project owner.
    """
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can manage project members"
        )

    # Check if target user exists
    user_stmt = select(User).where(User.id == member_in.user_id)
    user_res = await db.execute(user_stmt)
    if not user_res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User to add not found"
        )

    # Check if already a member
    exist_stmt = select(ProjectMember).where(
        ProjectMember.project_id == id,
        ProjectMember.user_id == member_in.user_id
    )
    exist_res = await db.execute(exist_stmt)
    if exist_res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already a member of this project"
        )

    # Add member
    new_member = ProjectMember(project_id=id, user_id=member_in.user_id)
    db.add(new_member)
    
    await log_audit(
        db=db,
        action="add_member",
        entity_type="project",
        entity_id=id,
        user_id=current_user.id,
        new_value=json.dumps({"added_user_id": member_in.user_id})
    )
    
    await db.commit()
    return {"detail": "Member added successfully"}

# --- AUDIT LOGS & EXPORT ---

@router.get("/projects/{id}/audit-log", response_model=List[AuditLogResponse])
async def get_project_audit_log(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all AuditLog entries where entity_type is 'project' and entity_id is the project ID.
    Restricted to owner and members of the project.
    """
    # Authenticate access
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    is_owner = project.owner_id == current_user.id
    member_stmt = select(ProjectMember).where(
        ProjectMember.project_id == id,
        ProjectMember.user_id == current_user.id
    )
    member_res = await db.execute(member_stmt)
    is_member = member_res.scalar_one_or_none() is not None

    if not is_owner and not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # Fetch audit log rows
    log_stmt = (
        select(AuditLog)
        .where(AuditLog.entity_type == "project", AuditLog.entity_id == id)
        .order_by(AuditLog.timestamp.desc())
    )
    log_res = await db.execute(log_stmt)
    return log_res.scalars().all()

@router.get("/projects/{id}/export.csv")
async def export_project_issues_csv(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Streams CSV containing issues metadata for the given project.
    Columns: id, title, status, priority, assignee, created_at
    """
    # Authenticate access
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    is_owner = project.owner_id == current_user.id
    member_stmt = select(ProjectMember).where(
        ProjectMember.project_id == id,
        ProjectMember.user_id == current_user.id
    )
    member_res = await db.execute(member_stmt)
    is_member = member_res.scalar_one_or_none() is not None

    if not is_owner and not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # Fetch issues with assignee loaded
    issue_stmt = (
        select(Issue)
        .options(selectinload(Issue.assignee))
        .where(Issue.project_id == id, Issue.is_active == True)
        .order_by(Issue.id)
    )
    issue_res = await db.execute(issue_stmt)
    issues = issue_res.scalars().all()

    # Async streaming generator
    def generate():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["id", "title", "status", "priority", "assignee", "created_at"])
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)

        for issue in issues:
            assignee_str = issue.assignee.full_name if issue.assignee else "Unassigned"
            writer.writerow([
                issue.id,
                issue.title,
                issue.status.value,
                issue.priority.value,
                assignee_str,
                issue.created_at.strftime("%Y-%m-%d %H:%M:%S")
            ])
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)

    filename = f"project_{id}_export_{datetime.now().strftime('%Y%m%d%H%M%S')}.csv"
    return StreamingResponse(
        generate(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# --- WEBHOOKS (PHASE 5) ---

@router.post("/projects/{id}/webhooks", response_model=WebhookResponse, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    id: int,
    webhook_in: WebhookCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Register a webhook URL for status change events. Restricted to project owner.
    """
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can register webhooks"
        )

    new_webhook = Webhook(
        project_id=id,
        url=webhook_in.url,
        event_type=webhook_in.event_type
    )
    db.add(new_webhook)
    
    await log_audit(
        db=db,
        action="register_webhook",
        entity_type="project",
        entity_id=id,
        user_id=current_user.id,
        new_value=json.dumps({"url": webhook_in.url, "event_type": webhook_in.event_type.value})
    )
    
    await db.commit()
    await db.refresh(new_webhook)
    return new_webhook

# --- SPRINTS (PHASE 5) ---

@router.get("/projects/{id}/sprints", response_model=List[SprintResponse])
async def list_project_sprints(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all sprints for the given project.
    """
    # Check access
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    is_owner = project.owner_id == current_user.id
    member_stmt = select(ProjectMember).where(
        ProjectMember.project_id == id,
        ProjectMember.user_id == current_user.id
    )
    member_res = await db.execute(member_stmt)
    is_member = member_res.scalar_one_or_none() is not None

    if not is_owner and not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    stmt_sprints = select(Sprint).where(Sprint.project_id == id).order_by(Sprint.id.desc())
    res = await db.execute(stmt_sprints)
    return res.scalars().all()

@router.post("/projects/{id}/sprints", response_model=SprintResponse, status_code=status.HTTP_201_CREATED)
async def create_sprint(
    id: int,
    sprint_in: SprintCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new sprint for the project. Restricted to project owner.
    """
    stmt = select(Project).where(Project.id == id, Project.is_active == True)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can create sprints"
        )

    new_sprint = Sprint(
        name=sprint_in.name,
        project_id=id,
        start_date=sprint_in.start_date,
        end_date=sprint_in.end_date,
        status=SprintStatus.ACTIVE
    )
    db.add(new_sprint)
    await db.flush()

    await log_audit(
        db=db,
        action="create_sprint",
        entity_type="sprint",
        entity_id=new_sprint.id,
        user_id=current_user.id,
        new_value=json.dumps({"name": new_sprint.name})
    )

    await db.commit()
    await db.refresh(new_sprint)
    return new_sprint

@router.post("/sprints/{id}/issues", status_code=status.HTTP_200_OK)
async def add_issue_to_sprint(
    id: int,
    issue_data: ProjectMemberAdd, # reuse project member schema containing user_id -> we treat user_id as issue_id here
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Add an issue to a sprint.
    """
    # Check sprint exists
    sprint_stmt = select(Sprint).where(Sprint.id == id)
    sprint_res = await db.execute(sprint_stmt)
    sprint = sprint_res.scalar_one_or_none()
    if not sprint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")

    # Check issue exists and belongs to the same project
    issue_stmt = select(Issue).where(
        Issue.id == issue_data.user_id,
        Issue.project_id == sprint.project_id,
        Issue.is_active == True
    )
    issue_res = await db.execute(issue_stmt)
    issue = issue_res.scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found in this project")

    # Check project ownership or membership
    proj_stmt = select(Project).where(Project.id == sprint.project_id)
    proj_res = await db.execute(proj_stmt)
    project = proj_res.scalar_one()

    is_owner = project.owner_id == current_user.id
    member_stmt = select(ProjectMember).where(
        ProjectMember.project_id == project.id,
        ProjectMember.user_id == current_user.id
    )
    member_res = await db.execute(member_stmt)
    is_member = member_res.scalar_one_or_none() is not None

    if not is_owner and not is_member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    # Check if already added
    assoc_stmt = select(sprint_issues).where(
        sprint_issues.c.sprint_id == id,
        sprint_issues.c.issue_id == issue.id
    )
    assoc_res = await db.execute(assoc_stmt)
    if assoc_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Issue already in this sprint")

    # Insert into association table
    ins_stmt = sprint_issues.insert().values(sprint_id=id, issue_id=issue.id)
    await db.execute(ins_stmt)

    await log_audit(
        db=db,
        action="add_issue_to_sprint",
        entity_type="sprint",
        entity_id=id,
        user_id=current_user.id,
        new_value=json.dumps({"issue_id": issue.id})
    )

    await db.commit()
    return {"detail": "Issue added to sprint"}

@router.delete("/sprints/{id}/issues/{issue_id}", status_code=status.HTTP_200_OK)
async def remove_issue_from_sprint(
    id: int,
    issue_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Remove an issue from a sprint.
    """
    # Check sprint exists
    sprint_stmt = select(Sprint).where(Sprint.id == id)
    sprint_res = await db.execute(sprint_stmt)
    sprint = sprint_res.scalar_one_or_none()
    if not sprint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")

    # Check project ownership or membership
    proj_stmt = select(Project).where(Project.id == sprint.project_id)
    proj_res = await db.execute(proj_stmt)
    project = proj_res.scalar_one()

    is_owner = project.owner_id == current_user.id
    member_stmt = select(ProjectMember).where(
        ProjectMember.project_id == project.id,
        ProjectMember.user_id == current_user.id
    )
    member_res = await db.execute(member_stmt)
    is_member = member_res.scalar_one_or_none() is not None

    if not is_owner and not is_member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    # Delete from association table
    del_stmt = sprint_issues.delete().where(
        sprint_issues.c.sprint_id == id,
        sprint_issues.c.issue_id == issue_id
    )
    res = await db.execute(del_stmt)

    await log_audit(
        db=db,
        action="remove_issue_from_sprint",
        entity_type="sprint",
        entity_id=id,
        user_id=current_user.id,
        old_value=json.dumps({"issue_id": issue_id})
    )

    await db.commit()
    return {"detail": "Issue removed from sprint"}

@router.get("/sprints/{id}/progress", status_code=status.HTTP_200_OK)
async def get_sprint_progress(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns progress stats of the sprint: total issues, completed issues, progress percentage.
    """
    sprint_stmt = select(Sprint).where(Sprint.id == id)
    sprint_res = await db.execute(sprint_stmt)
    sprint = sprint_res.scalar_one_or_none()
    if not sprint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")

    # Fetch issues in sprint
    stmt = (
        select(Issue)
        .join(sprint_issues, sprint_issues.c.issue_id == Issue.id)
        .where(sprint_issues.c.sprint_id == id, Issue.is_active == True)
    )
    result = await db.execute(stmt)
    issues = result.scalars().all()

    total = len(issues)
    done = sum(1 for issue in issues if issue.status == IssueStatus.DONE)
    percentage = (done / total * 100.0) if total > 0 else 0.0

    return {
        "total": total,
        "done": done,
        "percentage": percentage
    }
