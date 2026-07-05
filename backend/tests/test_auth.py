import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models import User, UserRole

@pytest.mark.asyncio
async def test_register_user(client: AsyncClient, db: AsyncSession):
    # Test registration succeeds
    payload = {
        "email": "newuser@example.com",
        "password": "securepassword",
        "full_name": "New User"
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert data["full_name"] == "New User"
    assert "id" in data
    assert data["role"] == "admin" # First user registered becomes Admin in our code

    # Verify user exists in DB
    result = await db.execute(select(User).where(User.email == "newuser@example.com"))
    user = result.scalar_one_or_none()
    assert user is not None
    assert user.full_name == "New User"

@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, test_user: User):
    # Test duplicate email registration fails with 400
    payload = {
        "email": "testdev@example.com", # Already created by test_user fixture
        "password": "somepassword",
        "full_name": "Duplicate User"
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"

@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, test_user: User):
    # Test login succeeds with correct password
    payload = {
        "username": "testdev@example.com",
        "password": "testpassword123"
    }
    response = await client.post("/api/v1/auth/login", data=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, test_user: User):
    # Test login fails with 401 on incorrect password
    payload = {
        "username": "testdev@example.com",
        "password": "wrongpassword"
    }
    response = await client.post("/api/v1/auth/login", data=payload)
    assert response.status_code == 401
    assert "Incorrect email or password" in response.json()["detail"]

@pytest.mark.asyncio
async def test_get_me_authorized(client: AsyncClient, test_user: User, auth_headers: dict):
    # Test fetching user profile succeeds with auth headers
    response = await client.get("/api/v1/users/me", headers=auth_headers)
    assert response.status_code == 200
    
    data = response.json()
    assert data["email"] == "testdev@example.com"
    assert data["full_name"] == "Test Developer"

@pytest.mark.asyncio
async def test_get_me_unauthorized(client: AsyncClient):
    # Test fetching profile fails with 401 without auth headers
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert "Not authenticated" in response.json()["detail"]
