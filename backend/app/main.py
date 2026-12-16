"""
BetQuant AI — FastAPI Application Entrypoint.

Bootstraps Clean Architecture database, automatically starts the persistent
APScheduler Real-Time Watching & Autonomous Multi-Agent Workflow Engine,
and exposes REST + WebSocket endpoints.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.application.workflows.autonomous_workflow import workflow_service
from app.config import get_settings
from app.infrastructure.scheduler.watching_engine import watching_engine
from app.presentation.api.routers import (
    admin,
    agents,
    betway,
    dashboard,
    fixtures,
    intelligence,
)
from app.presentation.ws.connection_manager import event_bus


settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    workflow_service.initialize_system()
    watching_engine.start(run_initial_cycle=True)
    yield
    watching_engine.stop()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Quantitative Sports Betting Intelligence Platform — Multi-Agent Analysis, "
        "Dixon-Coles/Bayesian/Monte Carlo Modelling, Betway Mozambique Market Monitor & Admin Control Plane."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(betway.router)
app.include_router(fixtures.router)
app.include_router(intelligence.router)
app.include_router(agents.router)
app.include_router(admin.router)


@app.get("/api/health", tags=["System"])
def health_check() -> dict[str, Any]:
    return {
        "status": "OK",
        "platform": settings.app_name,
        "version": "1.0.0",
        "scheduler": watching_engine.status_snapshot(),
    }


@app.websocket("/ws/live")
async def live_telemetry_ws(websocket: WebSocket) -> None:
    await event_bus.connect(websocket)
    try:
        await websocket.send_json(
            {
                "type": "CONNECTED",
                "title": "Connected to BetQuant AI Real-Time Watching Engine",
                "payload": watching_engine.status_snapshot(),
            }
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        event_bus.disconnect(websocket)
    except Exception:
        event_bus.disconnect(websocket)
