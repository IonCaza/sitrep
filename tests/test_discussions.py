"""Tests for agent-to-agent discussion controller."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.core.decisions import DecisionRegistry
from sitrep.core.discussions import DiscussionController
from sitrep.models.domain import (
    DecideRequest,
    DecisionStatus,
    DiscussionPosition,
    DiscussRequest,
)
from sitrep.storage.repositories import ProjectRepo, SessionRepo
from sitrep.models.domain import Session


PROJECT_ID = "test-project"


async def _setup(db: AsyncSession) -> str:
    """Create project and a session, return session id for the decision author."""
    await ProjectRepo(db).get_or_create_default(PROJECT_ID)
    session = Session(
        agent_id="agent-1", project_id=PROJECT_ID, task="work",
    )
    await SessionRepo(db).create(session)
    await db.commit()
    return session.id


@pytest.mark.asyncio
async def test_align_accepts_decision(db: AsyncSession):
    author_sid = await _setup(db)
    registry = DecisionRegistry(db)
    controller = DiscussionController(db)

    req = DecideRequest(
        category="orm", decision="SQLAlchemy", rationale="Good ORM",
    )
    decide_result = await registry.record(req, author_sid, PROJECT_ID, "agent-1")
    await db.commit()

    discuss_req = DiscussRequest(
        decision_id=decide_result.decision.id,
        position=DiscussionPosition.ALIGN,
        message="Agree, SQLAlchemy is solid",
    )
    result = await controller.discuss(discuss_req, "session-2", "agent-2")
    await db.commit()

    assert result.resolution == "accepted"
    assert result.decision.status == DecisionStatus.ACCEPTED


@pytest.mark.asyncio
async def test_counter_contests_decision(db: AsyncSession):
    author_sid = await _setup(db)
    registry = DecisionRegistry(db)
    controller = DiscussionController(db)

    req = DecideRequest(
        category="orm", decision="SQLAlchemy", rationale="Good ORM",
    )
    decide_result = await registry.record(req, author_sid, PROJECT_ID, "agent-1")
    await db.commit()

    discuss_req = DiscussRequest(
        decision_id=decide_result.decision.id,
        position=DiscussionPosition.COUNTER,
        message="Tortoise is better for async",
        proposed_alternative="Tortoise ORM",
    )
    result = await controller.discuss(discuss_req, "session-2", "agent-2")
    await db.commit()

    assert result.decision.status == DecisionStatus.CONTESTED
    assert len(result.thread) == 1


@pytest.mark.asyncio
async def test_discussion_thread_builds(db: AsyncSession):
    author_sid = await _setup(db)
    registry = DecisionRegistry(db)
    controller = DiscussionController(db)

    req = DecideRequest(
        category="orm", decision="SQLAlchemy", rationale="Good ORM",
    )
    decide_result = await registry.record(req, author_sid, PROJECT_ID, "agent-1")
    await db.commit()

    await controller.discuss(
        DiscussRequest(
            decision_id=decide_result.decision.id,
            position=DiscussionPosition.COUNTER,
            message="Try Tortoise", proposed_alternative="Tortoise ORM",
        ),
        "session-2", "agent-2",
    )
    await db.commit()

    result = await controller.discuss(
        DiscussRequest(
            decision_id=decide_result.decision.id,
            position=DiscussionPosition.QUESTION,
            message="What about performance benchmarks?",
        ),
        author_sid, "agent-1",
    )
    await db.commit()

    assert len(result.thread) == 2
