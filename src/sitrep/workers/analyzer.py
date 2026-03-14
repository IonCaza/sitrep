"""Branch divergence analysis and commit signal processing."""

from __future__ import annotations

import logging

from sitrep.core.topology import TopologyTracker
from sitrep.models.domain import (
    BranchInfo,
    CommitSignal,
    Notification,
    NotificationPriority,
    NotificationType,
)
from sitrep.storage.database import get_worker_session
from sitrep.storage.repositories import (
    NotificationRepo,
    ProjectRepo,
    SessionRepo,
)

logger = logging.getLogger(__name__)


async def analyze_all_projects() -> None:
    """Run divergence analysis for all registered projects."""
    async with get_worker_session() as db:
        projects = await ProjectRepo(db).list_all()

        for project in projects:
            tracker = TopologyTracker(db)
            divergences = await tracker.analyze_divergence(project.id)

            if divergences:
                logger.info(
                    "Project %s: found %d branch divergences",
                    project.id, len(divergences),
                )

            sessions = await SessionRepo(db).get_active(project.id)
            session_branches = {s.branch: s for s in sessions if s.branch}

            for div in divergences:
                for branch_key in ("branch_a", "branch_b"):
                    branch_name = div[branch_key]
                    session = session_branches.get(branch_name)
                    if session:
                        other_branch = (
                            div["branch_b"]
                            if branch_key == "branch_a"
                            else div["branch_a"]
                        )
                        notif = Notification(
                            target_session_id=session.id,
                            type=NotificationType.BRANCH_DIVERGENCE,
                            priority=NotificationPriority.WARNING,
                            summary=(
                                f"Your branch '{branch_name}' has "
                                f"{div['overlap_count']} file(s) overlapping "
                                f"with branch '{other_branch}': "
                                f"{', '.join(div['overlapping_files'][:5])}"
                            ),
                            details=div,
                        )
                        await NotificationRepo(db).create(notif)


async def process_commit(signal_data: dict) -> None:
    """Process a commit signal received from a git hook."""
    async with get_worker_session() as db:
        signal = CommitSignal(**signal_data)
        tracker = TopologyTracker(db)
        await tracker.record_commit(signal)

        if signal.branch:
            branches = await tracker.get_active_branches(signal.project_id)
            existing = next(
                (b for b in branches if b.branch_name == signal.branch),
                None,
            )
            if existing:
                existing.commits_ahead += 1
                await tracker.register_branch(existing)
            else:
                branch_info = BranchInfo(
                    project_id=signal.project_id,
                    branch_name=signal.branch,
                    repo_url=signal.repo_url,
                )
                await tracker.register_branch(branch_info)

        logger.info(
            "Processed commit %s on branch %s (project=%s)",
            signal.sha[:8], signal.branch, signal.project_id,
        )
