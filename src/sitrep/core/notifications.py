"""Per-agent notification accumulator -- pull-based delivery."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.models.domain import Notification
from sitrep.storage.repositories import NotificationRepo


class NotificationAccumulator:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.notifications = NotificationRepo(db)

    async def drain(self, session_id: str) -> list[Notification]:
        """Retrieve all pending notifications and mark them as delivered."""
        pending = await self.notifications.get_pending(session_id)
        if pending:
            await self.notifications.mark_delivered(
                [n.id for n in pending]
            )
        return pending

    async def push(self, notification: Notification) -> Notification:
        """Queue a notification for delivery on the target session's next pull."""
        return await self.notifications.create(notification)
