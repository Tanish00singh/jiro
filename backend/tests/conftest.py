import asyncio
from typing import AsyncGenerator, Generator
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool

from backend.config import settings
from backend.database import get_db
from backend.models import Base, User, UserRole
from backend.main import app
from backend.auth import hash_password
from backend.ml import PriorityClassifier, DuplicateDetector

# Use the test database URL from settings
TEST_DATABASE_URL = settings.TEST_DATABASE_URL

# Create async engine for test database
engine = create_async_engine(
    TEST_DATABASE_URL,
    poolclass=NullPool,
    future=True
)

TestingSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an instance of the default event loop for each test case."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_db():
    """Create the test database tables and drop them when the session is done."""
    # Pre-populate ML state on app to avoid AttributeError
    app.state.priority_classifier = PriorityClassifier()
    app.state.duplicate_detector = DuplicateDetector()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest_asyncio.fixture
async def db() -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated database session per test case."""
    async with TestingSessionLocal() as session:
        transaction = await session.begin()
        try:
            yield session
        finally:
            try:
                # Safely rollback only if transaction is still active
                if transaction.is_active:
                    await transaction.rollback()
            except Exception:
                pass
            await session.close()

@pytest_asyncio.fixture(autouse=True)
async def clean_db(db: AsyncSession):
    """
    Clean up database rows after each test run to ensure strict isolation.
    Necessary because routers explicitly commit transaction writes.
    """
    yield
    # Delete rows in reverse order to respect foreign key constraints
    for table in reversed(Base.metadata.sorted_tables):
        await db.execute(table.delete())
    await db.commit()

@pytest_asyncio.fixture(autouse=True)
async def override_get_db(db: AsyncSession):
    """Override the FastAPI get_db dependency injection."""
    app.dependency_overrides[get_db] = lambda: db
    yield
    app.dependency_overrides.pop(get_db, None)

@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Provide an asynchronous HTTP client for testing endpoints."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

@pytest_asyncio.fixture
async def test_user(db: AsyncSession) -> User:
    """Create a default user fixture in the test database."""
    user = User(
        email="testdev@example.com",
        hashed_password=hash_password("testpassword123"),
        full_name="Test Developer",
        role=UserRole.MEMBER
    )
    db.add(user)
    await db.flush()
    return user

@pytest_asyncio.fixture
async def test_admin(db: AsyncSession) -> User:
    """Create an admin user fixture in the test database."""
    admin = User(
        email="testadmin@example.com",
        hashed_password=hash_password("adminpassword123"),
        full_name="Test Admin",
        role=UserRole.ADMIN
    )
    db.add(admin)
    await db.flush()
    return admin

@pytest.fixture
def auth_headers() -> dict:
    """Helper fixture to create access token headers."""
    from backend.auth import create_access_token
    token = create_access_token(data={"sub": "testdev@example.com"})
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def admin_auth_headers() -> dict:
    """Helper fixture to create admin access token headers."""
    from backend.auth import create_access_token
    token = create_access_token(data={"sub": "testadmin@example.com"})
    return {"Authorization": f"Bearer {token}"}
