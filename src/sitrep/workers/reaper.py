"""Stale session reaper and escalation timeout checker."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sitrep.config import settings
from sitrep.core.sessions import SessionManager
from sitrep.models.domain import (
    DecisionStatus,
    Escalation,
    Notification,
    NotificationPriority,
    NotificationType,
)
from sitrep.storage.database import get_worker_session
from sitrep.storage.repositories import (
    DecisionRepo,
    DiscussionRepo,
    EscalationRepo,
    NotificationRepo,
    ProjectRepo,
)

logger = logging.getLogger(__name__)


async def reap_stale() -> None:
    """Find and expire sessions past their TTL."""
    async with get_worker_session() as db:
        mgr = SessionManager(db)
        stale = await mgr.get_stale_sessions()

        for session in stale:
            logger.info(
                "Reaping stale session %s (agent=%s, task=%s)",
                session.id, session.agent_id, session.task,
            )
            await mgr.expire_session(session.id)

        if stale:
            logger.info("Reaped %d stale sessions", len(stale))


async def check_escalations() -> None:
    """Auto-escalate contested decisions that have timed out."""
    async with get_worker_session() as db:
        projects = await ProjectRepo(db).list_all()

        for project in projects:
            timeout = project.escalation_timeout_minutes
            max_rounds = project.escalation_max_rounds
            decisions = await DecisionRepo(db).get_active(project.id)

            for decision in decisions:
                if decision.status != DecisionStatus.CONTESTED:
                    continue

                existing = await EscalationRepo(db).get_by_decision(decision.id)
                if existing:
                    continue

                thread = await DiscussionRepo(db).get_thread(decision.id)
                if not thread:
                    continue

                last_entry = thread[-1]
                age = datetime.now(UTC) - last_entry.created_at.replace(tzinfo=UTC)
                rounds = len(thread)

                if age > timedelta(minutes=timeout) or rounds >= max_rounds:
                    escalation = Escalation(
                        project_id=project.id,
                        decision_id=decision.id,
                        reason=(
                            f"Decision '{decision.decision}' in category "
                            f"'{decision.category}' unresolved after "
                            f"{rounds} rounds / {age.total_seconds() / 60:.0f} min."
                        ),
                    )
                    await EscalationRepo(db).create(escalation)

                    notif = Notification(
                        target_session_id=decision.session_id,
                        type=NotificationType.ESCALATION_CREATED,
                        priority=NotificationPriority.ACTION_REQUIRED,
                        summary=(
                            f"Decision '{decision.decision}' escalated to humans. "
                            f"Reason: unresolved after {rounds} discussion rounds."
                        ),
                        details={
                            "decision_id": decision.id,
                            "escalation_id": escalation.id,
                        },
                    )
                    await NotificationRepo(db).create(notif)

                    logger.info(
                        "Escalated decision %s (%s) in project %s",
                        decision.id, decision.category, project.id,
                    )
