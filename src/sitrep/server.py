"""Combined FastMCP + FastAPI server entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sitrep.api.hooks import router as hooks_router
from sitrep.api.routes import router as api_router
from sitrep.api.websocket import router as ws_router
from sitrep.config import settings
from sitrep.mcp.tools import mcp
from sitrep.storage.database import close_db, init_db
from sitrep.storage.redis import close_redis

mcp_app = mcp.http_app(path="/mcp")


@asynccontextmanager
async def lifespan(application: FastAPI):
    await init_db()
    async with mcp_app.lifespan(application):
        yield
    await close_db()
    await close_redis()


app = FastAPI(
    title="Sitrep",
    description="Real-time parallel development coordination",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.include_router(hooks_router)
app.include_router(ws_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.mount("/mcp", mcp_app)
