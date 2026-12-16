"""WebSocket Connection Manager for real-time match countdowns, agent telemetry & alerts."""

from __future__ import annotations

from collections import deque
from typing import Any
from fastapi import WebSocket

from app.domain.entities.models import utc_now


class RealtimeEventBus:
    """Broadcasts live platform events to connected browser dashboards and retains recent buffer."""

    def __init__(self, max_recent: int = 80) -> None:
        self._connections: set[WebSocket] = set()
        self.recent_notifications: deque[dict[str, Any]] = deque(maxlen=max_recent)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def broadcast(self, event_type: str, title: str, payload: dict[str, Any] | None = None) -> None:
        event = {
            "type": event_type,
            "title": title,
            "payload": payload or {},
            "timestamp": utc_now().isoformat(),
        }
        self.recent_notifications.appendleft(event)
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)


event_bus = RealtimeEventBus()
