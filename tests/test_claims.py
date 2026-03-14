"""Tests for file claim manager."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.core.claims import FileClaimManager
from sitrep.models.domain import ClaimRequest, ClaimType, RiskLevel, Session
from sitrep.storage.repositories import ProjectRepo, SessionRepo


PROJECT_ID = "test-project"


async def _setup_sessions(db: AsyncSession) -> tuple[str, str]:
    await ProjectRepo(db).get_or_create_default(PROJECT_ID)
    s1 = Session(agent_id="agent-1", project_id=PROJECT_ID, task="task-1")
    s2 = Session(agent_id="agent-2", project_id=PROJECT_ID, task="task-2")
    await SessionRepo(db).create(s1)
    await SessionRepo(db).create(s2)
    await db.commit()
    return s1.id, s2.id


@pytest.mark.asyncio
async def test_claim_no_contention(db: AsyncSession):
    sid1, _ = await _setup_sessions(db)
    mgr = FileClaimManager(db)

    req = ClaimRequest(
        files=["src/models/user.py"],
        claim_type=ClaimType.EXCLUSIVE,
        intent_summary="Adding password_hash field",
        risk_if_concurrent=RiskLevel.HIGH,
    )
    result = await mgr.claim(req, sid1, PROJECT_ID, "agent-1")
    await db.commit()

    assert result.claim.files == ["src/models/user.py"]
    assert len(result.contentions) == 0
    assert len(result.warnings) == 0


@pytest.mark.asyncio
async def test_exclusive_claim_contention(db: AsyncSession):
    sid1, sid2 = await _setup_sessions(db)
    mgr = FileClaimManager(db)

    req1 = ClaimRequest(
        files=["src/models/user.py"],
        claim_type=ClaimType.EXCLUSIVE,
        intent_summary="Restructuring User model",
        risk_if_concurrent=RiskLevel.HIGH,
    )
    await mgr.claim(req1, sid1, PROJECT_ID, "agent-1")
    await db.commit()

    req2 = ClaimRequest(
        files=["src/models/user.py"],
        claim_type=ClaimType.EXCLUSIVE,
        intent_summary="Adding email field",
        risk_if_concurrent=RiskLevel.MEDIUM,
    )
    result2 = await mgr.claim(req2, sid2, PROJECT_ID, "agent-2")
    await db.commit()

    assert len(result2.contentions) == 1
    assert len(result2.warnings) == 1
    assert "agent-1" in result2.warnings[0]


@pytest.mark.asyncio
async def test_shared_claims_no_warning(db: AsyncSession):
    sid1, sid2 = await _setup_sessions(db)
    mgr = FileClaimManager(db)

    req1 = ClaimRequest(
        files=["src/utils.py"],
        claim_type=ClaimType.SHARED,
        intent_summary="Adding helper function",
        risk_if_concurrent=RiskLevel.LOW,
    )
    await mgr.claim(req1, sid1, PROJECT_ID, "agent-1")
    await db.commit()

    req2 = ClaimRequest(
        files=["src/utils.py"],
        claim_type=ClaimType.SHARED,
        intent_summary="Adding another helper",
        risk_if_concurrent=RiskLevel.LOW,
    )
    result2 = await mgr.claim(req2, sid2, PROJECT_ID, "agent-2")
    await db.commit()

    assert len(result2.contentions) == 1
    assert len(result2.warnings) == 0


@pytest.mark.asyncio
async def test_partial_file_overlap(db: AsyncSession):
    sid1, sid2 = await _setup_sessions(db)
    mgr = FileClaimManager(db)

    req1 = ClaimRequest(
        files=["src/a.py", "src/b.py"],
        claim_type=ClaimType.EXCLUSIVE,
        intent_summary="Refactoring A and B",
        risk_if_concurrent=RiskLevel.HIGH,
    )
    await mgr.claim(req1, sid1, PROJECT_ID, "agent-1")
    await db.commit()

    req2 = ClaimRequest(
        files=["src/b.py", "src/c.py"],
        claim_type=ClaimType.EXCLUSIVE,
        intent_summary="Updating B and C",
        risk_if_concurrent=RiskLevel.MEDIUM,
    )
    result2 = await mgr.claim(req2, sid2, PROJECT_ID, "agent-2")
    await db.commit()

    assert len(result2.contentions) == 1
    assert "src/b.py" in result2.warnings[0]
