"""Async SQLAlchemy 2.0 engine and session dependency."""

from collections.abc import AsyncGenerator
from contextlib import suppress

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings
from app.db.models import Base


def _build_engine() -> AsyncEngine:
    settings = get_settings()
    url = settings.database_url
    connect_args: dict[str, object] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_async_engine(
        url,
        echo=False,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


engine: AsyncEngine = _build_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db() -> None:
    """Create database tables if they do not yet exist and ensure ownership columns exist."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for table_name in ("sessions", "proposals"):
            with suppress(Exception):
                await conn.execute(
                    text(
                        f"ALTER TABLE {table_name} ADD COLUMN owner_id VARCHAR(128) DEFAULT 'guest:anonymous'"
                    )
                )


async def check_db_health() -> tuple[bool, str]:
    """Verify database connectivity via a lightweight SELECT 1 probe."""
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        dialect = engine.dialect.name
        return True, f"Connected ({dialect})"
    except Exception as exc:  # pragma: no cover - defensive runtime check
        return False, f"Database unavailable: {exc}"


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
