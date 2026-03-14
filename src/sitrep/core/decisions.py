"""Decision registry and ADR lifecycle management."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.models.domain import (
    DecideRequest,
    DecideResult,
    Decision,
    DecisionStatus,
    SessionStatus,
)
from sitrep.storage.repositories import DecisionRepo, SessionRepo


class DecisionRegistry:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.decisions = DecisionRepo(db)
        self.sessions = SessionRepo(db)

    async def record(
        self, req: DecideRequest, session_id: str, project_id: str, agent_id: str,
    ) -> DecideResult:
        existing = await self.decisions.get_by_category(project_id, req.category)

        decision = Decision(
            session_id=session_id,
            project_id=project_id,
            agent_id=agent_id,
            category=req.category,
            decision=req.decision,
            rationale=req.rationale,
            affects=req.affects,
            status=DecisionStatus.PROPOSED,
        )

        conflicts = [
            d for d in existing
            if d.decision.lower() != req.decision.lower()
            and d.status in (DecisionStatus.PROPOSED, DecisionStatus.ACCEPTED)
        ]
        aligned = [
            d for d in existing
            if d.decision.lower() == req.decision.lower()
            and d.status in (DecisionStatus.PROPOSED, DecisionStatus.ACCEPTED)
        ]

        if aligned and not conflicts:
            decision.status = DecisionStatus.ACCEPTED

        decision = await self.decisions.create(decision)

        return DecideResult(
            decision=decision,
            conflicts=conflicts,
            aligned_with=aligned,
        )

    async def get_by_category(
        self, project_id: str, category: str,
    ) -> list[Decision]:
        return await self.decisions.get_by_category(project_id, category)

    async def get_active(self, project_id: str) -> list[Decision]:
        return await self.decisions.get_active(project_id)

    async def update_status(
        self, decision_id: str, status: DecisionStatus,
        superseded_by: str | None = None,
    ) -> Decision | None:
        await self.decisions.update_status(decision_id, status, superseded_by)
        return await self.decisions.get(decision_id)
