"""Redis connection and helpers for real-time state."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import redis.asyncio as aioredis

from sitrep.config import settings

_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _pool
    if _pool is None:
        _pool = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
        )
    return _pool


async def close_redis() -> None:
    global _pool
    if _pool:
        await _pool.aclose()
        _pool = None


# ---------------------------------------------------------------------------
# Session heartbeat
# ---------------------------------------------------------------------------

def _heartbeat_key(session_id: str) -> str:
    return f"sitrep:heartbeat:{session_id}"


async def set_heartbeat(session_id: str, ttl_minutes: int) -> None:
    r = await get_redis()
    await r.setex(
        _heartbeat_key(session_id),
        ttl_minutes * 60,
        datetime.now(UTC).isoformat(),
    )


async def refresh_heartbeat(session_id: str, ttl_minutes: int) -> None:
    await set_heartbeat(session_id, ttl_minutes)


async def check_heartbeat(session_id: str) -> bool:
    r = await get_redis()
    return await r.exists(_heartbeat_key(session_id)) > 0


async def remove_heartbeat(session_id: str) -> None:
    r = await get_redis()
    await r.delete(_heartbeat_key(session_id))


# ---------------------------------------------------------------------------
# Claim TTL tracking
# ---------------------------------------------------------------------------

def _claim_key(claim_id: str) -> str:
    return f"sitrep:claim_ttl:{claim_id}"


async def set_claim_ttl(claim_id: str, ttl_minutes: int) -> None:
    r = await get_redis()
    await r.setex(
        _claim_key(claim_id),
        ttl_minutes * 60,
        datetime.now(UTC).isoformat(),
    )


async def check_claim_alive(claim_id: str) -> bool:
    r = await get_redis()
    return await r.exists(_claim_key(claim_id)) > 0


async def remove_claim_ttl(claim_id: str) -> None:
    r = await get_redis()
    await r.delete(_claim_key(claim_id))


# ---------------------------------------------------------------------------
# WebSocket pub/sub for frontend
# ---------------------------------------------------------------------------

CHANNEL_PREFIX = "sitrep:events"


async def publish_event(project_id: str, event_type: str, data: dict) -> None:
    r = await get_redis()
    channel = f"{CHANNEL_PREFIX}:{project_id}"
    payload = json.dumps({"type": event_type, "data": data})
    await r.publish(channel, payload)


async def subscribe_events(project_id: str):
    """Return a pubsub object subscribed to project events."""
    r = await get_redis()
    pubsub = r.pubsub()
    await pubsub.subscribe(f"{CHANNEL_PREFIX}:{project_id}")
    return pubsub
