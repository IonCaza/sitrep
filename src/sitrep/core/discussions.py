"""Agent-to-agent conversation controller for decision discussions."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.config import settings
from sitrep.models.domain import (
    DecisionStatus,
    DiscussionEntry,
    DiscussionPosition,
    DiscussRequest,
    DiscussResult,
    Escalation,
    EscalationStatus,
    Notification,
    NotificationPriority,
    NotificationType,
)
from sitrep.storage.repositories import (
    DecisionRepo,
    DiscussionRepo,
    EscalationRepo,
    NotificationRepo,
)


class DiscussionController:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.discussions = DiscussionRepo(db)
        self.decisions = DecisionRepo(db)
        self.escalations = EscalationRepo(db)
        self.notifications = NotificationRepo(db)

    async def discuss(
        self, req: DiscussRequest, session_id: str, agent_id: str,
    ) -> DiscussResult:
        decision = await self.decisions.get(req.decision_id)
        if not decision:
            raise ValueError(f"Decision {req.decision_id} not found")

        entry = DiscussionEntry(
            decision_id=req.decision_id,
            session_id=session_id,
            agent_id=agent_id,
            position=req.position,
            message=req.message,
            proposed_alternative=req.proposed_alternative,
        )
        entry = await self.discussions.create(entry)
        thread = await self.discussions.get_thread(req.decision_id)

        resolution: str | None = None

        if req.position == DiscussionPosition.ALIGN:
            all_aligned = all(
                e.position == DiscussionPosition.ALIGN
                for e in thread
                if e.agent_id != decision.agent_id
            )
            if all_aligned and len(thread) > 0:
                await self.decisions.update_status(
                    req.decision_id, DecisionStatus.ACCEPTED
                )
                resolution = "accepted"
                decision = await self.decisions.get(req.decision_id)

        elif req.position == DiscussionPosition.COUNTER:
            if decision.status != DecisionStatus.CONTESTED:
                await self.decisions.update_status(
                    req.decision_id, DecisionStatus.CONTESTED
                )
                decision = await self.decisions.get(req.decision_id)

            await self._notify_author(decision, entry)

            rounds = await self.discussions.count_rounds(req.decision_id)
            if rounds >= settings.escalation_max_rounds:
                resolution = await self._escalate(decision)

        elif req.position == DiscussionPosition.WITHDRAW:
            remaining_counters = [
                e for e in thread
                if e.position == DiscussionPosition.COUNTER
                and e.agent_id != agent_id
            ]
            if not remaining_counters:
                await self.decisions.update_status(
                    req.decision_id, DecisionStatus.PROPOSED
                )
                decision = await self.decisions.get(req.decision_id)

        return DiscussResult(
            entry=entry,
            decision=decision,
            thread=thread,
            resolution=resolution,
        )

    async def _notify_author(
        self, decision: Decision, entry: DiscussionEntry,
    ) -> None:
        notif = Notification(
            target_session_id=decision.session_id,
            type=NotificationType.DECISION_CONTESTED,
            priority=NotificationPriority.ACTION_REQUIRED,
            summary=(
                f"Your decision '{decision.decision}' in category "
                f"'{decision.category}' is contested by {entry.agent_id}. "
                f"Alternative: {entry.proposed_alternative or 'N/A'}. "
                f"Reason: {entry.message}"
            ),
            details={
                "decision_id": decision.id,
                "contester_agent_id": entry.agent_id,
                "proposed_alternative": entry.proposed_alternative,
                "message": entry.message,
            },
        )
        await self.notifications.create(notif)

    async def _escalate(self, decision: Decision) -> str:
        existing = await self.escalations.get_by_decision(decision.id)
        if existing:
            return "escalated"

        escalation = Escalation(
            project_id=decision.project_id,
            decision_id=decision.id,
            reason=(
                f"Decision '{decision.decision}' in category "
                f"'{decision.category}' could not be resolved after "
                f"{settings.escalation_max_rounds} discussion rounds."
            ),
        )
        await self.escalations.create(escalation)
        return "escalated"
