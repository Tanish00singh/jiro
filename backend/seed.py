import asyncio
import random
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from backend.database import engine, async_session
from backend.models import (
    Base,
    User,
    UserRole,
    Project,
    ProjectMember,
    Issue,
    IssueStatus,
    IssuePriority,
    Sprint,
    SprintStatus,
    sprint_issues
)
from backend.auth import hash_password

# List of typical tech issue titles for realistic seeding
TITLES = [
    "Fix memory leak in websocket connections",
    "Docker build failing on alpine image due to pip install",
    "Burndown chart starts on wrong day for active sprints",
    "CSV export crashes when issue description contains newlines",
    "Implement Google OAuth2 social login provider",
    "Analytics workload widget alignment on Firefox browser",
    "Optimize slower SQL queries on GET /api/v1/projects",
    "JWT refresh token rotation security vulnerability",
    "Missing index on issues.project_id column in alembic migration",
    "Webhook post request timeout should be configurable",
    "Add confirmation dialogue when deleting sprint",
    "Done status colour is slightly too light in dark mode",
    "Burndown percentage calculation returns float division by zero",
    "Trivial text correction in register form placeholder text",
    "Add toast alert when user is successfully invited",
    "Security headers missing from FastAPI main entrypoint",
    "Webpack chunk optimization for smaller initial bundle sizes",
    "Redis caching connection pool exhaust under stress test",
    "Rate limiting middleware blocks valid admin endpoints",
    "Add similar issues lookup helper on issue detail panel",
    "Password requirements tooltip disappears too fast",
    "Fix spelling error in onboarding guide screen",
    "Profile picture cropping fails for landscape images",
    "Audit log table lacks user identification info on soft-delete",
    "Email notification delay after ticket assignment",
    "Add keyboard navigation shortcut for board columns",
    "Export to CSV streams duplicate headers occasionally",
    "Search function ignores tickets closed before sprint start",
    "Support dark mode styling on recharts tooltip overlays",
    "SSL handshake timeout on production staging deployment",
    "Add tooltips to priority labels in issues board",
    "Welcome banner crashes for newly registered invitees",
    "Footer trademark date should increment dynamically",
    "CSS grid overlap on workload page under Safari",
    "WebSocket client disconnection crashes node worker",
    "Double charge trigger on subscription change edge case",
    "Admin management page loads very slowly under high page volume",
    "Search index corruption logs need to trigger pagerduty alerts",
    "Invalid token error shape does not conform to specification",
    "Keyboard focus trap inside add issue modal popup",
    "Add markdown guide link below issue description input",
    "Tweak padding on priority badge layouts",
    "Incorrect translation of status names in Spanish local",
    "Support custom priority configuration levels in projects",
    "Company blog feed link is broken in main dashboard",
    "Clarify warning messages on duplicate issue warning banners",
    "Button element border radius looks inconsistent on login form",
    "Spellcheck errors in register failure validation toast",
    "Enable custom field definition values on issues",
    "Burndown line overlays closed issues axis title"
]

async def seed_data():
    async with async_session() as session:
        # Check if users already exist to prevent duplicate seed execution
        stmt = select(User).limit(1)
        result = await session.execute(stmt)
        if result.scalar_one_or_none():
            print("Database already contains data. Seeding skipped.")
            return

        print("Seeding database...")

        # 1. Create Users
        admin = User(
            email="admin@jira.com",
            hashed_password=hash_password("admin123"),
            full_name="Alex Admin",
            role=UserRole.ADMIN
        )
        member1 = User(
            email="dev1@jira.com",
            hashed_password=hash_password("member123"),
            full_name="Devin Developer",
            role=UserRole.MEMBER
        )
        member2 = User(
            email="dev2@jira.com",
            hashed_password=hash_password("member123"),
            full_name="Meghan Member",
            role=UserRole.MEMBER
        )
        session.add_all([admin, member1, member2])
        await session.flush() # Generate user IDs

        # 2. Create Project
        project = Project(
            name="Jira Clone Engine",
            description="Rebuilding Jira using FastAPI, React, Redis, and ML priority/similarity analysis.",
            owner_id=admin.id
        )
        session.add(project)
        await session.flush() # Generate project ID

        # 3. Add Members to Project
        m1 = ProjectMember(project_id=project.id, user_id=member1.id)
        m2 = ProjectMember(project_id=project.id, user_id=member2.id)
        session.add_all([m1, m2])

        # 4. Create Sprints (1 active, 1 closed)
        now = datetime.now(timezone.utc)
        active_sprint = Sprint(
            name="Sprint 2 - AI Integration",
            project_id=project.id,
            start_date=now - timedelta(days=5),
            end_date=now + timedelta(days=9),
            status=SprintStatus.ACTIVE
        )
        closed_sprint = Sprint(
            name="Sprint 1 - Foundations",
            project_id=project.id,
            start_date=now - timedelta(days=20),
            end_date=now - timedelta(days=6),
            status=SprintStatus.CLOSED
        )
        session.add_all([active_sprint, closed_sprint])
        await session.flush()

        # 5. Create 50 Issues
        statuses = [IssueStatus.TODO, IssueStatus.IN_PROGRESS, IssueStatus.IN_REVIEW, IssueStatus.DONE]
        priorities = [IssuePriority.LOW, IssuePriority.MEDIUM, IssuePriority.HIGH, IssuePriority.CRITICAL]
        users = [admin.id, member1.id, member2.id, None]

        issues_created = []

        for i in range(50):
            title = TITLES[i]
            # Decide status and dates realistically
            status_choice = random.choices(statuses, weights=[30, 30, 20, 20], k=1)[0]
            priority_choice = random.choices(priorities, weights=[40, 30, 20, 10], k=1)[0]
            assignee = random.choice(users)

            # Distribute dates across last 25 days
            created_days_ago = random.randint(0, 25)
            created_at = now - timedelta(days=created_days_ago, hours=random.randint(1, 23))
            
            closed_at = None
            if status_choice == IssueStatus.DONE:
                # If closed, closed date is after created date
                closed_days_ago = random.randint(0, created_days_ago)
                closed_at = now - timedelta(days=closed_days_ago, hours=random.randint(1, 23))

            issue = Issue(
                title=title,
                description=f"This is a detailed mock description for the issue titled: {title}. It contains background info, specifications, and test conditions.",
                status=status_choice,
                priority=priority_choice,
                priority_confidence=random.uniform(0.7, 0.99),
                project_id=project.id,
                assignee_id=assignee,
                created_at=created_at,
                closed_at=closed_at,
                is_active=True
            )
            session.add(issue)
            issues_created.append((issue, created_days_ago))

        await session.flush()

        # 6. Associate Issues with Sprints
        # Sprints issues assignment based on dates
        for issue, days_ago in issues_created:
            # Sprint 1 (Foundations) issues: created 6 to 20 days ago
            if 6 <= days_ago <= 20:
                ins = sprint_issues.insert().values(sprint_id=closed_sprint.id, issue_id=issue.id)
                await session.execute(ins)
            # Sprint 2 (AI Integration) issues: created 0 to 5 days ago
            elif 0 <= days_ago <= 5:
                ins = sprint_issues.insert().values(sprint_id=active_sprint.id, issue_id=issue.id)
                await session.execute(ins)

        await session.commit()
        print("Database seeded successfully with users, project, sprints, and 50 issues!")

if __name__ == "__main__":
    asyncio.run(seed_data())
