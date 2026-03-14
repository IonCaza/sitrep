"""Data access layer for all domain objects."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.models.db import (
    BranchInfoRow,
    ClaimRow,
    CommitSignalRow,
    DecisionRow,
    DiscussionEntryRow,
    EscalationRow,
    NotificationRow,
    ProjectRow,
    SessionRow,
)
from sitrep.models.domain import (
    BranchInfo,
    BranchIntent,
    Claim,
    CommitSignal,
    Decision,
    DecisionStatus,
    DiscussionEntry,
    Escalation,
    EscalationStatus,
    Notification,
    Project,
    Session,
    SessionStatus,
)


# ---------------------------------------------------------------------------
# Conversion helpers
# ---------------------------------------------------------------------------

def _session_from_row(row: SessionRow) -> Session:
    return Session(
        id=row.id,
        agent_id=row.agent_id,
        project_id=row.project_id,
        task=row.task,
        scope=row.scope or [],
        branch=row.branch,
        branch_intent=row.branch_intent,
        repo_url=row.repo_url,
        status=row.status,
        created_at=row.created_at,
        last_heartbeat=row.last_heartbeat,
        completed_at=row.completed_at,
        summary=row.summary,
    )


def _decision_from_row(row: DecisionRow) -> Decision:
    return Decision(
        id=row.id,
        session_id=row.session_id,
        project_id=row.project_id,
        agent_id=row.agent_id,
        category=row.category,
        decision=row.decision,
        rationale=row.rationale,
        affects=row.affects or [],
        status=row.status,
        superseded_by=row.superseded_by,
        created_at=row.created_at,
    )


def _discussion_entry_from_row(row: DiscussionEntryRow) -> DiscussionEntry:
    return DiscussionEntry(
        id=row.id,
        decision_id=row.decision_id,
        session_id=row.session_id,
        agent_id=row.agent_id,
        position=row.position,
        message=row.message,
        proposed_alternative=row.proposed_alternative,
        created_at=row.created_at,
    )


def _claim_from_row(row: ClaimRow) -> Claim:
    return Claim(
        id=row.id,
        session_id=row.session_id,
        project_id=row.project_id,
        agent_id=row.agent_id,
        files=row.files or [],
        claim_type=row.claim_type,
        intent_summary=row.intent_summary,
        interfaces_affected=row.interfaces_affected or [],
        patterns_introduced=row.patterns_introduced or [],
        risk_if_concurrent=row.risk_if_concurrent,
        created_at=row.created_at,
        last_heartbeat=row.last_heartbeat,
        ttl_minutes=row.ttl_minutes,
    )


def _notification_from_row(row: NotificationRow) -> Notification:
    return Notification(
        id=row.id,
        target_session_id=row.target_session_id,
        type=row.type,
        priority=row.priority,
        summary=row.summary,
        details=row.details or {},
        delivered=row.delivered,
        created_at=row.created_at,
    )


def _branch_from_row(row: BranchInfoRow) -> BranchInfo:
    return BranchInfo(
        id=row.id,
        project_id=row.project_id,
        branch_name=row.branch_name,
        repo_url=row.repo_url,
        intent=row.intent,
        divergence_point=row.divergence_point,
        commits_ahead=row.commits_ahead,
        active_session_id=row.active_session_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _escalation_from_row(row: EscalationRow) -> Escalation:
    return Escalation(
        id=row.id,
        project_id=row.project_id,
        decision_id=row.decision_id,
        status=row.status,
        reason=row.reason,
        resolution=row.resolution,
        resolved_by=row.resolved_by,
        created_at=row.created_at,
        resolved_at=row.resolved_at,
    )


# ---------------------------------------------------------------------------
# Project
# ---------------------------------------------------------------------------

class ProjectRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, project_id: str) -> Project | None:
        row = await self.db.get(ProjectRow, project_id)
        if not row:
            return None
        return Project(
            id=row.id,
            name=row.name,
            repo_url=row.repo_url,
            commit_semantics=row.commit_semantics,
            session_ttl_minutes=row.session_ttl_minutes,
            escalation_timeout_minutes=row.escalation_timeout_minutes,
            escalation_max_rounds=row.escalation_max_rounds,
            created_at=row.created_at,
        )

    async def get_by_repo_url(self, repo_url: str) -> Project | None:
        result = await self.db.execute(
            select(ProjectRow).where(ProjectRow.repo_url == repo_url)
        )
        row = result.scalar_one_or_none()
        if not row:
            return None
        return Project(
            id=row.id,
            name=row.name,
            repo_url=row.repo_url,
            commit_semantics=row.commit_semantics,
            session_ttl_minutes=row.session_ttl_minutes,
            escalation_timeout_minutes=row.escalation_timeout_minutes,
            escalation_max_rounds=row.escalation_max_rounds,
            created_at=row.created_at,
        )

    async def get_or_create_default(self, project_id: str) -> Project:
        existing = await self.get(project_id)
        if existing:
            return existing
        row = ProjectRow(id=project_id, name="default")
        self.db.add(row)
        await self.db.flush()
        return await self.get(project_id)  # type: ignore[return-value]

    async def resolve(
        self, project_id: str | None, repo_url: str | None,
    ) -> Project:
        """Resolve project by ID, then by repo_url, then auto-create."""
        if project_id:
            existing = await self.get(project_id)
            if existing:
                if repo_url and not existing.repo_url:
                    await self.db.execute(
                        update(ProjectRow)
                        .where(ProjectRow.id == project_id)
                        .values(repo_url=repo_url)
                    )
                return existing
        if repo_url:
            by_url = await self.get_by_repo_url(repo_url)
            if by_url:
                return by_url
        pid = project_id or "default"
        return await self.get_or_create_default(pid)

    async def list_all(self) -> list[Project]:
        result = await self.db.execute(select(ProjectRow))
        return [
            Project(
                id=r.id, name=r.name, repo_url=r.repo_url,
                commit_semantics=r.commit_semantics,
                session_ttl_minutes=r.session_ttl_minutes,
                escalation_timeout_minutes=r.escalation_timeout_minutes,
                escalation_max_rounds=r.escalation_max_rounds,
                created_at=r.created_at,
            )
            for r in result.scalars()
        ]


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

class SessionRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, session: Session) -> Session:
        row = SessionRow(
            id=session.id,
            agent_id=session.agent_id,
            project_id=session.project_id,
            task=session.task,
            scope=session.scope,
            branch=session.branch,
            branch_intent=session.branch_intent,
            repo_url=session.repo_url,
            status=session.status,
        )
        self.db.add(row)
        await self.db.flush()
        return session

    async def get(self, session_id: str) -> Session | None:
        row = await self.db.get(SessionRow, session_id)
        return _session_from_row(row) if row else None

    async def get_active(self, project_id: str) -> list[Session]:
        result = await self.db.execute(
            select(SessionRow).where(
                SessionRow.project_id == project_id,
                SessionRow.status == SessionStatus.ACTIVE,
            )
        )
        return [_session_from_row(r) for r in result.scalars()]

    async def heartbeat(self, session_id: str) -> None:
        await self.db.execute(
            update(SessionRow)
            .where(SessionRow.id == session_id)
            .values(last_heartbeat=datetime.now(UTC))
        )

    async def complete(self, session_id: str, summary: str | None) -> Session | None:
        now = datetime.now(UTC)
        await self.db.execute(
            update(SessionRow)
            .where(SessionRow.id == session_id)
            .values(
                status=SessionStatus.COMPLETED,
                completed_at=now,
                summary=summary,
            )
        )
        return await self.get(session_id)

    async def expire(self, session_id: str) -> None:
        await self.db.execute(
            update(SessionRow)
            .where(SessionRow.id == session_id)
            .values(
                status=SessionStatus.EXPIRED,
                completed_at=datetime.now(UTC),
            )
        )

    async def get_recent(
        self, project_id: str, limit: int = 50,
    ) -> list[Session]:
        result = await self.db.execute(
            select(SessionRow)
            .where(SessionRow.project_id == project_id)
            .order_by(SessionRow.created_at.desc())
            .limit(limit)
        )
        return [_session_from_row(r) for r in result.scalars()]

    async def get_stale(self, ttl_minutes: int) -> list[Session]:
        cutoff = datetime.now(UTC) - timedelta(minutes=ttl_minutes)
        result = await self.db.execute(
            select(SessionRow).where(
                SessionRow.status == SessionStatus.ACTIVE,
                SessionRow.last_heartbeat < cutoff,
            )
        )
        return [_session_from_row(r) for r in result.scalars()]


# ---------------------------------------------------------------------------
# Decision
# ---------------------------------------------------------------------------

class DecisionRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, decision: Decision) -> Decision:
        row = DecisionRow(
            id=decision.id,
            session_id=decision.session_id,
            project_id=decision.project_id,
            agent_id=decision.agent_id,
            category=decision.category,
            decision=decision.decision,
            rationale=decision.rationale,
            affects=decision.affects,
            status=decision.status,
        )
        self.db.add(row)
        await self.db.flush()
        return decision

    async def get(self, decision_id: str) -> Decision | None:
        row = await self.db.get(DecisionRow, decision_id)
        return _decision_from_row(row) if row else None

    async def get_by_category(
        self, project_id: str, category: str
    ) -> list[Decision]:
        result = await self.db.execute(
            select(DecisionRow).where(
                DecisionRow.project_id == project_id,
                DecisionRow.category == category,
                DecisionRow.status.in_([
                    DecisionStatus.PROPOSED,
                    DecisionStatus.ACCEPTED,
                    DecisionStatus.CONTESTED,
                ]),
            )
        )
        return [_decision_from_row(r) for r in result.scalars()]

    async def get_active(self, project_id: str) -> list[Decision]:
        result = await self.db.execute(
            select(DecisionRow).where(
                DecisionRow.project_id == project_id,
                DecisionRow.status.in_([
                    DecisionStatus.PROPOSED,
                    DecisionStatus.ACCEPTED,
                    DecisionStatus.CONTESTED,
                ]),
            )
        )
        return [_decision_from_row(r) for r in result.scalars()]

    async def update_status(
        self, decision_id: str, status: DecisionStatus,
        superseded_by: str | None = None,
    ) -> None:
        values: dict = {"status": status}
        if superseded_by:
            values["superseded_by"] = superseded_by
        await self.db.execute(
            update(DecisionRow)
            .where(DecisionRow.id == decision_id)
            .values(**values)
        )

    async def get_by_session(self, session_id: str) -> list[Decision]:
        result = await self.db.execute(
            select(DecisionRow).where(DecisionRow.session_id == session_id)
        )
        return [_decision_from_row(r) for r in result.scalars()]

    async def orphan_by_session(self, session_id: str) -> int:
        result = await self.db.execute(
            update(DecisionRow)
            .where(
                DecisionRow.session_id == session_id,
                DecisionRow.status == DecisionStatus.PROPOSED,
            )
            .values(status=DecisionStatus.ORPHANED)
        )
        return result.rowcount  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Discussion
# ---------------------------------------------------------------------------

class DiscussionRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, entry: DiscussionEntry) -> DiscussionEntry:
        row = DiscussionEntryRow(
            id=entry.id,
            decision_id=entry.decision_id,
            session_id=entry.session_id,
            agent_id=entry.agent_id,
            position=entry.position,
            message=entry.message,
            proposed_alternative=entry.proposed_alternative,
        )
        self.db.add(row)
        await self.db.flush()
        return entry

    async def get_thread(self, decision_id: str) -> list[DiscussionEntry]:
        result = await self.db.execute(
            select(DiscussionEntryRow)
            .where(DiscussionEntryRow.decision_id == decision_id)
            .order_by(DiscussionEntryRow.created_at)
        )
        return [_discussion_entry_from_row(r) for r in result.scalars()]

    async def count_rounds(self, decision_id: str) -> int:
        thread = await self.get_thread(decision_id)
        return len(thread)


# ---------------------------------------------------------------------------
# Claim
# ---------------------------------------------------------------------------

class ClaimRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, claim: Claim) -> Claim:
        row = ClaimRow(
            id=claim.id,
            session_id=claim.session_id,
            project_id=claim.project_id,
            agent_id=claim.agent_id,
            files=claim.files,
            claim_type=claim.claim_type,
            intent_summary=claim.intent_summary,
            interfaces_affected=claim.interfaces_affected,
            patterns_introduced=claim.patterns_introduced,
            risk_if_concurrent=claim.risk_if_concurrent,
            ttl_minutes=claim.ttl_minutes,
        )
        self.db.add(row)
        await self.db.flush()
        return claim

    async def get_active(self, project_id: str) -> list[Claim]:
        result = await self.db.execute(
            select(ClaimRow)
            .join(SessionRow)
            .where(
                ClaimRow.project_id == project_id,
                SessionRow.status == SessionStatus.ACTIVE,
            )
        )
        return [_claim_from_row(r) for r in result.scalars()]

    async def get_by_files(
        self, project_id: str, files: list[str]
    ) -> list[Claim]:
        active = await self.get_active(project_id)
        return [
            c for c in active
            if set(c.files) & set(files)
        ]

    async def release_by_session(self, session_id: str) -> int:
        result = await self.db.execute(
            select(ClaimRow).where(ClaimRow.session_id == session_id)
        )
        rows = list(result.scalars())
        for row in rows:
            await self.db.delete(row)
        return len(rows)

    async def heartbeat(self, session_id: str) -> None:
        await self.db.execute(
            update(ClaimRow)
            .where(ClaimRow.session_id == session_id)
            .values(last_heartbeat=datetime.now(UTC))
        )


# ---------------------------------------------------------------------------
# Notification
# ---------------------------------------------------------------------------

class NotificationRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, notification: Notification) -> Notification:
        row = NotificationRow(
            id=notification.id,
            target_session_id=notification.target_session_id,
            type=notification.type,
            priority=notification.priority,
            summary=notification.summary,
            details=notification.details,
            delivered=False,
        )
        self.db.add(row)
        await self.db.flush()
        return notification

    async def get_pending(self, session_id: str) -> list[Notification]:
        result = await self.db.execute(
            select(NotificationRow)
            .where(
                NotificationRow.target_session_id == session_id,
                NotificationRow.delivered == False,  # noqa: E712
            )
            .order_by(NotificationRow.created_at)
        )
        return [_notification_from_row(r) for r in result.scalars()]

    async def mark_delivered(self, notification_ids: list[str]) -> None:
        if not notification_ids:
            return
        await self.db.execute(
            update(NotificationRow)
            .where(NotificationRow.id.in_(notification_ids))
            .values(delivered=True)
        )


# ---------------------------------------------------------------------------
# CommitSignal
# ---------------------------------------------------------------------------

class CommitSignalRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, signal: CommitSignal) -> CommitSignal:
        row = CommitSignalRow(
            id=signal.id,
            project_id=signal.project_id,
            sha=signal.sha,
            branch=signal.branch,
            author=signal.author,
            message=signal.message,
            files_changed=signal.files_changed,
            repo_url=signal.repo_url,
            session_id=signal.session_id,
        )
        self.db.add(row)
        await self.db.flush()
        return signal

    async def get_by_branch(
        self, project_id: str, branch: str, limit: int = 50
    ) -> list[CommitSignal]:
        result = await self.db.execute(
            select(CommitSignalRow)
            .where(
                CommitSignalRow.project_id == project_id,
                CommitSignalRow.branch == branch,
            )
            .order_by(CommitSignalRow.timestamp.desc())
            .limit(limit)
        )
        return [
            CommitSignal(
                id=r.id, project_id=r.project_id, sha=r.sha,
                branch=r.branch, author=r.author, message=r.message,
                files_changed=r.files_changed or [],
                repo_url=r.repo_url, session_id=r.session_id,
                timestamp=r.timestamp,
            )
            for r in result.scalars()
        ]


# ---------------------------------------------------------------------------
# Branch
# ---------------------------------------------------------------------------

class BranchRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def upsert(self, branch: BranchInfo) -> BranchInfo:
        existing = await self.db.execute(
            select(BranchInfoRow).where(
                BranchInfoRow.project_id == branch.project_id,
                BranchInfoRow.branch_name == branch.branch_name,
            )
        )
        row = existing.scalar_one_or_none()
        if row:
            row.intent = branch.intent
            row.divergence_point = branch.divergence_point
            row.commits_ahead = branch.commits_ahead
            row.active_session_id = branch.active_session_id
            row.updated_at = datetime.now(UTC)
        else:
            row = BranchInfoRow(
                id=branch.id,
                project_id=branch.project_id,
                branch_name=branch.branch_name,
                repo_url=branch.repo_url,
                intent=branch.intent,
                divergence_point=branch.divergence_point,
                commits_ahead=branch.commits_ahead,
                active_session_id=branch.active_session_id,
            )
            self.db.add(row)
        await self.db.flush()
        return branch

    async def get_active(self, project_id: str) -> list[BranchInfo]:
        result = await self.db.execute(
            select(BranchInfoRow).where(
                BranchInfoRow.project_id == project_id,
            )
        )
        return [_branch_from_row(r) for r in result.scalars()]

    async def get_feature_branches(self, project_id: str) -> list[BranchInfo]:
        result = await self.db.execute(
            select(BranchInfoRow).where(
                BranchInfoRow.project_id == project_id,
                BranchInfoRow.intent == BranchIntent.FEATURE,
            )
        )
        return [_branch_from_row(r) for r in result.scalars()]


# ---------------------------------------------------------------------------
# Escalation
# ---------------------------------------------------------------------------

class EscalationRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, escalation: Escalation) -> Escalation:
        row = EscalationRow(
            id=escalation.id,
            project_id=escalation.project_id,
            decision_id=escalation.decision_id,
            status=escalation.status,
            reason=escalation.reason,
        )
        self.db.add(row)
        await self.db.flush()
        return escalation

    async def get_open(self, project_id: str) -> list[Escalation]:
        result = await self.db.execute(
            select(EscalationRow).where(
                EscalationRow.project_id == project_id,
                EscalationRow.status == EscalationStatus.OPEN,
            )
        )
        return [_escalation_from_row(r) for r in result.scalars()]

    async def resolve(
        self, escalation_id: str, resolution: str, resolved_by: str,
    ) -> None:
        await self.db.execute(
            update(EscalationRow)
            .where(EscalationRow.id == escalation_id)
            .values(
                status=EscalationStatus.RESOLVED,
                resolution=resolution,
                resolved_by=resolved_by,
                resolved_at=datetime.now(UTC),
            )
        )

    async def get_by_decision(self, decision_id: str) -> Escalation | None:
        result = await self.db.execute(
            select(EscalationRow).where(
                EscalationRow.decision_id == decision_id,
            )
        )
        row = result.scalar_one_or_none()
        return _escalation_from_row(row) if row else None
