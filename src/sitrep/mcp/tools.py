"""FastMCP tool definitions -- all 7 agent-facing tools.

Every tool response is wrapped in SitrepResponse which carries pending
notifications piggy-backed onto the tool-specific result.
"""

from __future__ import annotations

from fastmcp import FastMCP

from sitrep.core.claims import FileClaimManager
from sitrep.core.conflicts import ConflictDetector
from sitrep.core.decisions import DecisionRegistry
from sitrep.core.discussions import DiscussionController
from sitrep.core.notifications import NotificationAccumulator
from sitrep.core.sessions import SessionManager
from sitrep.core.topology import TopologyTracker
from sitrep.models.domain import (
    BeginRequest,
    BranchIntent,
    ClaimRequest,
    ClaimType,
    DecideRequest,
    DiscussionPosition,
    DiscussRequest,
    EndRequest,
    QueryRequest,
    RiskLevel,
    SitrepResponse,
    StatusRequest,
)
from sitrep.storage.database import get_session

mcp = FastMCP(
    "Sitrep",
    instructions=(
        "Sitrep is a coordination system for parallel development. "
        "Use these tools to register your work session, record architectural "
        "decisions, claim files you are modifying, and query the shared "
        "knowledge store. Every response includes pending notifications -- "
        "always check the notifications field and act on action_required items.\n\n"
        "IMPORTANT: Before your first sitrep call, read the file .sitrep/config.yaml "
        "from the repository root. It contains the project_id and configuration for "
        "this repository. Pass the project_id from that file into sitrep_begin. "
        "Also run `git config user.name` to get your agent_id and "
        "`git remote get-url origin` to get the repo_url. Pass all three to sitrep_begin."
    ),
)

DEFAULT_PROJECT = "default"


async def _wrap(session_id: str | None, result) -> dict:
    """Wrap any result with pending notifications for the session."""
    notifications = []
    if session_id:
        async with get_session() as db:
            acc = NotificationAccumulator(db)
            notifications = await acc.drain(session_id)
    resp = SitrepResponse(
        result=result,
        notifications=notifications,
        session_valid=True,
    )
    return resp.model_dump(mode="json")


# --- Context holder for active session (per-tool-call, not global) ---
_active_sessions: dict[str, dict] = {}


@mcp.tool
async def sitrep_begin(
    task: str,
    scope: list[str] | None = None,
    branch: str | None = None,
    branch_intent: str = "feature",
    repo_url: str | None = None,
    agent_id: str | None = None,
    project_id: str | None = None,
) -> dict:
    """Start a sitrep work session. Call this BEFORE starting any work.

    Before calling this, read .sitrep/config.yaml from the repo root to get
    project_id. Run `git config user.name` for agent_id and
    `git remote get-url origin` for repo_url.

    Returns a briefing with: your session info, all active sessions by other
    agents, active file claims, recent architectural decisions, and warnings
    about overlapping scope.

    Args:
        task: Description of what you are about to do.
        scope: Files or directories you expect to modify.
        branch: Git branch you are working on.
        branch_intent: One of: feature, spike, experiment, analysis, hotfix.
        repo_url: Repository URL (from `git remote get-url origin`).
        agent_id: Your unique agent identifier (from `git config user.name` or a consistent name).
        project_id: Project identifier (from .sitrep/config.yaml). Auto-resolved from repo_url if omitted.
    """
    req = BeginRequest(
        task=task,
        scope=scope or [],
        branch=branch,
        branch_intent=BranchIntent(branch_intent),
        repo_url=repo_url,
        agent_id=agent_id,
    )

    async with get_session() as db:
        from sitrep.storage.repositories import ProjectRepo
        project = await ProjectRepo(db).resolve(project_id, repo_url)
        pid = project.id
        mgr = SessionManager(db)
        result = await mgr.begin(req, pid)

    _active_sessions[result.session.id] = {
        "agent_id": result.session.agent_id,
        "project_id": pid,
    }
    return await _wrap(result.session.id, result.model_dump(mode="json"))


@mcp.tool
async def sitrep_decide(
    session_id: str,
    category: str,
    decision: str,
    rationale: str,
    affects: list[str] | None = None,
) -> dict:
    """Record an architectural decision.

    Call this when you choose an ORM, auth pattern, API style, dependency,
    naming convention, or any structural choice. Other agents will see this
    decision and either align with it or propose alternatives.

    Args:
        session_id: Your active session ID from sitrep_begin.
        category: Decision category (e.g., 'orm', 'auth', 'api-design').
        decision: What you decided (e.g., 'SQLAlchemy with asyncpg').
        rationale: Why you made this choice.
        affects: Files or areas affected by this decision.
    """
    info = _active_sessions.get(session_id, {})
    req = DecideRequest(
        category=category,
        decision=decision,
        rationale=rationale,
        affects=affects or [],
    )

    async with get_session() as db:
        registry = DecisionRegistry(db)
        result = await registry.record(
            req, session_id,
            info.get("project_id", DEFAULT_PROJECT),
            info.get("agent_id", "anonymous"),
        )

    return await _wrap(session_id, result.model_dump(mode="json"))


@mcp.tool
async def sitrep_discuss(
    session_id: str,
    decision_id: str,
    position: str,
    message: str,
    proposed_alternative: str | None = None,
) -> dict:
    """Participate in a discussion about an architectural decision.

    Use this when you see a proposed or contested decision that you want
    to align with, counter, question, or withdraw from.

    Args:
        session_id: Your active session ID from sitrep_begin.
        decision_id: ID of the decision to discuss.
        position: Your position -- one of: align, counter, question, withdraw.
        message: Your reasoning or question.
        proposed_alternative: If countering, your alternative proposal.
    """
    info = _active_sessions.get(session_id, {})
    req = DiscussRequest(
        decision_id=decision_id,
        position=DiscussionPosition(position),
        message=message,
        proposed_alternative=proposed_alternative,
    )

    async with get_session() as db:
        controller = DiscussionController(db)
        result = await controller.discuss(
            req, session_id, info.get("agent_id", "anonymous"),
        )

    return await _wrap(session_id, result.model_dump(mode="json"))


@mcp.tool
async def sitrep_claim(
    session_id: str,
    files: list[str],
    claim_type: str = "exclusive",
    intent_summary: str = "",
    interfaces_affected: list[str] | None = None,
    patterns_introduced: list[str] | None = None,
    risk_if_concurrent: str = "medium",
) -> dict:
    """Claim files you are about to modify.

    Provide rich context so other agents can decide whether to wait or
    proceed when they see your claim. Include what you are changing, which
    interfaces are affected, and your assessment of the merge risk.

    Args:
        session_id: Your active session ID from sitrep_begin.
        files: List of file paths you are claiming.
        claim_type: 'exclusive' for heavy modification, 'shared' for minor.
        intent_summary: What you are doing to these files.
        interfaces_affected: Which interfaces or APIs are affected.
        patterns_introduced: New patterns or conventions you are introducing.
        risk_if_concurrent: Your risk assessment -- high, medium, or low.
    """
    info = _active_sessions.get(session_id, {})
    req = ClaimRequest(
        files=files,
        claim_type=ClaimType(claim_type),
        intent_summary=intent_summary,
        interfaces_affected=interfaces_affected or [],
        patterns_introduced=patterns_introduced or [],
        risk_if_concurrent=RiskLevel(risk_if_concurrent),
    )

    async with get_session() as db:
        mgr = FileClaimManager(db)
        result = await mgr.claim(
            req, session_id,
            info.get("project_id", DEFAULT_PROJECT),
            info.get("agent_id", "anonymous"),
        )

    return await _wrap(session_id, result.model_dump(mode="json"))


@mcp.tool
async def sitrep_query(
    question: str,
    scope: str | None = None,
    session_id: str | None = None,
    project_id: str | None = None,
    repo_url: str | None = None,
    include_history: bool = False,
) -> dict:
    """Query the sitrep knowledge store.

    Ask about active sessions, architectural decisions, file claims, branch
    topology, or anything else about the current state of parallel work.

    Args:
        question: What you want to know.
        scope: Optional scope to narrow the query (e.g., a file path or area).
        session_id: Your session ID if you have one (for notifications).
        project_id: Project identifier (from .sitrep/config.yaml). Auto-resolved from repo_url if omitted.
        repo_url: Repository URL for auto-resolving the project.
        include_history: If true, also return completed and expired sessions.
    """
    async with get_session() as db:
        from sitrep.storage.repositories import (
            ClaimRepo,
            DecisionRepo,
            EscalationRepo,
            ProjectRepo,
            SessionRepo,
            BranchRepo,
        )
        project = await ProjectRepo(db).resolve(project_id, repo_url)
        pid = project.id
        sessions = await SessionRepo(db).get_active(pid)
        decisions = await DecisionRepo(db).get_active(pid)
        claims = await ClaimRepo(db).get_active(pid)
        branches = await BranchRepo(db).get_active(pid)
        escalations = await EscalationRepo(db).get_open(pid)

        recent_sessions: list = []
        if include_history:
            recent_sessions = await SessionRepo(db).get_recent(pid, limit=50)

    from sitrep.models.domain import QueryResult
    result = QueryResult(
        decisions=decisions,
        active_sessions=sessions,
        claims=claims,
        branches=branches,
        escalations=escalations,
        recent_sessions=recent_sessions,
        summary=f"Query: {question}. Scope: {scope or 'all'}. "
                f"Found {len(sessions)} active sessions, "
                f"{len(decisions)} decisions, {len(claims)} claims, "
                f"{len(branches)} branches, {len(escalations)} open escalations."
                + (f" {len(recent_sessions)} recent sessions." if include_history else ""),
    )

    return await _wrap(session_id, result.model_dump(mode="json"))


@mcp.tool
async def sitrep_status(
    session_id: str,
    progress: str,
    files_changed: list[str] | None = None,
) -> dict:
    """Report progress and check for updates. This is your heartbeat.

    Call this periodically (at minimum after each commit) to:
    1. Keep your session alive (prevents auto-reap).
    2. Receive pending notifications from other agents.
    3. Report what you've accomplished so far.

    Args:
        session_id: Your active session ID from sitrep_begin.
        progress: What you have done since your last status update.
        files_changed: Files you have modified since last update.
    """
    async with get_session() as db:
        mgr = SessionManager(db)
        result = await mgr.status(
            session_id, progress, files_changed or [],
        )

    if result is None:
        return await _wrap(
            None,
            {"error": "Session not found or not active", "session_valid": False},
        )

    return await _wrap(session_id, result.model_dump(mode="json"))


@mcp.tool
async def sitrep_end(
    session_id: str,
    summary: str,
    files_changed: list[str] | None = None,
    decisions_made: list[str] | None = None,
) -> dict:
    """End your work session. ALWAYS call this when you are done.

    This releases all your file claims, finalizes your decisions, and
    records the session for history. Call this even if your task failed.

    Args:
        session_id: Your active session ID from sitrep_begin.
        summary: Summary of what you accomplished.
        files_changed: All files you modified during this session.
        decisions_made: IDs of decisions you recorded during this session.
    """
    async with get_session() as db:
        mgr = SessionManager(db)
        result = await mgr.end(
            session_id, summary,
            files_changed or [],
            decisions_made or [],
        )

    _active_sessions.pop(session_id, None)

    if result is None:
        return await _wrap(
            None,
            {"error": "Session not found"},
        )

    return await _wrap(session_id, result.model_dump(mode="json"))
