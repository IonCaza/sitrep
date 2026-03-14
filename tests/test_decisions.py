"""Tests for the decision registry."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.core.decisions import DecisionRegistry
from sitrep.models.domain import DecideRequest, DecisionStatus
from sitrep.storage.repositories import ProjectRepo


PROJECT_ID = "test-project"


async def _ensure_project(db: AsyncSession) -> None:
    repo = ProjectRepo(db)
    await repo.get_or_create_default(PROJECT_ID)
    await db.commit()


@pytest.mark.asyncio
async def test_record_first_decision(db: AsyncSession):
    await _ensure_project(db)
    registry = DecisionRegistry(db)

    req = DecideRequest(
        category="orm",
        decision="SQLAlchemy",
        rationale="Mature, async support",
        affects=["models/"],
    )
    result = await registry.record(req, "session-1", PROJECT_ID, "agent-1")
    await db.commit()

    assert result.decision.status == DecisionStatus.PROPOSED
    assert result.decision.category == "orm"
    assert len(result.conflicts) == 0
    assert len(result.aligned_with) == 0


@pytest.mark.asyncio
async def test_aligned_decision_auto_accepts(db: AsyncSession):
    await _ensure_project(db)
    registry = DecisionRegistry(db)

    req1 = DecideRequest(
        category="orm", decision="SQLAlchemy",
        rationale="First agent choice",
    )
    await registry.record(req1, "session-1", PROJECT_ID, "agent-1")
    await db.commit()

    req2 = DecideRequest(
        category="orm", decision="SQLAlchemy",
        rationale="Agree with agent-1",
    )
    result2 = await registry.record(req2, "session-2", PROJECT_ID, "agent-2")
    await db.commit()

    assert result2.decision.status == DecisionStatus.ACCEPTED
    assert len(result2.aligned_with) == 1


@pytest.mark.asyncio
async def test_conflicting_decision_detected(db: AsyncSession):
    await _ensure_project(db)
    registry = DecisionRegistry(db)

    req1 = DecideRequest(
        category="orm", decision="SQLAlchemy",
        rationale="First choice",
    )
    await registry.record(req1, "session-1", PROJECT_ID, "agent-1")
    await db.commit()

    req2 = DecideRequest(
        category="orm", decision="Tortoise ORM",
        rationale="Better async support",
    )
    result2 = await registry.record(req2, "session-2", PROJECT_ID, "agent-2")
    await db.commit()

    assert result2.decision.status == DecisionStatus.PROPOSED
    assert len(result2.conflicts) == 1
    assert result2.conflicts[0].decision == "SQLAlchemy"


@pytest.mark.asyncio
async def test_different_categories_no_conflict(db: AsyncSession):
    await _ensure_project(db)
    registry = DecisionRegistry(db)

    req1 = DecideRequest(
        category="orm", decision="SQLAlchemy", rationale="ORM choice",
    )
    await registry.record(req1, "session-1", PROJECT_ID, "agent-1")
    await db.commit()

    req2 = DecideRequest(
        category="auth", decision="JWT", rationale="Auth choice",
    )
    result2 = await registry.record(req2, "session-2", PROJECT_ID, "agent-2")
    await db.commit()

    assert len(result2.conflicts) == 0
    assert len(result2.aligned_with) == 0
