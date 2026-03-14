"""File claim manager with rich context and contention detection."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.config import settings
from sitrep.models.domain import (
    Claim,
    ClaimRequest,
    ClaimResult,
    ClaimType,
    Notification,
    NotificationPriority,
    NotificationType,
    RiskLevel,
)
from sitrep.storage import redis as redis_store
from sitrep.storage.repositories import ClaimRepo, NotificationRepo


class FileClaimManager:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.claims = ClaimRepo(db)
        self.notifications = NotificationRepo(db)

    async def claim(
        self, req: ClaimRequest, session_id: str, project_id: str, agent_id: str,
    ) -> ClaimResult:
        claim = Claim(
            session_id=session_id,
            project_id=project_id,
            agent_id=agent_id,
            files=req.files,
            claim_type=req.claim_type,
            intent_summary=req.intent_summary,
            interfaces_affected=req.interfaces_affected,
            patterns_introduced=req.patterns_introduced,
            risk_if_concurrent=req.risk_if_concurrent,
            ttl_minutes=settings.claim_ttl_minutes,
        )

        existing = await self.claims.get_by_files(project_id, req.files)
        contentions = [c for c in existing if c.session_id != session_id]

        warnings: list[str] = []
        for other in contentions:
            overlap = set(req.files) & set(other.files)
            if other.claim_type == ClaimType.EXCLUSIVE or req.claim_type == ClaimType.EXCLUSIVE:
                risk = other.risk_if_concurrent
                warnings.append(
                    f"Contention on {', '.join(sorted(overlap))} with "
                    f"{other.agent_id} (risk={risk.value}): "
                    f"{other.intent_summary}"
                )
                await self._notify_contention(other, claim, overlap)

        claim = await self.claims.create(claim)
        await redis_store.set_claim_ttl(claim.id, claim.ttl_minutes)

        return ClaimResult(
            claim=claim,
            contentions=contentions,
            warnings=warnings,
        )

    async def get_active(self, project_id: str) -> list[Claim]:
        return await self.claims.get_active(project_id)

    async def get_by_files(
        self, project_id: str, files: list[str],
    ) -> list[Claim]:
        return await self.claims.get_by_files(project_id, files)

    async def _notify_contention(
        self, existing_claim: Claim, new_claim: Claim, overlap: set[str],
    ) -> None:
        notif = Notification(
            target_session_id=existing_claim.session_id,
            type=NotificationType.CLAIM_CONTENTION,
            priority=NotificationPriority.WARNING,
            summary=(
                f"File contention: {new_claim.agent_id} is claiming "
                f"{', '.join(sorted(overlap))} which overlaps with your claim. "
                f"Their intent: {new_claim.intent_summary}"
            ),
            details={
                "new_claim_agent": new_claim.agent_id,
                "overlapping_files": sorted(overlap),
                "new_claim_intent": new_claim.intent_summary,
                "new_claim_risk": new_claim.risk_if_concurrent.value,
            },
        )
        await self.notifications.create(notif)
