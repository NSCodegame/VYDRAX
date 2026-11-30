"""VYDRAX Authentication Routes.

Provides the five core authentication endpoints:
  POST   /api/auth/login            — OAuth2 form **or** JSON body login → JWT
  POST   /api/auth/logout           — requires auth, records audit log
  GET    /api/auth/me               — requires auth, returns current user profile
  POST   /api/auth/forgot-password  — request a password reset link
  POST   /api/auth/reset-password   — confirm password reset with token

Login and logout both write entries to the audit log (R1.8).
"""
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    TokenResponse,
    UserMeResponse,
)
from app.services.audit_service import extract_request_meta, log_action
from app.services.auth_service import (
    authenticate_user,
    confirm_password_reset,
    create_user_token,
    initiate_password_reset,
)

router = APIRouter()
logger = logging.getLogger(__name__)


async def _issue_login_response(
    request: Request,
    db: AsyncSession,
    user: User,
) -> TokenResponse:
    """Common helper: stamp last_login, create token, write audit log, commit."""
    user.last_login = datetime.now(timezone.utc)
    db.add(user)
    token_data = create_user_token(user)
    meta = extract_request_meta(request)
    await log_action(
        db,
        "LOGIN",
        "user",
        user_id=user.id,
        resource_id=user.id,
        **meta,
    )
    await db.commit()
    return token_data


async def _record_login_failure(
    request: Request,
    db: AsyncSession,
    identifier: str,
) -> None:
    """Write a LOGIN_FAILED audit entry and commit."""
    meta = extract_request_meta(request)
    await log_action(
        db,
        "LOGIN_FAILED",
        "user",
        details={"email": identifier},
        **meta,
    )
    await db.commit()


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and obtain JWT (OAuth2 form or JSON body)",
)
async def login(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate a user and return a signed JWT access token (R1.1).

    Accepts two content types on the same endpoint:

    * ``application/json`` — body ``{"email": "...", "password": "..."}``
      (``username`` is accepted as an alias for ``email``).
    * ``application/x-www-form-urlencoded`` — OAuth2 password flow with
      ``username`` and ``password`` fields (used by Swagger UI Authorize).

    On success a ``TokenResponse`` is returned and a ``LOGIN`` audit entry is
    written.  On failure a ``LOGIN_FAILED`` audit entry is written and 401 is
    raised.
    """
    content_type = request.headers.get("content-type", "")
    email = ""
    password = ""

    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Provide a valid JSON body with email and password.",
            )
        # LoginRequest supports email or username (OAuth2-compatible alias)
        try:
            login_data = LoginRequest(**body)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="email (or username) and password are required.",
            )
        email = (login_data.email or login_data.username or "").strip()
        password = login_data.password or ""
    else:
        # Default: treat as OAuth2 form (urlencoded / multipart)
        try:
            form = await request.form()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Provide credentials as OAuth2 form or JSON body.",
            )
        email = (form.get("username") or form.get("email") or "").strip()
        password = form.get("password") or ""

    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="email (or username) and password are required.",
        )

    user = await authenticate_user(db, email, password)
    if not user:
        await _record_login_failure(request, db, email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return await _issue_login_response(request, db, user)


@router.post(
    "/login-form",
    response_model=TokenResponse,
    summary="OAuth2 password-flow login (form-encoded)",
)
async def login_form(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Convenience alias that uses FastAPI's OAuth2PasswordRequestForm dependency.

    The primary ``/login`` endpoint already accepts form data; this route is
    kept for explicit OAuth2 clients and Swagger documentation.
    """
    user = await authenticate_user(db, form_data.username, form_data.password)
    if not user:
        await _record_login_failure(request, db, form_data.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return await _issue_login_response(request, db, user)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Logout (records audit entry)",
)
async def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Record the logout in the audit log (R1.8).

    The client is responsible for discarding its local token; the backend
    only records the action for traceability.
    """
    meta = extract_request_meta(request)
    await log_action(
        db,
        "LOGOUT",
        "user",
        user_id=current_user.id,
        resource_id=current_user.id,
        **meta,
    )
    await db.commit()
    return LogoutResponse(message="Successfully logged out")


@router.get(
    "/me",
    response_model=UserMeResponse,
    summary="Get current user profile",
)
async def me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile (R1.3 — JWT validated)."""
    return current_user


@router.post(
    "/forgot-password",
    summary="Request a password reset link",
)
async def forgot_password(
    body: PasswordResetRequest,
    db: AsyncSession = Depends(get_db),
):
    """Initiate a password reset for the given email (R1.7).

    Always returns a generic success message so the endpoint cannot be used to
    enumerate registered emails.  In demo mode the reset token is included in
    the response so it can be used without a configured SMTP server.
    """
    token = await initiate_password_reset(db, body.email)
    result: dict = {
        "message": "If that email is registered, a reset link has been sent."
    }
    if token:
        # Expose token in demo mode so it can be tested without SMTP
        result["demo_reset_token"] = token
    return result


@router.post(
    "/reset-password",
    summary="Confirm password reset with token",
)
async def reset_password(
    body: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    """Apply a new password using a reset token.

    Returns 200 on success or 400 if the token is invalid or expired.
    """
    success = await confirm_password_reset(db, body.token, body.new_password)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )
    return {"message": "Password updated successfully"}
