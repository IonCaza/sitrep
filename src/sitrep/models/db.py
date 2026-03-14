"""SQLAlchemy ORM models for PostgreSQL persistence."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from sitrep.models.domain import (
    BranchIntent,
    ClaimType,
    DecisionStatus,
    DiscussionPosition,
    EscalationStatus,
    NotificationPriority,
    NotificationType,
    RiskLevel,
    SessionStatus,
)


class Base(DeclarativeBase):
    pass


class ProjectRow(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    repo_url: Mapped[str | None] = mapped_column(Text)
    commit_semantics: Mapped[str] = mapped_column(String(20), default="strict")
    session_ttl_minutes: Mapped[int] = mapped_column(Integer, default=30)
    escalation_timeout_minutes: Mapped[int] = mapped_column(Integer, default=15)
    escalation_max_rounds: Mapped[int] = mapped_column(Integer, default=5)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    sessions: Mapped[list[SessionRow]] = relationship(back_populates="project")


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    agent_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id"), nullable=False, index=True
    )
    task: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[list[str]] = mapped_column(JSON, default=list)
    branch: Mapped[str | None] = mapped_column(String(255))
    branch_intent: Mapped[BranchIntent] = mapped_column(
        Enum(BranchIntent), default=BranchIntent.FEATURE
    )
    repo_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus), default=SessionStatus.ACTIVE, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_heartbeat: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str | None] = mapped_column(Text)

    project: Mapped[ProjectRow] = relationship(back_populates="sessions")
    decisions: Mapped[list[DecisionRow]] = relationship(back_populates="session")
    claims: Mapped[list[ClaimRow]] = relationship(back_populates="session")
    notifications: Mapped[list[NotificationRow]] = relationship(
        back_populates="session"
    )


class DecisionRow(Base):
    __tablename__ = "decisions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id"), nullable=False, index=True
    )
    agent_id: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    affects: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[DecisionStatus] = mapped_column(
        Enum(DecisionStatus), default=DecisionStatus.PROPOSED, index=True
    )
    superseded_by: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[SessionRow] = relationship(back_populates="decisions")
    discussion_entries: Mapped[list[DiscussionEntryRow]] = relationship(
        back_populates="decision"
    )


class DiscussionEntryRow(Base):
    __tablename__ = "discussion_entries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    decision_id: Mapped[str] = mapped_column(
        ForeignKey("decisions.id"), nullable=False, index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id"), nullable=False
    )
    agent_id: Mapped[str] = mapped_column(String(255), nullable=False)
    position: Mapped[DiscussionPosition] = mapped_column(
        Enum(DiscussionPosition), nullable=False
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_alternative: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    decision: Mapped[DecisionRow] = relationship(
        back_populates="discussion_entries"
    )


class ClaimRow(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id"), nullable=False, index=True
    )
    agent_id: Mapped[str] = mapped_column(String(255), nullable=False)
    files: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    claim_type: Mapped[ClaimType] = mapped_column(
        Enum(ClaimType), default=ClaimType.EXCLUSIVE
    )
    intent_summary: Mapped[str] = mapped_column(Text, default="")
    interfaces_affected: Mapped[list[str]] = mapped_column(
        JSON, default=list
    )
    patterns_introduced: Mapped[list[str]] = mapped_column(
        JSON, default=list
    )
    risk_if_concurrent: Mapped[RiskLevel] = mapped_column(
        Enum(RiskLevel), default=RiskLevel.MEDIUM
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_heartbeat: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ttl_minutes: Mapped[int] = mapped_column(Integer, default=30)

    session: Mapped[SessionRow] = relationship(back_populates="claims")


class NotificationRow(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    target_session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id"), nullable=False, index=True
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType), nullable=False
    )
    priority: Mapped[NotificationPriority] = mapped_column(
        Enum(NotificationPriority), default=NotificationPriority.INFO
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[SessionRow] = relationship(back_populates="notifications")


class CommitSignalRow(Base):
    __tablename__ = "commit_signals"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id"), nullable=False, index=True
    )
    sha: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    branch: Mapped[str] = mapped_column(String(255), nullable=False)
    author: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    files_changed: Mapped[list[str]] = mapped_column(JSON, default=list)
    repo_url: Mapped[str | None] = mapped_column(Text)
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("sessions.id"), index=True
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class BranchInfoRow(Base):
    __tablename__ = "branches"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id"), nullable=False, index=True
    )
    branch_name: Mapped[str] = mapped_column(String(255), nullable=False)
    repo_url: Mapped[str | None] = mapped_column(Text)
    intent: Mapped[BranchIntent] = mapped_column(
        Enum(BranchIntent), default=BranchIntent.FEATURE
    )
    divergence_point: Mapped[str | None] = mapped_column(String(40))
    commits_ahead: Mapped[int] = mapped_column(Integer, default=0)
    active_session_id: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class EscalationRow(Base):
    __tablename__ = "escalations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id"), nullable=False, index=True
    )
    decision_id: Mapped[str] = mapped_column(
        ForeignKey("decisions.id"), nullable=False, index=True
    )
    status: Mapped[EscalationStatus] = mapped_column(
        Enum(EscalationStatus), default=EscalationStatus.OPEN, index=True
    )
    reason: Mapped[str] = mapped_column(Text, default="")
    resolution: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
