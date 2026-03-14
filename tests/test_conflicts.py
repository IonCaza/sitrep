"""Tests for the conflict detection engine."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.core.claims import FileClaimManager
from sitrep.core.conflicts import ConflictDetector
from sitrep.core.decisions import DecisionRegistry
from sitrep.core.sessions import SessionManager
from sitrep.models.domain import (
    BeginRequest,
    BranchIntent,
    ClaimRequest,
    ClaimType,
    DecideRequest,
    RiskLevel,
)
from sitrep.storage.repositories import ProjectRepo


PROJECT_ID = "test-project"


async def _ensure_project(db: AsyncSession) -> None:
    await ProjectRepo(db).get_or_create_default(PROJECT_ID)
    await db.commit()


@pytest.mark.asyncio
async def test_scope_overlap_detection(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)
    detector = ConflictDetector(db)

    req1 = BeginRequest(
        task="Auth", agent_id="agent-1",
        scope=["models/user.py", "auth/"],
    )
    await mgr.begin(req1, PROJECT_ID)
    await db.commit()

    overlaps = await detector.check_scope_overlaps(
        PROJECT_ID, "other-session", ["models/user.py", "payments/"],
    )
    assert len(overlaps) == 1
    assert "models/user.py" in overlaps[0]["overlapping_scope"]


@pytest.mark.asyncio
async def test_spike_excluded_from_overlap(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)
    detector = ConflictDetector(db)

    req = BeginRequest(
        task="Spike", agent_id="agent-1",
        scope=["models/user.py"],
        branch_intent=BranchIntent.SPIKE,
    )
    await mgr.begin(req, PROJECT_ID)
    await db.commit()

    overlaps = await detector.check_scope_overlaps(
        PROJECT_ID, "other-session", ["models/user.py"],
    )
    assert len(overlaps) == 0


@pytest.mark.asyncio
async def test_decision_conflict_detection(db: AsyncSession):
    await _ensure_project(db)
    registry = DecisionRegistry(db)
    detector = ConflictDetector(db)

    req = DecideRequest(
        category="orm", decision="SQLAlchemy", rationale="Good ORM",
    )
    await registry.record(req, "session-1", PROJECT_ID, "agent-1")
    await db.commit()

    result = await detector.check_decision_conflicts(
        PROJECT_ID, "orm", "Tortoise ORM",
    )
    assert len(result["conflicts"]) == 1
    assert len(result["aligned"]) == 0


@pytest.mark.asyncio
async def test_merge_risk_assessment(db: AsyncSession):
    await _ensure_project(db)
    mgr = SessionManager(db)
    claim_mgr = FileClaimManager(db)
    detector = ConflictDetector(db)

    req1 = BeginRequest(task="Feature A", agent_id="agent-1", scope=["src/a.py"])
    r1 = await mgr.begin(req1, PROJECT_ID)
    await db.commit()

    await claim_mgr.claim(
        ClaimRequest(
            files=["src/shared.py"], claim_type=ClaimType.EXCLUSIVE,
            intent_summary="Heavy refactor", risk_if_concurrent=RiskLevel.HIGH,
        ),
        r1.session.id, PROJECT_ID, "agent-1",
    )
    await db.commit()

    req2 = BeginRequest(task="Feature B", agent_id="agent-2", scope=["src/b.py"])
    r2 = await mgr.begin(req2, PROJECT_ID)
    await db.commit()

    await claim_mgr.claim(
        ClaimRequest(
            files=["src/shared.py"], claim_type=ClaimType.SHARED,
            intent_summary="Minor tweak", risk_if_concurrent=RiskLevel.LOW,
        ),
        r2.session.id, PROJECT_ID, "agent-2",
    )
    await db.commit()

    risk = await detector.assess_merge_risk(PROJECT_ID, r2.session.id)
    assert risk["risk"] in ("medium", "high")
    assert risk["file_contentions"] >= 1
