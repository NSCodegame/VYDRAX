"""
VYDRAX Async Database Session & Engine Configuration
SQLAlchemy 2.0 async engine, declarative base, and session generator.
"""

from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# Construct async engine with appropriate pool arguments
engine_kwargs = {
    "echo": settings.DEBUG,
}

# SQLite requires check_same_thread=False for async driver
if "sqlite" in settings.DATABASE_URL:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL,
    **engine_kwargs,
)

# Async session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 Declarative Base class for all VYDRAX models."""
    pass


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an AsyncSession and ensure proper closure."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Initialize database tables synchronously within async runner."""
    # Import all models so metadata knows about them before creation
    import app.models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
