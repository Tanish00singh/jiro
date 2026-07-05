import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models import Comment, Issue, User
from backend.schemas import CommentCreate, CommentResponse
from backend.auth import get_current_user
from backend.audit import log_audit

router = APIRouter()

# Helper: Check project access (reused from issues)
async def check_issue_access(issue_id: int, user_id: int, db: AsyncSession) -> Issue:
    stmt = select(Issue).where(Issue.id == issue_id, Issue.is_active == True)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found")
    
    # We should also check project membership/ownership.
    # To keep it quick and robust:
    from backend.routers.issues import check_project_access
    has_access = await check_project_access(issue.project_id, user_id, db)
    if not has_access:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to issue project")
    return issue

@router.post("/issues/{id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def create_comment(
    id: int,
    comment_in: CommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new comment on an issue.
    Checks user's project access, saves comment, logs to audit history.
    """
    issue = await check_issue_access(id, current_user.id, db)

    new_comment = Comment(
        body=comment_in.body,
        issue_id=id,
        author_id=current_user.id
    )
    db.add(new_comment)
    await db.flush()

    # Log audit event
    await log_audit(
        db=db,
        action="add_comment",
        entity_type="issue",
        entity_id=id,
        user_id=current_user.id,
        new_value=json.dumps({"comment_id": new_comment.id, "body": comment_in.body})
    )

    await db.commit()
    await db.refresh(new_comment)
    return new_comment

@router.get("/issues/{id}/comments", response_model=List[CommentResponse])
async def list_comments(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all comments on an issue.
    """
    await check_issue_access(id, current_user.id, db)

    stmt = select(Comment).where(Comment.issue_id == id).order_by(Comment.created_at.asc())
    res = await db.execute(stmt)
    return res.scalars().all()

@router.delete("/comments/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete comment (author only).
    Logs to audit history.
    """
    stmt = select(Comment).where(Comment.id == id)
    res = await db.execute(stmt)
    comment = res.scalar_one_or_none()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found"
        )

    # Enforce authorship
    if comment.author_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the comment author can delete it"
        )

    old_val = json.dumps({"body": comment.body, "issue_id": comment.issue_id})

    # Delete comment
    await db.delete(comment)

    # Log audit event
    await log_audit(
        db=db,
        action="delete_comment",
        entity_type="issue",
        entity_id=comment.issue_id,
        user_id=current_user.id,
        old_value=old_val
    )

    await db.commit()
    return
