import pytest
from httpx import AsyncClient
from sqlalchemy import select
from backend.models import User, Project, Issue, AuditLog

@pytest.mark.asyncio
async def test_status_change_creates_audit_log(client: AsyncClient, test_user: User, auth_headers: dict, db):
    # 1. Setup: Create project and issue
    proj_res = await client.post("/api/v1/projects", json={"name": "Audit Test Project"}, headers=auth_headers)
    proj_id = proj_res.json()["id"]

    issue_payload = {
        "title": "Unoptimized query",
        "description": "Analytics workload query is slow",
        "status": "TODO",
        "priority": "MEDIUM"
    }
    create_res = await client.post(f"/api/v1/projects/{proj_id}/issues", json=issue_payload, headers=auth_headers)
    issue_id = create_res.json()["id"]

    # 2. Modify issue status to DONE (which triggers status change logging)
    patch_payload = {
        "status": "DONE"
    }
    patch_res = await client.patch(f"/api/v1/issues/{issue_id}", json=patch_payload, headers=auth_headers)
    assert patch_res.status_code == 200

    # 3. Query audit logs in DB to verify the log exists
    stmt = select(AuditLog).where(AuditLog.entity_type == "issue", AuditLog.entity_id == issue_id).order_by(AuditLog.id.desc())
    res = await db.execute(stmt)
    logs = res.scalars().all()

    assert len(logs) > 0
    # The last log should be the "update" action representing status change transition
    assert logs[0].action == "update"
    assert "DONE" in logs[0].new_value
    assert "TODO" in logs[0].old_value
    assert logs[0].user_id == test_user.id
