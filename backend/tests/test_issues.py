import pytest
from httpx import AsyncClient
from sqlalchemy import select
from backend.models import Issue, User, Project, IssueStatus, IssuePriority

@pytest.mark.asyncio
async def test_issues_crud(client: AsyncClient, test_user: User, auth_headers: dict):
    # 1. Setup: Create project first
    proj_res = await client.post("/api/v1/projects", json={"name": "Issues Project"}, headers=auth_headers)
    proj_id = proj_res.json()["id"]

    # 2. Create Issue with explicit priority
    issue_payload = {
        "title": "Fix login crash",
        "description": "App crashes when entering spaces in email",
        "status": "TODO",
        "priority": "HIGH",
        "assignee_id": test_user.id
    }
    create_res = await client.post(f"/api/v1/projects/{proj_id}/issues", json=issue_payload, headers=auth_headers)
    assert create_res.status_code == 201
    
    issue_data = create_res.json()
    assert issue_data["title"] == "Fix login crash"
    assert issue_data["priority"] == "HIGH"
    assert issue_data["project_id"] == proj_id
    assert issue_data["assignee_id"] == test_user.id
    issue_id = issue_data["id"]

    # 3. Retrieve single issue
    get_res = await client.get(f"/api/v1/issues/{issue_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["comments_count"] == 0
    assert get_res.json()["assignee_id"] == test_user.id

    # 4. List and filter issues (mocking cache misses/hits)
    list_res = await client.get(f"/api/v1/projects/{proj_id}/issues?status=TODO", headers=auth_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["id"] == issue_id

    # 5. Patch Issue (e.g. status transition to DONE)
    patch_payload = {
        "status": "DONE"
    }
    patch_res = await client.patch(f"/api/v1/issues/{issue_id}", json=patch_payload, headers=auth_headers)
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "DONE"
    assert patch_res.json()["closed_at"] is not None

    # 6. Soft Delete Issue
    del_res = await client.delete(f"/api/v1/issues/{issue_id}", headers=auth_headers)
    assert del_res.status_code == 204

    # Issue detail should now return 404
    after_del_res = await client.get(f"/api/v1/issues/{issue_id}", headers=auth_headers)
    assert after_del_res.status_code == 404

@pytest.mark.asyncio
async def test_issue_assignment(client: AsyncClient, test_user: User, auth_headers: dict):
    # 1. Create a project
    proj_res = await client.post("/api/v1/projects", json={"name": "Assignment Test Project"}, headers=auth_headers)
    proj_id = proj_res.json()["id"]

    # 2. Create ticket WITHOUT an assignee (unassigned status)
    payload = {
        "title": "Clean up log files",
        "description": "Remove temp build files on exit",
        "status": "TODO"
    }
    create_res = await client.post(f"/api/v1/projects/{proj_id}/issues", json=payload, headers=auth_headers)
    assert create_res.status_code == 201
    
    issue_data = create_res.json()
    assert issue_data["assignee_id"] is None  # Confirmed unassigned
    issue_id = issue_data["id"]

    # 3. Explicitly assign ticket to our test user via PATCH update
    patch_payload = {
        "assignee_id": test_user.id
    }
    patch_res = await client.patch(f"/api/v1/issues/{issue_id}", json=patch_payload, headers=auth_headers)
    assert patch_res.status_code == 200
    assert patch_res.json()["assignee_id"] == test_user.id  # Confirmed successfully assigned
