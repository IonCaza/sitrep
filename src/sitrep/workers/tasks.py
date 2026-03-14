"""Celery task definitions for background processing."""

from __future__ import annotations

import asyncio
import logging

from sitrep.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async function from a sync Celery task."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="sitrep.workers.tasks.reap_stale_sessions")
def reap_stale_sessions():
    """Find and expire sessions that have exceeded their TTL without heartbeat."""
    from sitrep.workers.reaper import reap_stale
    _run_async(reap_stale())


@celery_app.task(name="sitrep.workers.tasks.analyze_branch_divergence")
def analyze_branch_divergence():
    """Analyze branch topology and detect divergence between active branches."""
    from sitrep.workers.analyzer import analyze_all_projects
    _run_async(analyze_all_projects())


@celery_app.task(name="sitrep.workers.tasks.check_escalation_timeouts")
def check_escalation_timeouts():
    """Check for contested decisions that have exceeded the escalation timeout."""
    from sitrep.workers.reaper import check_escalations
    _run_async(check_escalations())


@celery_app.task(name="sitrep.workers.tasks.process_commit_signal")
def process_commit_signal(signal_data: dict):
    """Process an incoming commit signal from a git hook."""
    from sitrep.workers.analyzer import process_commit
    _run_async(process_commit(signal_data))
