from datetime import datetime, date
from typing import List, Optional
from pydantic import BaseModel, EmailStr, ConfigDict, Field
from backend.models import UserRole, IssueStatus, IssuePriority, WebhookEventType, SprintStatus

# Health Schema
class HealthResponse(BaseModel):
    db: str
    redis: str

# Token Schemas
class TokenResponse(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

# User Schemas
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: str = Field(..., min_length=1)

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Project Member Schemas
class ProjectMemberAdd(BaseModel):
    user_id: int

# Project Schemas
class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None

class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    owner_id: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ProjectDetailResponse(ProjectResponse):
    open_issues_count: int = 0

    model_config = ConfigDict(from_attributes=True)

# Issue Schemas
class IssueCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    status: Optional[IssueStatus] = IssueStatus.TODO
    priority: Optional[IssuePriority] = None # Auto-priority if omitted
    assignee_id: Optional[int] = None

class IssueUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[IssueStatus] = None
    priority: Optional[IssuePriority] = None
    assignee_id: Optional[int] = None
    is_active: Optional[bool] = None

class IssueResponse(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    status: IssueStatus
    priority: IssuePriority
    project_id: int
    assignee_id: Optional[int] = None
    created_at: datetime
    closed_at: Optional[datetime] = None
    is_active: bool
    priority_confidence: Optional[float] = None
    duplicate_warning: Optional[bool] = None
    similar_issues: Optional[List[int]] = None # IDs of similar issues

    model_config = ConfigDict(from_attributes=True)

class IssueDetailResponse(IssueResponse):
    comments_count: int = 0

    model_config = ConfigDict(from_attributes=True)

# Comment Schemas
class CommentCreate(BaseModel):
    body: str = Field(..., min_length=1)

class CommentResponse(BaseModel):
    id: int
    body: str
    issue_id: int
    author_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Webhook Schemas
class WebhookCreate(BaseModel):
    url: str = Field(..., min_length=1)
    event_type: WebhookEventType

class WebhookResponse(BaseModel):
    id: int
    project_id: int
    url: str
    event_type: WebhookEventType

    model_config = ConfigDict(from_attributes=True)

# Sprint Schemas
class SprintCreate(BaseModel):
    name: str = Field(..., min_length=1)
    start_date: datetime
    end_date: datetime

class SprintResponse(BaseModel):
    id: int
    name: str
    project_id: int
    start_date: datetime
    end_date: datetime
    status: SprintStatus

    model_config = ConfigDict(from_attributes=True)

# Audit Log Schema
class AuditLogResponse(BaseModel):
    id: int
    action: str
    entity_type: str
    entity_id: int
    user_id: Optional[int] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)
