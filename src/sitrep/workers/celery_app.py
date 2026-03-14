"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from sitrep.config import settings

celery_app = Celery(
    "sitrep",
    broker=settings.celery_broker_url,
    include=["sitrep.workers.tasks"],
)

celery_app.conf.update(
    result_backend=settings.celery_broker_url,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "reap-stale-sessions": {
            "task": "sitrep.workers.tasks.reap_stale_sessions",
            "schedule": settings.reaper_interval_seconds,
        },
        "analyze-branch-divergence": {
            "task": "sitrep.workers.tasks.analyze_branch_divergence",
            "schedule": 300,  # every 5 minutes
        },
        "check-escalation-timeouts": {
            "task": "sitrep.workers.tasks.check_escalation_timeouts",
            "schedule": 60,
        },
    },
)
