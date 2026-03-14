"""Pydantic domain models for the sitrep coordination protocol."""

from __future__ import annotations

import enum
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def _uuid() -> str:
    return uuid4().hex


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class SessionStatus(str, enum.Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    EXPIRED = "expired"


class BranchIntent(str, enum.Enum):
    FEATURE = "feature"
    SPIKE = "spike"
    EXPERIMENT = "experiment"
    ANALYSIS = "analysis"
    HOTFIX = "hotfix"


class ClaimType(str, enum.Enum):
    EXCLUSIVE = "exclusive"
    SHARED = "shared"


class RiskLevel(str, enum.Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class DecisionStatus(str, enum.Enum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    CONTESTED = "contested"
    SUPERSEDED = "superseded"
    ORPHANED = "orphaned"


class DiscussionPosition(str, enum.Enum):
    ALIGN = "align"
    COUNTER = "counter"
    QUESTION = "question"
    WITHDRAW = "withdraw"


class NotificationType(str, enum.Enum):
    DECISION_PROPOSED = "decision_proposed"
    DECISION_CONTESTED = "decision_contested"
    DECISION_ACCEPTED = "decision_accepted"
    CLAIM_CONTENTION = "claim_contention"
    BRANCH_DIVERGENCE = "branch_divergence"
    ESCALATION_CREATED = "escalation_created"
    ESCALATION_RESOLVED = "escalation_resolved"
    SESSION_EXPIRED = "session_expired"


class NotificationPriority(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    ACTION_REQUIRED = "action_required"


class EscalationStatus(str, enum.Enum):
    OPEN = "open"
    RESOLVED = "resolved"


# ---------------------------------------------------------------------------
# Request models (MCP tool inputs)
# ---------------------------------------------------------------------------

class BeginRequest(BaseModel):
    task: str
    scope: list[str] = Field(default_factory=list)
    branch: str | None = None
    branch_intent: BranchIntent = BranchIntent.FEATURE
    repo_url: str | None = None
    agent_id: str | None = None

class DecideRequest(BaseModel):
    category: str
    decision: str
    rationale: str
    affects: list[str] = Field(default_factory=list)

class DiscussRequest(BaseModel):
    decision_id: str
    position: DiscussionPosition
    message: str
    proposed_alternative: str | None = None

class ClaimRequest(BaseModel):
    files: list[str]
    claim_type: ClaimType = ClaimType.EXCLUSIVE
    intent_summary: str = ""
    interfaces_affected: list[str] = Field(default_factory=list)
    patterns_introduced: list[str] = Field(default_factory=list)
    risk_if_concurrent: RiskLevel = RiskLevel.MEDIUM

class StatusRequest(BaseModel):
    progress: str
    files_changed: list[str] = Field(default_factory=list)

class QueryRequest(BaseModel):
    question: str
    scope: str | None = None

class EndRequest(BaseModel):
    summary: str
    files_changed: list[str] = Field(default_factory=list)
    decisions_made: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Core domain objects
# ---------------------------------------------------------------------------

class Session(BaseModel):
    id: str = Field(default_factory=_uuid)
    agent_id: str
    project_id: str
    task: str
    scope: list[str] = Field(default_factory=list)
    branch: str | None = None
    branch_intent: BranchIntent = BranchIntent.FEATURE
    repo_url: str | None = None
    status: SessionStatus = SessionStatus.ACTIVE
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_heartbeat: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
    summary: str | None = None


class Decision(BaseModel):
    id: str = Field(default_factory=_uuid)
    session_id: str
    project_id: str
    agent_id: str
    category: str
    decision: str
    rationale: str
    affects: list[str] = Field(default_factory=list)
    status: DecisionStatus = DecisionStatus.PROPOSED
    superseded_by: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DiscussionEntry(BaseModel):
    id: str = Field(default_factory=_uuid)
    decision_id: str
    session_id: str
    agent_id: str
    position: DiscussionPosition
    message: str
    proposed_alternative: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Claim(BaseModel):
    id: str = Field(default_factory=_uuid)
    session_id: str
    project_id: str
    agent_id: str
    files: list[str]
    claim_type: ClaimType = ClaimType.EXCLUSIVE
    intent_summary: str = ""
    interfaces_affected: list[str] = Field(default_factory=list)
    patterns_introduced: list[str] = Field(default_factory=list)
    risk_if_concurrent: RiskLevel = RiskLevel.MEDIUM
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_heartbeat: datetime = Field(default_factory=lambda: datetime.now(UTC))
    ttl_minutes: int = 30


class Notification(BaseModel):
    id: str = Field(default_factory=_uuid)
    target_session_id: str
    type: NotificationType
    priority: NotificationPriority
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    delivered: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CommitSignal(BaseModel):
    id: str = Field(default_factory=_uuid)
    project_id: str
    sha: str
    branch: str
    author: str
    message: str
    files_changed: list[str] = Field(default_factory=list)
    repo_url: str | None = None
    session_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class BranchInfo(BaseModel):
    id: str = Field(default_factory=_uuid)
    project_id: str
    branch_name: str
    repo_url: str | None = None
    intent: BranchIntent = BranchIntent.FEATURE
    divergence_point: str | None = None
    commits_ahead: int = 0
    active_session_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Escalation(BaseModel):
    id: str = Field(default_factory=_uuid)
    project_id: str
    decision_id: str
    status: EscalationStatus = EscalationStatus.OPEN
    reason: str = ""
    resolution: str | None = None
    resolved_by: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None


class Project(BaseModel):
    id: str = Field(default_factory=_uuid)
    name: str
    repo_url: str | None = None
    commit_semantics: str = "strict"
    session_ttl_minutes: int = 30
    escalation_timeout_minutes: int = 15
    escalation_max_rounds: int = 5
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


# ---------------------------------------------------------------------------
# Response wrapper -- every MCP tool returns this
# ---------------------------------------------------------------------------

class SitrepResponse(BaseModel):
    result: Any = None
    notifications: list[Notification] = Field(default_factory=list)
    session_valid: bool = True


# ---------------------------------------------------------------------------
# Composite response payloads
# ---------------------------------------------------------------------------

class BeginResult(BaseModel):
    session: Session
    active_sessions: list[Session] = Field(default_factory=list)
    active_claims: list[Claim] = Field(default_factory=list)
    recent_decisions: list[Decision] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DecideResult(BaseModel):
    decision: Decision
    conflicts: list[Decision] = Field(default_factory=list)
    aligned_with: list[Decision] = Field(default_factory=list)


class DiscussResult(BaseModel):
    entry: DiscussionEntry
    decision: Decision
    thread: list[DiscussionEntry] = Field(default_factory=list)
    resolution: str | None = None


class ClaimResult(BaseModel):
    claim: Claim
    contentions: list[Claim] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class StatusResult(BaseModel):
    session: Session
    new_context: list[str] = Field(default_factory=list)


class QueryResult(BaseModel):
    decisions: list[Decision] = Field(default_factory=list)
    active_sessions: list[Session] = Field(default_factory=list)
    recent_sessions: list[Session] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    branches: list[BranchInfo] = Field(default_factory=list)
    escalations: list[Escalation] = Field(default_factory=list)
    summary: str = ""


class EndResult(BaseModel):
    session: Session
    decisions_finalized: int = 0
    claims_released: int = 0
