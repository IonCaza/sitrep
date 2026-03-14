"""Shared test fixtures with in-memory SQLite for fast isolated tests."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from sitrep.models.db import Base


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def async_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def db(async_engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(
        async_engine, class_=AsyncSession, expire_on_commit=False,
    )
    async with factory() as session:
        yield session


@pytest.fixture(autouse=True)
def mock_redis():
    """Mock all redis operations so tests don't need a running Redis."""
    with (
        patch("sitrep.storage.redis.set_heartbeat", new_callable=AsyncMock),
        patch("sitrep.storage.redis.refresh_heartbeat", new_callable=AsyncMock),
        patch("sitrep.storage.redis.check_heartbeat", new_callable=AsyncMock, return_value=True),
        patch("sitrep.storage.redis.remove_heartbeat", new_callable=AsyncMock),
        patch("sitrep.storage.redis.set_claim_ttl", new_callable=AsyncMock),
        patch("sitrep.storage.redis.check_claim_alive", new_callable=AsyncMock, return_value=True),
        patch("sitrep.storage.redis.remove_claim_ttl", new_callable=AsyncMock),
        patch("sitrep.storage.redis.publish_event", new_callable=AsyncMock),
    ):
        yield
