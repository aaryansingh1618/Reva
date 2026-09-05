"""Smart Glasses REST & WebSocket Gateway endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from reva.glasses.schemas import GlassesFrame, GlassesResponse, GlassesSessionInfo
from reva.glasses.service import GlassesService

router = APIRouter()

_glasses_service: GlassesService | None = None


def get_glasses_service() -> GlassesService:
    global _glasses_service
    if _glasses_service is None:
        _glasses_service = GlassesService()
    return _glasses_service


@router.post("/frame", response_model=GlassesResponse)
async def process_frame(frame: GlassesFrame):
    """Process a single smart glasses input frame via REST."""
    service = get_glasses_service()
    return await service.process_frame(frame)


@router.get("/status", response_model=GlassesSessionInfo)
async def get_glasses_status():
    """Get active smart glasses streaming session info."""
    service = get_glasses_service()
    return service.get_session_info()


@router.websocket("/stream")
async def glasses_websocket_stream(websocket: WebSocket):
    """Real-time WebSocket stream for smart glasses camera frames & audio."""
    await websocket.accept()
    service = get_glasses_service()

    try:
        while True:
            data = await websocket.receive_json()
            frame = GlassesFrame(**data)
            resp = await service.process_frame(frame)
            await websocket.send_json(resp.model_dump(mode="json"))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.close(code=1011, reason=str(e))
