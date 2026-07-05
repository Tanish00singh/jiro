import json
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Request
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
import httpx

from backend.database import get_db
from backend.models import (
    Project,
    ProjectMember,
    User,
    Issue,
    IssueStatus,
    IssuePriority,
    Comment,
    Webhook,
    WebhookEventType
)
from backend.schemas import (
    IssueCreate,
    IssueResponse,
    IssueUpdate,
    IssueDetailResponse
)
from backend.auth import get_current_user
from backend.audit import log_audit
from backend.cache import get_cache, set_cache, invalidate_project_cache
from backend.limiter import limiter
from backend.ml.summariser import summarise

router = APIRouter()

# --- WEBHOOK BACKGROUND WORKER ---

async def trigger_webhooks_bg(webhook_urls: List[str], event_type: str, issue_id: int, issue_title: str):
    """
    Background worker to call registered project webhooks when an issue transitions to DONE.
    """
    payload = {
        "event": event_type,
        "issue_id": issue_id,
        "title": issue_title,
        "status": "DONE",
        "timestamp": datetime.utcnow().isoformat()
    }
    async with httpx.AsyncClient() as client:
        for url in webhook_urls:
            try:
                response = await client.post(url, json=payload, timeout=5.0)
                # Log outcome
                print(f"Webhook sent to {url}, response status code: {response.status_code}")
            except Exception as e:
                print(f"Failed to deliver webhook to {url}: {e}")

# --- HELPER: MEMBERSHIP CHECK ---

async def check_project_access(project_id: int, user_id: int, db: AsyncSession) -> bool:
    """Check if the user is the owner or a member of the project."""
    project_stmt = select(Project).where(Project.id == project_id, Project.is_active == True)
    project_res = await db.execute(project_stmt)
    project = project_res.scalar_one_or_none()
    if not project:
        return False
    
    if project.owner_id == user_id:
        return True
        
    member_stmt = select(ProjectMember).where(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    )
    member_res = await db.execute(member_stmt)
    return member_res.scalar_one_or_none() is not None

# --- ISSUE CRUD ---

@router.post("/projects/{pid}/issues", response_model=IssueResponse, status_code=status.HTTP_201_CREATED)
async def create_issue(
    pid: int,
    issue_in: IssueCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new issue.
    - Resolves priority using rule-based/ML Priority Classifier if not provided.
    - Checks for potential duplicates using Duplicate Detector.
    - Invalidates the Redis cache for this project.
    """
    # Check access
    has_access = await check_project_access(pid, current_user.id, db)
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this project"
        )

    # Auto-resolve priority if omitted
    priority = issue_in.priority
    confidence = None
    if not priority:
        classifier = request.app.state.priority_classifier
        pred_priority_str, pred_confidence = classifier.predict(issue_in.title, issue_in.description or "")
        priority = IssuePriority(pred_priority_str)
        confidence = float(pred_confidence)

    # Initialize issue model
    new_issue = Issue(
        title=issue_in.title,
        description=issue_in.description,
        status=issue_in.status or IssueStatus.TODO,
        priority=priority,
        priority_confidence=confidence,
        project_id=pid,
        assignee_id=issue_in.assignee_id
    )
    db.add(new_issue)
    await db.flush()

    # Log audit
    await log_audit(
        db=db,
        action="create",
        entity_type="issue",
        entity_id=new_issue.id,
        user_id=current_user.id,
        new_value=json.dumps({
            "title": new_issue.title,
            "status": new_issue.status.value,
            "priority": new_issue.priority.value
        })
    )

    # Check for duplicates among active issues in project
    stmt = select(Issue).where(Issue.project_id == pid, Issue.is_active == True, Issue.id != new_issue.id)
    res = await db.execute(stmt)
    existing_issues = res.scalars().all()

    detector = request.app.state.duplicate_detector
    similar_ids = detector.detect(new_issue.title, new_issue.description or "", existing_issues)
    duplicate_warning = len(similar_ids) > 0

    # Commit changes
    await db.commit()
    await db.refresh(new_issue)

    # Invalidate cache
    await invalidate_project_cache(pid)

    return IssueResponse(
        id=new_issue.id,
        title=new_issue.title,
        description=new_issue.description,
        status=new_issue.status,
        priority=new_issue.priority,
        project_id=new_issue.project_id,
        assignee_id=new_issue.assignee_id,
        created_at=new_issue.created_at,
        closed_at=new_issue.closed_at,
        is_active=new_issue.is_active,
        priority_confidence=new_issue.priority_confidence,
        duplicate_warning=duplicate_warning,
        similar_issues=similar_ids
    )

@router.get("/projects/{pid}/issues", response_model=List[IssueResponse])
async def list_issues(
    pid: int,
    status: Optional[IssueStatus] = None,
    priority: Optional[IssuePriority] = None,
    page: int = 1,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List issues for a project. Supports filtering, pagination, and caches results in Redis for 60s.
    """
    has_access = await check_project_access(pid, current_user.id, db)
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this project"
        )

    # Caching check
    cache_key = f"issues:project:{pid}:status:{status}:priority:{priority}:page:{page}:limit:{limit}"
    cached = await get_cache(cache_key)
    if cached:
        # Load from cache
        try:
            return json.loads(cached)
        except Exception:
            pass

    # Build DB Query
    stmt = select(Issue).where(Issue.project_id == pid, Issue.is_active == True)
    if status:
        stmt = stmt.where(Issue.status == status)
    if priority:
        stmt = stmt.where(Issue.priority == priority)
    
    # Paginate
    offset = (page - 1) * limit
    stmt = stmt.order_by(Issue.id.desc()).offset(offset).limit(limit)

    res = await db.execute(stmt)
    issues = res.scalars().all()

    # Format list output
    result_list = []
    for issue in issues:
        result_list.append({
            "id": issue.id,
            "title": issue.title,
            "description": issue.description,
            "status": issue.status.value,
            "priority": issue.priority.value,
            "project_id": issue.project_id,
            "assignee_id": issue.assignee_id,
            "created_at": issue.created_at.isoformat(),
            "closed_at": issue.closed_at.isoformat() if issue.closed_at else None,
            "is_active": issue.is_active,
            "priority_confidence": issue.priority_confidence,
            "duplicate_warning": False, # calculated on detail view
            "similar_issues": []
        })

    # Cache for 60 seconds
    await set_cache(cache_key, json.dumps(result_list), 60)
    return result_list

@router.get("/issues/{id}", response_model=IssueDetailResponse)
async def get_issue(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve single issue, including open comments count.
    """
    stmt = select(Issue).where(Issue.id == id, Issue.is_active == True)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    # Check access
    has_access = await check_project_access(issue.project_id, current_user.id, db)
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # Query comments count
    comment_stmt = select(func.count(Comment.id)).where(Comment.issue_id == id)
    comment_res = await db.execute(comment_stmt)
    comments_count = comment_res.scalar() or 0

    return IssueDetailResponse(
        id=issue.id,
        title=issue.title,
        description=issue.description,
        status=issue.status,
        priority=issue.priority,
        project_id=issue.project_id,
        assignee_id=issue.assignee_id,
        created_at=issue.created_at,
        closed_at=issue.closed_at,
        is_active=issue.is_active,
        priority_confidence=issue.priority_confidence,
        comments_count=comments_count
    )

@router.patch("/issues/{id}", response_model=IssueResponse)
async def update_issue(
    id: int,
    issue_in: IssueUpdate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Partially update an issue.
    - Logs status change transitions in audit log.
    - If status changes to DONE, triggers project webhook dispatch in background.
    - Invalidates project cache.
    """
    stmt = select(Issue).where(Issue.id == id, Issue.is_active == True)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    # Check access
    has_access = await check_project_access(issue.project_id, current_user.id, db)
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    old_status = issue.status
    old_val = json.dumps({"title": issue.title, "status": issue.status.value, "priority": issue.priority.value, "assignee_id": issue.assignee_id})

    # Apply updates
    if issue_in.title is not None:
        issue.title = issue_in.title
    if issue_in.description is not None:
        issue.description = issue_in.description
    if issue_in.status is not None:
        issue.status = issue_in.status
        # Update closed_at if transitioning to DONE
        if issue_in.status == IssueStatus.DONE and old_status != IssueStatus.DONE:
            issue.closed_at = datetime.utcnow()
        elif issue_in.status != IssueStatus.DONE:
            issue.closed_at = None
    if issue_in.priority is not None:
        issue.priority = issue_in.priority
    if issue_in.assignee_id is not None:
        # Check that assignee exists
        if issue_in.assignee_id != 0: # 0 represents clearing assignee
            user_stmt = select(User).where(User.id == issue_in.assignee_id)
            user_res = await db.execute(user_stmt)
            if not user_res.scalar_one_or_none():
                raise HTTPException(status_code=400, detail="Assignee user not found")
            issue.assignee_id = issue_in.assignee_id
        else:
            issue.assignee_id = None

    new_val = json.dumps({"title": issue.title, "status": issue.status.value, "priority": issue.priority.value, "assignee_id": issue.assignee_id})

    # Log audit if changes made
    if old_val != new_val:
        await log_audit(
            db=db,
            action="update",
            entity_type="issue",
            entity_id=issue.id,
            user_id=current_user.id,
            old_value=old_val,
            new_value=new_val
        )

    # Webhook triggers if status changed to DONE
    if issue.status == IssueStatus.DONE and old_status != IssueStatus.DONE:
        # Fetch registered webhooks for project
        webhook_stmt = select(Webhook).where(
            Webhook.project_id == issue.project_id,
            Webhook.event_type == WebhookEventType.ISSUE_DONE
        )
        webhook_res = await db.execute(webhook_stmt)
        webhooks = webhook_res.scalars().all()
        urls = [w.url for w in webhooks]
        if urls:
            background_tasks.add_task(
                trigger_webhooks_bg,
                urls,
                "issue.done",
                issue.id,
                issue.title
            )

    await db.commit()
    await db.refresh(issue)

    # Invalidate cache
    await invalidate_project_cache(issue.project_id)

    return issue

@router.delete("/issues/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_issue(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Soft delete an issue (is_active = False).
    """
    stmt = select(Issue).where(Issue.id == id, Issue.is_active == True)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    # Check access
    has_access = await check_project_access(issue.project_id, current_user.id, db)
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    issue.is_active = False

    await log_audit(
        db=db,
        action="delete",
        entity_type="issue",
        entity_id=issue.id,
        user_id=current_user.id,
        old_value=json.dumps({"is_active": True}),
        new_value=json.dumps({"is_active": False})
    )

    await db.commit()

    # Invalidate cache
    await invalidate_project_cache(issue.project_id)
    return

# --- SPECIAL ML / AI ENDPOINTS ---

@router.get("/issues/{id}/similar", response_model=List[IssueResponse])
async def get_similar_issues(
    id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Query similar/duplicate issues on demand.
    """
    stmt = select(Issue).where(Issue.id == id, Issue.is_active == True)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    has_access = await check_project_access(issue.project_id, current_user.id, db)
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # Fetch other active issues in project
    other_stmt = select(Issue).where(
        Issue.project_id == issue.project_id,
        Issue.is_active == True,
        Issue.id != issue.id
    )
    other_res = await db.execute(other_stmt)
    existing_issues = other_res.scalars().all()

    detector = request.app.state.duplicate_detector
    similar_ids = detector.detect(issue.title, issue.description or "", existing_issues)

    # Fetch full issue objects for results
    if not similar_ids:
        return []

    stmt_similar = select(Issue).where(Issue.id.in_(similar_ids))
    res_similar = await db.execute(stmt_similar)
    return res_similar.scalars().all()

@router.post("/issues/{id}/summarise")
@limiter.limit("10/minute")
async def summarise_issue(
    id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Summarise issue title and description using LLM (Anthropic API).
    Rate limited to 10 requests per minute.
    """
    stmt = select(Issue).where(Issue.id == id, Issue.is_active == True)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()

    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found"
        )

    has_access = await check_project_access(issue.project_id, current_user.id, db)
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    summary = await summarise(issue.title, issue.description or "")
    return {"summary": summary}
