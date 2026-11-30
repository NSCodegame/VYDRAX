"""VYDRAX WebSocket — real-time event broadcasting."""
import asyncio
import json
import logging
from typing import Dict, List, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy import select

from app.core.security import decode_access_token
from app.database.session import AsyncSessionLocal
from app.models.user import User

router = APIRouter()
logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections, keyed by user_id."""

    def __init__(self):
        self._connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        self._connections.setdefault(user_id, []).append(websocket)
        logger.info("WS connected: user=%s total=%d", user_id, self.total)

    def disconnect(self, websocket: WebSocket, user_id: str):
        conns = self._connections.get(user_id, [])
        if websocket in conns:
            conns.remove(websocket)
        if not conns:
            self._connections.pop(user_id, None)

    @property
    def total(self) -> int:
        return sum(len(v) for v in self._connections.values())

    async def broadcast_event(self, event_type: str, data: dict):
        """Send event to ALL connected clients."""
        payload = json.dumps({"type": event_type, "data": data})
        dead = []
        for user_id, conns in list(self._connections.items()):
            for ws in list(conns):
                try:
                    await ws.send_text(payload)
                except Exception:
                    dead.append((user_id, ws))
        for uid, ws in dead:
            self.disconnect(ws, uid)

    async def send_to_user(self, user_id: str, event_type: str, data: dict):
        """Send event to a specific user's connections."""
        payload = json.dumps({"type": event_type, "data": data})
        for ws in list(self._connections.get(user_id, [])):
            try:
                await ws.send_text(payload)
            except Exception:
                self.disconnect(ws, user_id)


# Global singleton — imported by services that need to broadcast
manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
):
    """WebSocket endpoint. Authenticate via ?token=<jwt>."""
    if not token:
        await websocket.close(code=1008, reason="Missing token")
        return

    token_data = decode_access_token(token)
    if not token_data or not token_data.sub:
        await websocket.close(code=1008, reason="Invalid token")
        return

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(User.id == token_data.sub, User.is_active == True)
        )
        user = result.scalar_one_or_none()

    if not user:
        await websocket.close(code=1008, reason="Forbidden")
        return

    await manager.connect(websocket, token_data.sub)
    try:
        await websocket.send_text(json.dumps({
            "type": "connected",
            "data": {
                "user_id": token_data.sub,
                "message": "VYDRAX real-time channel active",
            },
        }))
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong", "data": {}}))
    except WebSocketDisconnect:
        manager.disconnect(websocket, token_data.sub)
    except asyncio.TimeoutError:
        logger.warning("WS timeout: user=%s", token_data.sub)
        manager.disconnect(websocket, token_data.sub)
    except Exception as exc:
        logger.warning("WS error: user=%s error=%s", token_data.sub, exc)
        manager.disconnect(websocket, token_data.sub)
    finally:
        logger.info("WS disconnected: user=%s total=%d", token_data.sub, manager.total)


# ---------------------------------------------------------------------------
# Module-level helper functions — convenience wrappers around the global manager.
# Other services can import these directly:
#   from app.api.routes.websocket import broadcast_event, send_to_user
# ---------------------------------------------------------------------------

async def broadcast_event(event_type: str, data: dict) -> None:
    """Broadcast a JSON event to all connected WebSocket clients."""
    await manager.broadcast_event(event_type, data)


async def send_to_user(user_id: str, event_type: str, data: dict) -> None:
    """Send a JSON event to all connections belonging to a specific user."""
    await manager.send_to_user(user_id, event_type, data)
