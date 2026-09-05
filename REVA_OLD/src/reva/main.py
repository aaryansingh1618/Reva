"""Reva FastAPI application — the central API gateway."""

import sys
from contextlib import asynccontextmanager

# Force UTF-8 output on Windows.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from reva import __app_name__, __version__
from reva.config import settings

# ─────────────────────────────────────────────
# Routers
# ─────────────────────────────────────────────

from reva.agent.router import (
    get_agent_service,
    router as agent_router,
)
from reva.automation.router import router as automation_router
from reva.brain.router import router as brain_router
from reva.coder.router import router as coder_router
from reva.context.router import router as context_router
from reva.devices.router import router as devices_router
from reva.glasses.router import router as glasses_router
from reva.health.router import router as health_router
from reva.knowledge.router import router as knowledge_router
from reva.learning.router import router as learning_router
from reva.memory.router import router as memory_router
from reva.notifications.router import router as notifications_router
from reva.personality.router import router as personality_router
from reva.planner.router import router as planner_router
from reva.security.router import router as security_router
from reva.vision.router import router as vision_router
from reva.voice.router import router as voice_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""

    # ── Startup ────────────────────────────────
    settings.ensure_directories()

    # Initialize memory.
    from reva.dependencies import get_memory_service

    memory = get_memory_service()
    await memory.initialize()

    # Start proactive agent scheduler.
    agent = get_agent_service()
    agent.start()

    print()
    print(f"{__app_name__} v{__version__} is online!")
    print(f"LLM Model  : {settings.ollama_model}")
    print(f"Ollama     : {settings.ollama_host}")
    print("Agent Loop : Active")
    print(
        f"API Docs   : "
        f"http://{settings.host}:{settings.port}/docs"
    )
    print()

    try:
        yield
    finally:
        # ── Shutdown ───────────────────────────
        try:
            await agent.stop()
        except Exception:
            pass

        try:
            await memory.close()
        except Exception:
            pass

        print()
        print(f"{__app_name__} is shutting down.")
        print()


def create_app() -> FastAPI:
    """Create and configure the Reva FastAPI application."""

    app = FastAPI(
        title=__app_name__,
        description="Your AI Operating System for Life",
        version=__version__,
        lifespan=lifespan,
    )

    # ── CORS ───────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.debug else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── System endpoints ──────────────────────
    @app.get("/", tags=["system"])
    async def root():
        return {
            "name": __app_name__,
            "version": __version__,
            "status": "online",
            "model": settings.ollama_model,
        }

    @app.get("/health", tags=["system"])
    async def health():
        return {
            "status": "healthy",
            "service": "reva",
            "version": __version__,
        }

    # ── Core systems ──────────────────────────
    app.include_router(
        brain_router,
        prefix="/brain",
        tags=["brain"],
    )

    app.include_router(
        memory_router,
        prefix="/memory",
        tags=["memory"],
    )

    app.include_router(
        voice_router,
        prefix="/voice",
        tags=["voice"],
    )

    app.include_router(
        personality_router,
        prefix="/personality",
        tags=["personality"],
    )

    # ── Automation / intelligence ─────────────
    app.include_router(
        planner_router,
        prefix="/planner",
        tags=["planner"],
    )

    app.include_router(
        automation_router,
        prefix="/automation",
        tags=["automation"],
    )

    app.include_router(
        vision_router,
        prefix="/vision",
        tags=["vision"],
    )

    app.include_router(
        knowledge_router,
        prefix="/knowledge",
        tags=["knowledge"],
    )

    app.include_router(
        coder_router,
        prefix="/coder",
        tags=["coder"],
    )

    app.include_router(
        devices_router,
        prefix="/devices",
        tags=["devices"],
    )

    app.include_router(
        notifications_router,
        prefix="/notifications",
        tags=["notifications"],
    )

    # ── Advanced systems ──────────────────────
    app.include_router(
        learning_router,
        prefix="/learning",
        tags=["learning"],
    )

    app.include_router(
        health_router,
        prefix="/health",
        tags=["health"],
    )

    app.include_router(
        security_router,
        prefix="/security",
        tags=["security"],
    )

    # ── Agent / context / glasses ─────────────
    app.include_router(
        agent_router,
        prefix="/agent",
        tags=["agent"],
    )

    app.include_router(
        glasses_router,
        prefix="/glasses",
        tags=["glasses"],
    )

    app.include_router(
        context_router,
        prefix="/context",
        tags=["context"],
    )

    return app


# Application instance used by:
# uvicorn reva.main:app
app = create_app()