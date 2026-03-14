"""Session manager with TTL, heartbeat, and auto-reap."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.config import settings
from sitrep.models.domain import (
    BeginRequest,
    BeginResult,
    BranchInfo,
    BranchIntent,
    EndResult,
    Session,
    SessionStatus,
    StatusResult,
)
from sitrep.storage import redis as redis_store
from sitrep.storage.repositories import (
    BranchRepo,
    ClaimRepo,
    DecisionRepo,
    ProjectRepo,
    SessionRepo,
)


class SessionManager:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.sessions = SessionRepo(db)
        self.projects = ProjectRepo(db)
        self.decisions = DecisionRepo(db)
        self.claims = ClaimRepo(db)
        self.branches = BranchRepo(db)

    async def begin(
        self, req: BeginRequest, project_id: str,
    ) -> BeginResult:
        agent_id = req.agent_id or "anonymous"
        project = await self.projects.get_or_create_default(project_id)

        session = Session(
            agent_id=agent_id,
            project_id=project_id,
            task=req.task,
            scope=req.scope,
            branch=req.branch,
            branch_intent=req.branch_intent,
            repo_url=req.repo_url,
        )
        session = await self.sessions.create(session)
        ttl = project.session_ttl_minutes or settings.session_ttl_minutes
        await redis_store.set_heartbeat(session.id, ttl)

        if req.branch:
            branch_info = BranchInfo(
                project_id=project_id,
                branch_name=req.branch,
                repo_url=req.repo_url,
                intent=req.branch_intent,
                active_session_id=session.id,
            )
            await self.branches.upsert(branch_info)

        active_sessions = await self.sessions.get_active(project_id)
        active_sessions = [s for s in active_sessions if s.id != session.id]

        active_claims = await self.claims.get_active(project_id)
        recent_decisions = await self.decisions.get_active(project_id)

        warnings = self._detect_scope_overlap(session, active_sessions)

        return BeginResult(
            session=session,
            active_sessions=active_sessions,
            active_claims=active_claims,
            recent_decisions=recent_decisions,
            warnings=warnings,
        )

    async def status(
        self, session_id: str, progress: str, files_changed: list[str],
    ) -> StatusResult | None:
        session = await self.sessions.get(session_id)
        if not session or session.status != SessionStatus.ACTIVE:
            return None

        await self.sessions.heartbeat(session_id)
        project = await self.projects.get(session.project_id)
        ttl = (project.session_ttl_minutes if project else settings.session_ttl_minutes)
        await redis_store.refresh_heartbeat(session_id, ttl)
        await self.claims.heartbeat(session_id)

        session = await self.sessions.get(session_id)
        new_context: list[str] = []

        if files_changed:
            contentions = await self.claims.get_by_files(
                session.project_id, files_changed
            )
            other_claims = [
                c for c in contentions if c.session_id != session_id
            ]
            if other_claims:
                agents = {c.agent_id for c in other_claims}
                new_context.append(
                    f"Files you changed overlap with claims by: {', '.join(agents)}"
                )

        return StatusResult(session=session, new_context=new_context)

    async def end(
        self, session_id: str, summary: str,
        files_changed: list[str], decisions_made: list[str],
    ) -> EndResult | None:
        session = await self.sessions.get(session_id)
        if not session:
            return None

        claims_released = await self.claims.release_by_session(session_id)
        await redis_store.remove_heartbeat(session_id)
        session = await self.sessions.complete(session_id, summary)

        return EndResult(
            session=session,
            decisions_finalized=len(decisions_made),
            claims_released=claims_released,
        )

    async def expire_session(self, session_id: str) -> None:
        """Called by the reaper for stale sessions."""
        await self.claims.release_by_session(session_id)
        await self.decisions.orphan_by_session(session_id)
        await self.sessions.expire(session_id)
        await redis_store.remove_heartbeat(session_id)

    async def get_stale_sessions(self) -> list[Session]:
        return await self.sessions.get_stale(settings.session_ttl_minutes)

    def _detect_scope_overlap(
        self, new_session: Session, active: list[Session],
    ) -> list[str]:
        warnings: list[str] = []
        new_scope = set(new_session.scope)
        if not new_scope:
            return warnings

        for other in active:
            if other.branch_intent in (
                BranchIntent.SPIKE, BranchIntent.ANALYSIS,
            ):
                continue
            overlap = new_scope & set(other.scope)
            if overlap:
                warnings.append(
                    f"Scope overlap with session {other.id} "
                    f"(agent={other.agent_id}, task='{other.task}'): "
                    f"{', '.join(sorted(overlap))}"
                )
        return warnings
