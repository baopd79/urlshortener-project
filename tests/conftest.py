import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

import app.models  # noqa: F401 — registers all table models with SQLModel.metadata
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_analytics_service
from app.core.redis import connect_redis, disconnect_redis, get_redis
from app.main import app
from app.services.analytics import AnalyticsService


def get_test_database_url() -> str:
    database_url = settings.test_database_url or settings.database_url
    database_name = make_url(database_url).database or ""
    if "test" not in database_name.lower():
        raise RuntimeError(
            "Refusing to run destructive tests against a non-test database. "
            "Set TEST_DATABASE_URL to a database whose name contains 'test'."
        )
    return database_url


# NullPool: fresh connection per request — avoids "Future attached to a different loop"
test_engine = create_async_engine(get_test_database_url(), poolclass=NullPool)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    """Create all tables once per session. Requires Docker postgres running."""
    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)


@pytest_asyncio.fixture(autouse=True)
async def clean_tables():
    """Truncate all tables between tests."""
    yield
    async with test_engine.begin() as conn:
        for table in reversed(SQLModel.metadata.sorted_tables):
            await conn.execute(table.delete())


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_redis():
    """Connect Redis once per session. ASGITransport does not run ASGI lifespan."""
    await connect_redis()
    yield
    await disconnect_redis()


@pytest_asyncio.fixture(autouse=True)
async def clean_redis():
    """Delete url:* keys between tests."""
    yield
    r = get_redis()
    keys = await r.keys("url:*")
    if keys:
        await r.delete(*keys)


@pytest.fixture
def redis_client():
    return get_redis()


@pytest_asyncio.fixture
async def client():
    async def override_get_db():
        async with TestSessionLocal() as session:
            yield session

    def override_get_analytics_service():
        return AnalyticsService(TestSessionLocal)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_analytics_service] = override_get_analytics_service
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def db_session():
    async with TestSessionLocal() as session:
        yield session
