"""FastAPI REST routes for the React frontend and human interaction."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from sitrep.storage.database import get_session
from sitrep.storage.repositories import (
    BranchRepo,
    ClaimRepo,
    DecisionRepo,
    DiscussionRepo,
    EscalationRepo,
    NotificationRepo,
    ProjectRepo,
    SessionRepo,
)
from sitrep.models.domain import DecisionStatus

router = APIRouter(prefix="/api", tags=["api"])


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

@router.get("/projects")
async def list_projects():
    async with get_session() as db:
        repo = ProjectRepo(db)
        projects = await repo.list_all()
    return [p.model_dump(mode="json") for p in projects]


class CreateProjectRequest(BaseModel):
    name: str
    repo_url: str | None = None
    commit_semantics: str = "strict"
    session_ttl_minutes: int = 30
    escalation_timeout_minutes: int = 15
    escalation_max_rounds: int = 5


@router.post("/projects")
async def create_project(req: CreateProjectRequest):
    from sitrep.models.domain import Project
    project = Project(name=req.name, repo_url=req.repo_url,
                      commit_semantics=req.commit_semantics,
                      session_ttl_minutes=req.session_ttl_minutes,
                      escalation_timeout_minutes=req.escalation_timeout_minutes,
                      escalation_max_rounds=req.escalation_max_rounds)
    async with get_session() as db:
        repo = ProjectRepo(db)
        from sitrep.models.db import ProjectRow
        row = ProjectRow(
            id=project.id, name=project.name, repo_url=project.repo_url,
            commit_semantics=project.commit_semantics,
            session_ttl_minutes=project.session_ttl_minutes,
            escalation_timeout_minutes=project.escalation_timeout_minutes,
            escalation_max_rounds=project.escalation_max_rounds,
        )
        db.add(row)
    return project.model_dump(mode="json")


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/sessions")
async def list_sessions(project_id: str, active_only: bool = True):
    async with get_session() as db:
        repo = SessionRepo(db)
        if active_only:
            sessions = await repo.get_active(project_id)
        else:
            from sqlalchemy import select
            from sitrep.models.db import SessionRow
            result = await db.execute(
                select(SessionRow)
                .where(SessionRow.project_id == project_id)
                .order_by(SessionRow.created_at.desc())
                .limit(100)
            )
            from sitrep.storage.repositories import _session_from_row
            sessions = [_session_from_row(r) for r in result.scalars()]
    return [s.model_dump(mode="json") for s in sessions]


@router.get("/sessions/{session_id}")
async def get_session_detail(session_id: str):
    async with get_session() as db:
        session = await SessionRepo(db).get(session_id)
        if not session:
            raise HTTPException(404, "Session not found")
        my_decisions = await DecisionRepo(db).get_by_session(session_id)
        claims = await ClaimRepo(db).get_active(session.project_id)
        my_claims = [c for c in claims if c.session_id == session_id]
    return {
        "session": session.model_dump(mode="json"),
        "claims": [c.model_dump(mode="json") for c in my_claims],
        "decisions": [d.model_dump(mode="json") for d in my_decisions],
    }


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/decisions")
async def list_decisions(project_id: str):
    async with get_session() as db:
        decisions = await DecisionRepo(db).get_active(project_id)
    return [d.model_dump(mode="json") for d in decisions]


@router.get("/decisions/{decision_id}")
async def get_decision_detail(decision_id: str):
    async with get_session() as db:
        decision = await DecisionRepo(db).get(decision_id)
        if not decision:
            raise HTTPException(404, "Decision not found")
        thread = await DiscussionRepo(db).get_thread(decision_id)
    return {
        "decision": decision.model_dump(mode="json"),
        "discussion": [e.model_dump(mode="json") for e in thread],
    }


class ResolveDecisionRequest(BaseModel):
    status: str
    resolved_by: str


@router.post("/decisions/{decision_id}/resolve")
async def resolve_decision(decision_id: str, req: ResolveDecisionRequest):
    async with get_session() as db:
        decision = await DecisionRepo(db).get(decision_id)
        if not decision:
            raise HTTPException(404, "Decision not found")
        await DecisionRepo(db).update_status(
            decision_id, DecisionStatus(req.status),
        )
        decision = await DecisionRepo(db).get(decision_id)
    return decision.model_dump(mode="json")


# ---------------------------------------------------------------------------
# Claims
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/claims")
async def list_claims(project_id: str):
    async with get_session() as db:
        claims = await ClaimRepo(db).get_active(project_id)
    return [c.model_dump(mode="json") for c in claims]


# ---------------------------------------------------------------------------
# Branches
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/branches")
async def list_branches(project_id: str):
    async with get_session() as db:
        branches = await BranchRepo(db).get_active(project_id)
    return [b.model_dump(mode="json") for b in branches]


# ---------------------------------------------------------------------------
# Escalations
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/escalations")
async def list_escalations(project_id: str):
    async with get_session() as db:
        escalations = await EscalationRepo(db).get_open(project_id)
    return [e.model_dump(mode="json") for e in escalations]


class ResolveEscalationRequest(BaseModel):
    resolution: str
    resolved_by: str
    decision_status: str = "accepted"


@router.post("/escalations/{escalation_id}/resolve")
async def resolve_escalation(escalation_id: str, req: ResolveEscalationRequest):
    async with get_session() as db:
        await EscalationRepo(db).resolve(
            escalation_id, req.resolution, req.resolved_by,
        )
        from sqlalchemy import select
        from sitrep.models.db import EscalationRow
        result = await db.execute(
            select(EscalationRow).where(EscalationRow.id == escalation_id)
        )
        esc_row = result.scalar_one_or_none()
        if esc_row:
            await DecisionRepo(db).update_status(
                esc_row.decision_id, DecisionStatus(req.decision_status),
            )
    return {"status": "resolved"}
