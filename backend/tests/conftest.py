"""
VYDRAX Backend — Pytest Shared Fixtures
Provides in-memory database, async HTTP client, seeded users, auth tokens,
and test location/camera records for all test modules.
"""
from __future__ import annotations

import pytest
import pytest_asyncio
import httpx
from datetime import timedelta

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.security import get_password_hash, create_access_token
from app.core.dependencies import get_db
from app.database.session import Base
from app.main import app
from app.models.user import Role, User
from app.models.organisation import Organisation, Location
from app.models.camera import Camera, CameraType, CameraStatus

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

ROLES = [
    "super_administrator",
    "security_administrator",
    "surveillance_operator",
    "emergency_response_operator",
    "organisation_manager",
    "read_only_analyst",
]

# One plaintext password for every test user — matches bcrypt hash below.
_TEST_PASSWORD = "TestPass@123"


# ---------------------------------------------------------------------------
# Engine & session fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="function")
async def engine():
    """In-memory SQLite async engine scoped to one test function."""
    eng = create_async_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        echo=False,
    )
    async with eng.begin() as conn:
        # Import all models so metadata is fully populated before create_all.
        import app.models  # noqa: F401
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture(scope="function")
async def db(engine) -> AsyncSession:
    """Yield an AsyncSession bound to the in-memory test engine."""
    factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with factory() as session:
        yield session


# ---------------------------------------------------------------------------
# Async HTTP client — overrides get_db with the test session
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="function")
async def client(db: AsyncSession) -> httpx.AsyncClient:
    """
    Async test client for the VYDRAX FastAPI app.
    The app's `get_db` dependency is overridden to supply the test session so
    all HTTP requests share the same in-memory database as the test.

    httpx 0.28+ removed the `app=` shorthand; use ASGITransport explicitly.
    """
    from httpx._transports.asgi import ASGITransport

    async def _override_get_db():
        yield db

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Role fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="function")
async def roles(db: AsyncSession) -> dict[str, Role]:
    """
    Create all six system roles and return a dict keyed by role name.
    """
    role_objects: dict[str, Role] = {}
    for name in ROLES:
        role = Role(
            name=name,
            description=f"{name} role",
            is_system=True,
            permissions={},
        )
        db.add(role)
        role_objects[name] = role
    await db.commit()
    for role in role_objects.values():
        await db.refresh(role)
    return role_objects


# ---------------------------------------------------------------------------
# Seeded test-user fixtures (one per role)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="function")
async def test_users(db: AsyncSession, roles: dict[str, Role]) -> dict[str, User]:
    """
    Create one active User for every role.
    Returns a dict keyed by role name, e.g. ``test_users["super_administrator"]``.
    """
    hashed = get_password_hash(_TEST_PASSWORD)
    user_objects: dict[str, User] = {}
    for role_name, role in roles.items():
        slug = role_name.replace("_", "")  # e.g. "superadministrator"
        user = User(
            email=f"{slug}@vydrax.test",
            username=slug,
            full_name=f"Test {role_name.replace('_', ' ').title()}",
            hashed_password=hashed,
            role_id=role.id,
            is_active=True,
        )
        db.add(user)
        user_objects[role_name] = user
    await db.commit()
    for user in user_objects.values():
        await db.refresh(user)
    return user_objects


# ---------------------------------------------------------------------------
# Individual role-scoped user conveniences
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="function")
async def super_admin_user(test_users: dict[str, User]) -> User:
    return test_users["super_administrator"]


@pytest_asyncio.fixture(scope="function")
async def security_admin_user(test_users: dict[str, User]) -> User:
    return test_users["security_administrator"]


@pytest_asyncio.fixture(scope="function")
async def operator_user(test_users: dict[str, User]) -> User:
    return test_users["surveillance_operator"]


@pytest_asyncio.fixture(scope="function")
async def emergency_user(test_users: dict[str, User]) -> User:
    return test_users["emergency_response_operator"]


@pytest_asyncio.fixture(scope="function")
async def org_manager_user(test_users: dict[str, User]) -> User:
    return test_users["organisation_manager"]


@pytest_asyncio.fixture(scope="function")
async def analyst_user(test_users: dict[str, User]) -> User:
    return test_users["read_only_analyst"]


# ---------------------------------------------------------------------------
# Auth token fixtures (one per role)
# ---------------------------------------------------------------------------


def _make_token(user: User, role_name: str) -> str:
    """Create a JWT for the given user using the shared token factory."""
    return create_access_token(
        data={"sub": user.id, "role": role_name},
        expires_delta=timedelta(minutes=60),
    )


@pytest.fixture(scope="function")
def super_admin_token(super_admin_user: User) -> str:
    return _make_token(super_admin_user, "super_administrator")


@pytest.fixture(scope="function")
def security_admin_token(security_admin_user: User) -> str:
    return _make_token(security_admin_user, "security_administrator")


@pytest.fixture(scope="function")
def operator_token(operator_user: User) -> str:
    return _make_token(operator_user, "surveillance_operator")


@pytest.fixture(scope="function")
def emergency_token(emergency_user: User) -> str:
    return _make_token(emergency_user, "emergency_response_operator")


@pytest.fixture(scope="function")
def org_manager_token(org_manager_user: User) -> str:
    return _make_token(org_manager_user, "organisation_manager")


@pytest.fixture(scope="function")
def analyst_token(analyst_user: User) -> str:
    return _make_token(analyst_user, "read_only_analyst")


# Convenience mapping: role name -> bearer header value
@pytest.fixture(scope="function")
def auth_headers(
    super_admin_token: str,
    security_admin_token: str,
    operator_token: str,
    emergency_token: str,
    org_manager_token: str,
    analyst_token: str,
) -> dict[str, dict[str, str]]:
    """
    Dict of ``{"Authorization": "Bearer <token>"}`` headers keyed by role name.

    Usage::

        async def test_something(client, auth_headers):
            resp = await client.get("/api/...", headers=auth_headers["super_administrator"])
    """
    return {
        "super_administrator": {"Authorization": f"Bearer {super_admin_token}"},
        "security_administrator": {"Authorization": f"Bearer {security_admin_token}"},
        "surveillance_operator": {"Authorization": f"Bearer {operator_token}"},
        "emergency_response_operator": {"Authorization": f"Bearer {emergency_token}"},
        "organisation_manager": {"Authorization": f"Bearer {org_manager_token}"},
        "read_only_analyst": {"Authorization": f"Bearer {analyst_token}"},
    }


# ---------------------------------------------------------------------------
# Test organisation, location, and camera fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="function")
async def test_organisation(db: AsyncSession) -> Organisation:
    """A minimal Organisation record for use in location/camera tests."""
    org = Organisation(
        name="VYDRAX Test Organisation",
        description="Automated test tenant",
        city="Test City",
        country="Testland",
    )
    db.add(org)
    await db.commit()
    await db.refresh(org)
    return org


@pytest_asyncio.fixture(scope="function")
async def test_location(db: AsyncSession, test_organisation: Organisation) -> Location:
    """A test Location attached to the test organisation."""
    loc = Location(
        name="Test Facility Alpha",
        description="Primary test location",
        address="1 Test Street, Test City",
        latitude=51.5074,
        longitude=-0.1278,
        organisation_id=test_organisation.id,
        location_type="FACILITY",
        is_active=True,
    )
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    return loc


@pytest_asyncio.fixture(scope="function")
async def test_camera(db: AsyncSession, test_location: Location) -> Camera:
    """A test Camera attached to the test location."""
    cam = Camera(
        name="Test Camera 01",
        description="Main entrance camera — test",
        location_id=test_location.id,
        camera_type=CameraType.IP,
        stream_url="rtsp://test.local/stream1",
        status=CameraStatus.ONLINE,
        resolution="1920x1080",
        fps=30,
        is_recording=False,
    )
    db.add(cam)
    await db.commit()
    await db.refresh(cam)
    return cam
