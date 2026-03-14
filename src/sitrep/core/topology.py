"""Branch topology tracker: divergence points and cross-branch analysis."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from sitrep.models.domain import BranchInfo, BranchIntent, CommitSignal
from sitrep.storage.repositories import BranchRepo, CommitSignalRepo


class TopologyTracker:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.branches = BranchRepo(db)
        self.commits = CommitSignalRepo(db)

    async def register_branch(self, branch: BranchInfo) -> BranchInfo:
        return await self.branches.upsert(branch)

    async def get_active_branches(self, project_id: str) -> list[BranchInfo]:
        return await self.branches.get_active(project_id)

    async def get_feature_branches(self, project_id: str) -> list[BranchInfo]:
        return await self.branches.get_feature_branches(project_id)

    async def record_commit(self, signal: CommitSignal) -> CommitSignal:
        return await self.commits.create(signal)

    async def get_branch_commits(
        self, project_id: str, branch: str, limit: int = 50,
    ) -> list[CommitSignal]:
        return await self.commits.get_by_branch(project_id, branch, limit)

    async def analyze_divergence(
        self, project_id: str,
    ) -> list[dict]:
        """
        Analyze divergence between active feature branches.
        Returns pairs of branches with overlapping file changes.
        """
        branches = await self.branches.get_feature_branches(project_id)
        divergences = []

        branch_files: dict[str, set[str]] = {}
        for branch in branches:
            commits = await self.commits.get_by_branch(
                project_id, branch.branch_name, limit=100
            )
            files: set[str] = set()
            for c in commits:
                files.update(c.files_changed)
            branch_files[branch.branch_name] = files

        branch_names = list(branch_files.keys())
        for i, name_a in enumerate(branch_names):
            for name_b in branch_names[i + 1:]:
                overlap = branch_files[name_a] & branch_files[name_b]
                if overlap:
                    divergences.append({
                        "branch_a": name_a,
                        "branch_b": name_b,
                        "overlapping_files": sorted(overlap),
                        "overlap_count": len(overlap),
                    })

        return divergences
