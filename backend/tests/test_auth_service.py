"""
Unit tests for app.services.auth_service.

Verifies the five required functions:
  - get_user_by_email
  - authenticate_user
  - create_user_token
  - initiate_password_reset
  - confirm_password_reset
"""
import asyncio
from datetime import timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import create_access_token, decode_access_token, get_password_hash, verify_password
from app.database.session import Base
from app.models.user import Role, User
from app.services.auth_service import (
    authenticate_user,
    confirm_password_reset,
    create_user_token,
    get_user_by_email,
    initiate_password_reset,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine):
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def role(db: AsyncSession):
    r = Role(name="Super Administrator", description="Full access", is_system=True)
    db.add(r)
    await db.commit()
    await db.refresh(r)
    return r


@pytest_asyncio.fixture
async def test_user(db: AsyncSession, role: Role):
    user = User(
        email="admin@vydrax.demo",
        username="admin",
        full_name="Admin User",
        hashed_password=get_password_hash("Admin@123"),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@pytest_asyncio.fixture
async def inactive_user(db: AsyncSession, role: Role):
    user = User(
        email="inactive@vydrax.demo",
        username="inactive",
        full_name="Inactive User",
        hashed_password=get_password_hash("Pass@123"),
        role_id=role.id,
        is_active=False,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


# ---------------------------------------------------------------------------
# get_user_by_email
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_user_by_email_returns_user(db: AsyncSession, test_user: User):
    """Existing email returns the user with role eagerly loaded."""
    result = await get_user_by_email(db, "admin@vydrax.demo")
    assert result is not None
    assert result.id == test_user.id
    assert result.email == "admin@vydrax.demo"
    assert result.role is not None
    assert result.role.name == "Super Administrator"


@pytest.mark.asyncio
async def test_get_user_by_email_case_insensitive(db: AsyncSession, test_user: User):
    """Email lookup should be case-insensitive (lowercased)."""
    result = await get_user_by_email(db, "ADMIN@VYDRAX.DEMO")
    assert result is not None
    assert result.id == test_user.id


@pytest.mark.asyncio
async def test_get_user_by_email_strips_whitespace(db: AsyncSession, test_user: User):
    """Email lookup should strip surrounding whitespace."""
    result = await get_user_by_email(db, "  admin@vydrax.demo  ")
    assert result is not None
    assert result.id == test_user.id


@pytest.mark.asyncio
async def test_get_user_by_email_nonexistent_returns_none(db: AsyncSession):
    """Non-existent email returns None."""
    result = await get_user_by_email(db, "nobody@vydrax.demo")
    assert result is None


# ---------------------------------------------------------------------------
# authenticate_user
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_authenticate_user_valid_credentials(db: AsyncSession, test_user: User):
    """Correct email + password returns the user."""
    result = await authenticate_user(db, "admin@vydrax.demo", "Admin@123")
    assert result is not None
    assert result.id == test_user.id


@pytest.mark.asyncio
async def test_authenticate_user_wrong_password(db: AsyncSession, test_user: User):
    """Wrong password returns None."""
    result = await authenticate_user(db, "admin@vydrax.demo", "WrongPassword")
    assert result is None


@pytest.mark.asyncio
async def test_authenticate_user_nonexistent_email(db: AsyncSession):
    """Non-existent email returns None."""
    result = await authenticate_user(db, "ghost@vydrax.demo", "Admin@123")
    assert result is None


@pytest.mark.asyncio
async def test_authenticate_user_inactive_account(db: AsyncSession, inactive_user: User):
    """Inactive user returns None even with correct password."""
    result = await authenticate_user(db, "inactive@vydrax.demo", "Pass@123")
    assert result is None


# ---------------------------------------------------------------------------
# create_user_token
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_user_token_returns_valid_dict(db: AsyncSession, test_user: User):
    """Token dict contains access_token, token_type, and expires_in."""
    # Eagerly load role for create_user_token
    result = await get_user_by_email(db, test_user.email)
    token_data = create_user_token(result)
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"
    assert isinstance(token_data["expires_in"], int)
    assert token_data["expires_in"] > 0


@pytest.mark.asyncio
async def test_create_user_token_jwt_decodable(db: AsyncSession, test_user: User):
    """The generated JWT can be decoded and contains sub + role."""
    result = await get_user_by_email(db, test_user.email)
    token_data = create_user_token(result)
    decoded = decode_access_token(token_data["access_token"])
    assert decoded is not None
    assert decoded.sub == test_user.id
    assert decoded.role == "Super Administrator"


@pytest.mark.asyncio
async def test_create_user_token_expires_in_matches_config(db: AsyncSession, test_user: User):
    """expires_in equals ACCESS_TOKEN_EXPIRE_MINUTES * 60."""
    from app.core.config import settings
    result = await get_user_by_email(db, test_user.email)
    token_data = create_user_token(result)
    assert token_data["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


# ---------------------------------------------------------------------------
# initiate_password_reset
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_initiate_password_reset_existing_user(db: AsyncSession, test_user: User):
    """Reset token is generated for an existing user."""
    token = await initiate_password_reset(db, "admin@vydrax.demo")
    assert token is not None
    assert isinstance(token, str)
    assert len(token) > 0


@pytest.mark.asyncio
async def test_initiate_password_reset_nonexistent_user(db: AsyncSession):
    """Non-existent email returns None (does not reveal existence)."""
    token = await initiate_password_reset(db, "ghost@vydrax.demo")
    assert token is None


# ---------------------------------------------------------------------------
# confirm_password_reset
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_confirm_password_reset_valid_token(db: AsyncSession, test_user: User):
    """Valid token updates the password and returns True."""
    token = await initiate_password_reset(db, "admin@vydrax.demo")
    assert token is not None

    success = await confirm_password_reset(db, token, "NewPass@456")
    assert success is True

    # Verify the new password works
    user = await get_user_by_email(db, "admin@vydrax.demo")
    assert verify_password("NewPass@456", user.hashed_password)
    # Old password should no longer work
    assert not verify_password("Admin@123", user.hashed_password)


@pytest.mark.asyncio
async def test_confirm_password_reset_invalid_token(db: AsyncSession):
    """Invalid token returns False."""
    success = await confirm_password_reset(db, "invalid-token-value", "NewPass@456")
    assert success is False


@pytest.mark.asyncio
async def test_confirm_password_reset_token_single_use(db: AsyncSession, test_user: User):
    """Reset token can only be used once."""
    token = await initiate_password_reset(db, "admin@vydrax.demo")
    assert token is not None

    # First use succeeds
    success1 = await confirm_password_reset(db, token, "FirstPass@789")
    assert success1 is True

    # Second use with same token fails
    success2 = await confirm_password_reset(db, token, "SecondPass@012")
    assert success2 is False
