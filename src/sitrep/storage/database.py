"""SQLAlchemy async engine and session factory."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from sitrep.config import settings

logger = logging.getLogger(__name__)

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_size=10,
    max_overflow=20,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def get_worker_session() -> AsyncGenerator[AsyncSession, None]:
    """Standalone session with a disposable engine for Celery workers.

    Each prefork worker runs its own event loop, so we can't reuse the
    module-level engine whose pool is bound to the import-time loop.
    """
    worker_engine = create_async_engine(
        settings.database_url, pool_size=2, max_overflow=0,
    )
    factory = async_sessionmaker(
        worker_engine, class_=AsyncSession, expire_on_commit=False,
    )
    try:
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
    finally:
        await worker_engine.dispose()


async def init_db(*, retries: int = 5, delay: float = 2.0) -> None:
    """Create tables if they don't exist (dev convenience; use Alembic in prod)."""
    from sitrep.models.db import Base

    for attempt in range(1, retries + 1):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            return
        except OSError as exc:
            if attempt == retries:
                raise
            logger.warning(
                "DB connection failed (attempt %d/%d): %s — retrying in %.1fs",
                attempt, retries, exc, delay,
            )
            await asyncio.sleep(delay)


async def close_db() -> None:
    await engine.dispose()
