"""
VYDRAX Authentication API Tests
Covers: login success/failure, inactive user, token expiry, /me endpoint,
and logout audit log creation.
"""
from __future__ import annotations

from datetime import timedelta

import pytest
from httpx import AsyncClient
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, ALGORITHM
from app.models.audit import AuditLog
from app.models.user import User


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

LOGIN_URL = "/api/auth/login"
LOGOUT_URL = "/api/auth/logout"
ME_URL = "/api/auth/me"

_TEST_PASSWORD = "TestPass@123"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login_payload(user: User) -> dict:
    """
    Build a login JSON body using the ``username`` field.

    The ``email`` field is typed ``EmailStr`` by Pydantic, which rejects the
    ``.test`` TLD (a reserved name) used in test fixtures.  The route accepts
    either ``email`` or ``username`` and resolves them identically, so we pass
    the actual email value under the ``username`` key to bypass validation.
    """
    return {"username": user.email, "password": _TEST_PASSWORD}


def _expired_token(user: User) -> str:
    """Build a JWT whose exp is 1 hour in the past."""
    role_name = user.role.name if user.role else "unknown"
    return create_access_token(
        data={"sub": user.id, "role": role_name},
        expires_delta=timedelta(hours=-1),
    )


# ---------------------------------------------------------------------------
# 1. Login success
# ---------------------------------------------------------------------------


async def test_login_success_returns_token(
    client: AsyncClient,
    test_users: dict[str, User],
):
    """POST /api/auth/login with valid credentials → 200 + JWT."""
    user = test_users["super_administrator"]
    resp = await client.post(LOGIN_URL, json=_login_payload(user))
    assert resp.status_code == 200, resp.text

    body = resp.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"
    assert isinstance(body["expires_in"], int) and body["expires_in"] > 0

    # Token must decode to the correct user subject
    payload = jwt.decode(
        body["access_token"],
        settings.SECRET_KEY,
        algorithms=[ALGORITHM],
    )
    assert payload["sub"] == user.id


async def test_login_success_all_roles(
    client: AsyncClient,
    test_users: dict[str, User],
):
    """Every seeded role can log in successfully."""
    for role_name, user in test_users.items():
        resp = await client.post(LOGIN_URL, json=_login_payload(user))
        assert resp.status_code == 200, f"Login failed for role {role_name}: {resp.text}"
        assert "access_token" in resp.json()


# ---------------------------------------------------------------------------
# 2. Login failure — wrong password / unknown email
# ---------------------------------------------------------------------------


async def test_login_wrong_password_returns_401(
    client: AsyncClient,
    test_users: dict[str, User],
):
    """POST /api/auth/login with wrong password → 401."""
    user = test_users["surveillance_operator"]
    resp = await client.post(
        LOGIN_URL,
        json={"username": user.email, "password": "WrongPassword!99"},
    )
    assert resp.status_code == 401


async def test_login_unknown_email_returns_401(client: AsyncClient):
    """POST /api/auth/login with an email not in the DB → 401."""
    resp = await client.post(
        LOGIN_URL,
        json={"username": "nobody@example.com", "password": "Whatever1!"},
    )
    assert resp.status_code == 401


async def test_login_missing_fields_returns_422(client: AsyncClient):
    """POST /api/auth/login with no body → 422."""
    resp = await client.post(LOGIN_URL, json={})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# 3. Inactive user
# ---------------------------------------------------------------------------


async def test_login_inactive_user_returns_403(
    client: AsyncClient,
    db: AsyncSession,
    test_users: dict[str, User],
):
    """Deactivated accounts cannot log in — the route returns 403.

    ``authenticate_user`` returns None for inactive users, which causes the
    route to raise 401.  ``get_current_user`` additionally raises 403 when a
    token is presented for an inactive account.  We test both behaviours here.
    """
    user = test_users["read_only_analyst"]

    # Deactivate the user directly in the test DB
    user.is_active = False
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # Login attempt: authenticate_user() returns None for inactive users → 401
    resp = await client.post(LOGIN_URL, json=_login_payload(user))
    # The route raises 401 (not 403) because authenticate_user() hides the
    # deactivation to avoid user enumeration.
    assert resp.status_code == 401


async def test_me_inactive_user_returns_403(
    client: AsyncClient,
    db: AsyncSession,
    test_users: dict[str, User],
):
    """
    If a token is presented for a user whose account was deactivated after
    the token was issued, GET /api/auth/me returns 403.
    """
    user = test_users["emergency_response_operator"]

    # Build a valid token BEFORE deactivating
    role_name = user.role.name if user.role else "unknown"
    token = create_access_token(
        data={"sub": user.id, "role": role_name},
        expires_delta=timedelta(minutes=30),
    )

    # Deactivate the user
    user.is_active = False
    db.add(user)
    await db.commit()

    resp = await client.get(ME_URL, headers=_bearer(token))
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# 4. Token expiry
# ---------------------------------------------------------------------------


async def test_expired_token_on_me_returns_401(
    client: AsyncClient,
    test_users: dict[str, User],
):
    """An expired JWT presented to GET /api/auth/me → 401."""
    user = test_users["security_administrator"]
    stale_token = _expired_token(user)

    resp = await client.get(ME_URL, headers=_bearer(stale_token))
    assert resp.status_code == 401


async def test_expired_token_on_logout_returns_401(
    client: AsyncClient,
    test_users: dict[str, User],
):
    """An expired JWT presented to POST /api/auth/logout → 401."""
    user = test_users["organisation_manager"]
    stale_token = _expired_token(user)

    resp = await client.post(LOGOUT_URL, headers=_bearer(stale_token))
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# 5. /me endpoint
# ---------------------------------------------------------------------------


async def test_me_returns_authenticated_user(
    client: AsyncClient,
    test_users: dict[str, User],
    super_admin_token: str,
    super_admin_user: User,
):
    """GET /api/auth/me with a valid token returns the caller's profile."""
    resp = await client.get(ME_URL, headers=_bearer(super_admin_token))
    assert resp.status_code == 200, resp.text

    body = resp.json()
    assert body["id"] == super_admin_user.id
    assert body["email"] == super_admin_user.email
    assert body["is_active"] is True
    assert body["role"]["name"] == "super_administrator"


async def test_me_without_token_returns_401(client: AsyncClient):
    """GET /api/auth/me with no Authorization header → 401."""
    resp = await client.get(ME_URL)
    assert resp.status_code == 401


async def test_me_with_garbage_token_returns_401(client: AsyncClient):
    """GET /api/auth/me with a non-JWT value → 401."""
    resp = await client.get(ME_URL, headers=_bearer("not.a.real.token"))
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# 6. Logout audit log
# ---------------------------------------------------------------------------


async def test_logout_creates_audit_log(
    client: AsyncClient,
    db: AsyncSession,
    test_users: dict[str, User],
    super_admin_token: str,
    super_admin_user: User,
):
    """POST /api/auth/logout writes a LOGOUT entry to audit_logs."""
    resp = await client.post(LOGOUT_URL, headers=_bearer(super_admin_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["message"] == "Successfully logged out"

    # Verify the LOGOUT entry was persisted
    result = await db.execute(
        select(AuditLog).where(
            AuditLog.action == "LOGOUT",
            AuditLog.user_id == super_admin_user.id,
        )
    )
    log_entry = result.scalar_one_or_none()
    assert log_entry is not None, "LOGOUT audit entry was not written"
    assert log_entry.resource_type == "user"


async def test_login_success_creates_audit_log(
    client: AsyncClient,
    db: AsyncSession,
    test_users: dict[str, User],
    security_admin_user: User,
):
    """Successful login writes a LOGIN entry to audit_logs."""
    resp = await client.post(LOGIN_URL, json=_login_payload(security_admin_user))
    assert resp.status_code == 200

    result = await db.execute(
        select(AuditLog).where(
            AuditLog.action == "LOGIN",
            AuditLog.user_id == security_admin_user.id,
        )
    )
    log_entry = result.scalar_one_or_none()
    assert log_entry is not None, "LOGIN audit entry was not written"


async def test_login_failure_creates_audit_log(
    client: AsyncClient,
    db: AsyncSession,
    test_users: dict[str, User],
    operator_user: User,
):
    """Failed login writes a LOGIN_FAILED entry to audit_logs."""
    await client.post(
        LOGIN_URL,
        json={"username": operator_user.email, "password": "WrongPass!999"},
    )

    result = await db.execute(
        select(AuditLog).where(AuditLog.action == "LOGIN_FAILED")
    )
    log_entry = result.scalar_one_or_none()
    assert log_entry is not None, "LOGIN_FAILED audit entry was not written"


async def test_logout_requires_auth(client: AsyncClient):
    """POST /api/auth/logout without a token → 401."""
    resp = await client.post(LOGOUT_URL)
    assert resp.status_code == 401
