"""
VYDRAX FastAPI Dependencies
Database session injection, JWT authentication, and RBAC authorization.
"""

from typing import AsyncGenerator, Callable, List, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import decode_access_token, TokenData
from app.database.session import get_session
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency yielding an async SQLAlchemy database session."""
    async for session in get_session():
        yield session


async def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Extract JWT from Authorization header, validate token, and return authenticated User.
    Raises HTTPException(401) on invalid credentials and 403 on inactive account.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not token:
        raise credentials_exception

    token_data: Optional[TokenData] = decode_access_token(token)
    if token_data is None or token_data.sub is None:
        raise credentials_exception

    query = (
        select(User)
        .options(selectinload(User.role))
        .where(User.id == token_data.sub)
    )
    result = await db.execute(query)
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )

    return user


class RoleChecker:
    """
    Callable dependency class enforcing Role-Based Access Control (RBAC).
    Permits access if the user's role is in allowed_roles or if the user is a superuser.
    """

    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    async def __call__(
        self,
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.is_superuser:
            return current_user

        user_role_name = current_user.role.name if current_user.role else None
        if not user_role_name or user_role_name not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role: {', '.join(self.allowed_roles)}",
            )
        return current_user


def require_role(*roles: str) -> Callable:
    """
    Dependency factory to check user roles.
    Usage:
        @router.get("/admin", dependencies=[Depends(require_role("Super Administrator"))])
    """
    return RoleChecker(allowed_roles=list(roles))
