"""Git hook receiver endpoints."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from sitrep.workers.tasks import process_commit_signal

router = APIRouter(prefix="/api/hooks", tags=["hooks"])


class CommitHookPayload(BaseModel):
    project_id: str = "default"
    sha: str
    branch: str
    author: str
    message: str
    files_changed: list[str] = []
    repo_url: str | None = None
    session_id: str | None = None


class PushHookPayload(BaseModel):
    project_id: str = "default"
    branch: str
    sha: str
    event: str = "push"


@router.post("/commit")
async def receive_commit(payload: CommitHookPayload):
    """Receive a commit notification from a git post-commit hook."""
    process_commit_signal.delay(payload.model_dump(mode="json"))
    return {"status": "accepted", "sha": payload.sha}


@router.post("/push")
async def receive_push(payload: PushHookPayload):
    """Receive a push notification from a git post-push hook/alias."""
    return {"status": "accepted", "branch": payload.branch}
