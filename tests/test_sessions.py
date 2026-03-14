"""Tests for the session lifecycle."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.core.sessions import SessionManager
from sitrep.models.domain import BeginRequest, BranchIntent, SessionStatus
from sitrep.storage.repositories import ProjectRepo


PROJECT_ID = "test-project"


async def _ensure_project(db: AsyncSession) -> None:
    repo = ProjectRepo(db)
    await repo.get_or_create_default(PROJECT_ID)
    await db.commit()


@pytest.mark.asyncio
async def test_begin_creates_session(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)
    req = BeginRequest(
        task="Implement user auth",
        scope=["src/auth/"],
        branch="feature/auth",
        branch_intent=BranchIntent.FEATURE,
        agent_id="agent-1",
    )
    result = await mgr.begin(req, PROJECT_ID)
    await db.commit()

    assert result.session.status == SessionStatus.ACTIVE
    assert result.session.agent_id == "agent-1"
    assert result.session.task == "Implement user auth"


@pytest.mark.asyncio
async def test_begin_returns_active_sessions(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)

    req1 = BeginRequest(task="Task A", agent_id="agent-1", scope=["src/a/"])
    await mgr.begin(req1, PROJECT_ID)
    await db.commit()

    req2 = BeginRequest(task="Task B", agent_id="agent-2", scope=["src/b/"])
    result2 = await mgr.begin(req2, PROJECT_ID)
    await db.commit()

    assert len(result2.active_sessions) == 1
    assert result2.active_sessions[0].agent_id == "agent-1"


@pytest.mark.asyncio
async def test_scope_overlap_warning(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)

    req1 = BeginRequest(
        task="Modify user model", agent_id="agent-1",
        scope=["models/user.py", "models/base.py"],
    )
    await mgr.begin(req1, PROJECT_ID)
    await db.commit()

    req2 = BeginRequest(
        task="Modify user auth", agent_id="agent-2",
        scope=["models/user.py", "auth/handler.py"],
    )
    result2 = await mgr.begin(req2, PROJECT_ID)
    await db.commit()

    assert len(result2.warnings) == 1
    assert "models/user.py" in result2.warnings[0]


@pytest.mark.asyncio
async def test_spike_branches_dont_trigger_overlap(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)

    req1 = BeginRequest(
        task="Spike: test Redis", agent_id="agent-1",
        scope=["models/user.py"],
        branch_intent=BranchIntent.SPIKE,
    )
    await mgr.begin(req1, PROJECT_ID)
    await db.commit()

    req2 = BeginRequest(
        task="Implement auth", agent_id="agent-2",
        scope=["models/user.py"],
    )
    result2 = await mgr.begin(req2, PROJECT_ID)
    await db.commit()

    assert len(result2.warnings) == 0


@pytest.mark.asyncio
async def test_status_heartbeat(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)

    req = BeginRequest(task="Work", agent_id="agent-1")
    begin_result = await mgr.begin(req, PROJECT_ID)
    await db.commit()

    result = await mgr.status(begin_result.session.id, "Making progress", [])
    await db.commit()

    assert result is not None
    assert result.session.status == SessionStatus.ACTIVE


@pytest.mark.asyncio
async def test_end_completes_session(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)

    req = BeginRequest(task="Build feature", agent_id="agent-1")
    begin_result = await mgr.begin(req, PROJECT_ID)
    await db.commit()

    end_result = await mgr.end(
        begin_result.session.id, "Done", ["file.py"], [],
    )
    await db.commit()

    assert end_result.session.status == SessionStatus.COMPLETED


@pytest.mark.asyncio
async def test_expire_session(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)

    req = BeginRequest(task="Stale work", agent_id="agent-1")
    begin_result = await mgr.begin(req, PROJECT_ID)
    await db.commit()

    await mgr.expire_session(begin_result.session.id)
    await db.commit()

    from sitrep.storage.repositories import SessionRepo
    session = await SessionRepo(db).get(begin_result.session.id)
    assert session.status == SessionStatus.EXPIRED
