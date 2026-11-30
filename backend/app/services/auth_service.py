"""
VYDRAX Authentication Service
Handles login, token creation, and password reset workflows.
"""
import logging
import secrets
from datetime import timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.models.user import User

logger = logging.getLogger(__name__)

# In-memory reset token store (use Redis in production)
_reset_tokens: dict[str, str] = {}  # token -> user_id


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    """Fetch a user by email, eagerly loading their role."""
    result = await db.execute(
        select(User)
        .options(selectinload(User.role))
        .where(User.email == email.lower().strip())
    )
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: str) -> Optional[User]:
    """Fetch a user by ID, eagerly loading their role."""
    result = await db.execute(
        select(User)
        .options(selectinload(User.role))
        .where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
    """
    Validate email/password credentials.
    Returns the User on success, None on failure.
    Does NOT raise exceptions for invalid credentials — callers must check.
    """
    user = await get_user_by_email(db, email)
    if user is None:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user


def create_user_token(user: User) -> dict:
    """
    Create a JWT access token for the given user.

    Returns a dict suitable for TokenResponse:
      {"access_token": ..., "token_type": "bearer", "expires_in": ...}
    """
    expire_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    role_name = user.role.name if user.role else "unknown"
    token = create_access_token(
        data={"sub": user.id, "role": role_name},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expire_seconds,
    }


async def initiate_password_reset(db: AsyncSession, email: str) -> Optional[str]:
    """
    Generate a password reset token for the given email.

    Returns the reset token if the user exists, else None.
    In production this would dispatch an email via SMTP; in demo mode the
    token is returned to the caller so it can be logged or surfaced directly.
    """
    user = await get_user_by_email(db, email)
    if user is None:
        # Return None silently — don't reveal whether email exists.
        return None

    token = secrets.token_urlsafe(32)
    _reset_tokens[token] = user.id
    logger.info("Password reset token generated for user %s (demo mode — not emailed)", user.id)
    return token


async def confirm_password_reset(db: AsyncSession, token: str, new_password: str) -> bool:
    """
    Apply a new password using a reset token.

    Returns True on success, False if the token is invalid or expired.
    """
    from app.core.security import get_password_hash

    user_id = _reset_tokens.pop(token, None)
    if user_id is None:
        return False

    user = await get_user_by_id(db, user_id)
    if user is None:
        return False

    user.hashed_password = get_password_hash(new_password)
    db.add(user)
    await db.commit()
    logger.info("Password reset completed for user %s", user_id)
    return True
