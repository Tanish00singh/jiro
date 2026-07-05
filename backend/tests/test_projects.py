import pytest
from httpx import AsyncClient
from sqlalchemy import select
from backend.models import Project, ProjectMember, User

@pytest.mark.asyncio
async def test_project_crud(client: AsyncClient, test_user: User, auth_headers: dict):
    # 1. Create project
    payload = {
        "name": "Test Project",
        "description": "Project for unit testing"
    }
    response = await client.post("/api/v1/projects", json=payload, headers=auth_headers)
    assert response.status_code == 201
    proj_data = response.json()
    assert proj_data["name"] == "Test Project"
    assert proj_data["owner_id"] == test_user.id
    proj_id = proj_data["id"]

    # 2. Get projects list (should include the new project)
    list_response = await client.get("/api/v1/projects", headers=auth_headers)
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1
    assert list_response.json()[0]["id"] == proj_id

    # 3. Get single project detail
    detail_response = await client.get(f"/api/v1/projects/{proj_id}", headers=auth_headers)
    assert detail_response.status_code == 200
    assert detail_response.json()["open_issues_count"] == 0

    # 4. Update project details
    update_payload = {
        "name": "Updated Project Name",
        "description": "Updated description"
    }
    update_response = await client.put(f"/api/v1/projects/{proj_id}", json=update_payload, headers=auth_headers)
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated Project Name"

    # 5. Soft delete project
    delete_response = await client.delete(f"/api/v1/projects/{proj_id}", headers=auth_headers)
    assert delete_response.status_code == 204

    # Get project should now return 404
    after_delete_res = await client.get(f"/api/v1/projects/{proj_id}", headers=auth_headers)
    assert after_delete_res.status_code == 404

@pytest.mark.asyncio
async def test_update_project_non_owner(client: AsyncClient, test_user: User, test_admin: User, auth_headers: dict, admin_auth_headers: dict):
    # Admin creates a project
    payload = {
        "name": "Admin Project",
        "description": "Admin owned"
    }
    response = await client.post("/api/v1/projects", json=payload, headers=admin_auth_headers)
    assert response.status_code == 201
    proj_id = response.json()["id"]

    # Member attempts to update it -> should fail with 403
    update_payload = {
        "name": "Hacked Name",
        "description": "Unpermitted attempt"
    }
    update_res = await client.put(f"/api/v1/projects/{proj_id}", json=update_payload, headers=auth_headers)
    assert update_res.status_code == 403
    assert "owner can update" in update_res.json()["detail"]

@pytest.mark.asyncio
async def test_project_csv_export(client: AsyncClient, test_user: User, auth_headers: dict):
    # Create project
    response = await client.post("/api/v1/projects", json={"name": "CSV Project"}, headers=auth_headers)
    proj_id = response.json()["id"]

    # Export CSV
    export_res = await client.get(f"/api/v1/projects/{proj_id}/export.csv", headers=auth_headers)
    assert export_res.status_code == 200
    assert export_res.headers["content-type"] == "text/csv; charset=utf-8"
    assert "attachment; filename=" in export_res.headers["content-disposition"]
    
    csv_content = export_res.text
    assert "id,title,status,priority,assignee,created_at" in csv_content
