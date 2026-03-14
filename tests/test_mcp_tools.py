"""Integration tests for MCP tools via the FastMCP test client."""

from __future__ import annotations

import pytest
from unittest.mock import patch, AsyncMock
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from sitrep.mcp.tools import mcp, _active_sessions


@pytest.fixture(autouse=True)
def clear_active_sessions():
    _active_sessions.clear()
    yield
    _active_sessions.clear()


@pytest.fixture
def mock_db_session(db):
    """Patch get_session to use the test database."""
    from contextlib import asynccontextmanager
    from sitrep.storage.repositories import ProjectRepo

    @asynccontextmanager
    async def fake_get_session():
        yield db

    with patch("sitrep.mcp.tools.get_session", fake_get_session):
        with patch("sitrep.core.notifications.NotificationRepo") as MockNotifRepo:
            mock_instance = MockNotifRepo.return_value
            mock_instance.get_pending = AsyncMock(return_value=[])
            mock_instance.mark_delivered = AsyncMock()
            with patch("sitrep.mcp.tools.NotificationAccumulator") as MockAcc:
                mock_acc = MockAcc.return_value
                mock_acc.drain = AsyncMock(return_value=[])
                yield db


@pytest.mark.asyncio
async def test_begin_end_lifecycle(mock_db_session):
    from sitrep.storage.repositories import ProjectRepo
    await ProjectRepo(mock_db_session).get_or_create_default("default")
    await mock_db_session.commit()

    from fastmcp import Client
    async with Client(mcp) as client:
        result = await client.call_tool(
            "sitrep_begin",
            {
                "task": "Implement user model",
                "scope": ["models/user.py"],
                "branch": "feature/user-model",
                "agent_id": "test-agent",
            },
        )
        assert result is not None
        data = result.data
        assert isinstance(data, dict) or isinstance(data, list)


@pytest.mark.asyncio
async def test_decide_tool(mock_db_session):
    from sitrep.storage.repositories import ProjectRepo
    await ProjectRepo(mock_db_session).get_or_create_default("default")
    await mock_db_session.commit()

    from sitrep.core.sessions import SessionManager
    from sitrep.models.domain import BeginRequest
    mgr = SessionManager(mock_db_session)
    begin_result = await mgr.begin(
        BeginRequest(task="test", agent_id="test-agent"), "default",
    )
    await mock_db_session.commit()
    sid = begin_result.session.id
    _active_sessions[sid] = {"agent_id": "test-agent", "project_id": "default"}

    from fastmcp import Client
    async with Client(mcp) as client:
        result = await client.call_tool(
            "sitrep_decide",
            {
                "session_id": sid,
                "category": "orm",
                "decision": "SQLAlchemy",
                "rationale": "Mature async ORM",
            },
        )
        assert result is not None
