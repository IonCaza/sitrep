"""Conflict detection engine: scope overlap, decision conflicts, risk scoring."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.models.domain import (
    BranchIntent,
    Claim,
    ClaimType,
    Decision,
    DecisionStatus,
    RiskLevel,
    Session,
)
from sitrep.storage.repositories import ClaimRepo, DecisionRepo, SessionRepo


class ConflictDetector:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.sessions = SessionRepo(db)
        self.decisions = DecisionRepo(db)
        self.claims = ClaimRepo(db)

    async def check_scope_overlaps(
        self, project_id: str, session_id: str, scope: list[str],
    ) -> list[dict]:
        """Find active sessions whose scope overlaps with the given scope."""
        if not scope:
            return []

        active = await self.sessions.get_active(project_id)
        scope_set = set(scope)
        overlaps = []

        for other in active:
            if other.id == session_id:
                continue
            if other.branch_intent in (BranchIntent.SPIKE, BranchIntent.ANALYSIS):
                continue
            other_scope = set(other.scope)
            common = scope_set & other_scope
            if common:
                overlaps.append({
                    "session_id": other.id,
                    "agent_id": other.agent_id,
                    "task": other.task,
                    "overlapping_scope": sorted(common),
                    "branch_intent": other.branch_intent.value,
                })
        return overlaps

    async def check_file_contentions(
        self, project_id: str, files: list[str], exclude_session: str | None = None,
    ) -> list[dict]:
        """Check for active claims on the specified files."""
        claims = await self.claims.get_by_files(project_id, files)
        contentions = []

        for claim in claims:
            if claim.session_id == exclude_session:
                continue
            overlap = set(files) & set(claim.files)
            contentions.append({
                "claim_id": claim.id,
                "agent_id": claim.agent_id,
                "overlapping_files": sorted(overlap),
                "claim_type": claim.claim_type.value,
                "intent_summary": claim.intent_summary,
                "risk_if_concurrent": claim.risk_if_concurrent.value,
                "interfaces_affected": claim.interfaces_affected,
                "patterns_introduced": claim.patterns_introduced,
            })
        return contentions

    async def check_decision_conflicts(
        self, project_id: str, category: str, proposed_decision: str,
    ) -> dict:
        """Check for conflicting or aligned decisions in the same category."""
        existing = await self.decisions.get_by_category(project_id, category)

        conflicts = [
            d for d in existing
            if d.decision.lower() != proposed_decision.lower()
            and d.status in (DecisionStatus.PROPOSED, DecisionStatus.ACCEPTED)
        ]
        aligned = [
            d for d in existing
            if d.decision.lower() == proposed_decision.lower()
            and d.status in (DecisionStatus.PROPOSED, DecisionStatus.ACCEPTED)
        ]

        return {
            "conflicts": [
                {
                    "decision_id": d.id,
                    "agent_id": d.agent_id,
                    "decision": d.decision,
                    "rationale": d.rationale,
                    "status": d.status.value,
                }
                for d in conflicts
            ],
            "aligned": [
                {
                    "decision_id": d.id,
                    "agent_id": d.agent_id,
                    "decision": d.decision,
                }
                for d in aligned
            ],
        }

    async def assess_merge_risk(
        self, project_id: str, session_id: str,
    ) -> dict:
        """Produce an overall risk assessment for a session's current work."""
        session = await self.sessions.get(session_id)
        if not session:
            return {"risk": "unknown", "details": "Session not found"}

        scope_overlaps = await self.check_scope_overlaps(
            project_id, session_id, session.scope
        )
        claims = await self.claims.get_active(project_id)
        my_claims = [c for c in claims if c.session_id == session_id]
        my_files = []
        for c in my_claims:
            my_files.extend(c.files)

        file_contentions = await self.check_file_contentions(
            project_id, my_files, exclude_session=session_id
        )

        high_risk = any(
            c["risk_if_concurrent"] == RiskLevel.HIGH.value
            for c in file_contentions
        )

        risk_level = "high" if high_risk else (
            "medium" if file_contentions or scope_overlaps else "low"
        )

        return {
            "risk": risk_level,
            "scope_overlaps": len(scope_overlaps),
            "file_contentions": len(file_contentions),
            "details": {
                "scope_overlaps": scope_overlaps,
                "file_contentions": file_contentions,
            },
        }
