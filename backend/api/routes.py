"""FastAPI REST and WebSocket routes for cctv-fire-vision."""

import asyncio
from pathlib import Path
from typing import AsyncIterator, List, Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import ValidationError

from backend import __version__
from backend.api.auth import is_admin, require_admin, require_auth, verify_websocket_auth
from backend.api.schemas import (
    AlertEventSchema,
    ConnectStreamRequest,
    GateConfigSchema,
    HealthResponse,
    MetricsSummaryResponse,
    RelearnStreamResponse,
    ResetStreamResponse,
    ScanCamerasResponse,
    StreamInfoSchema,
    UpdateGateConfigRequest,
    WindowInferenceRequest,
    WindowInferenceResponse,
)
from backend.api.stream_manager import StreamManager
from backend.decision.state import AlertState

MAX_FRAME_BYTES = 1_000_000  # a 640-pixel-wide JPEG is far smaller

router = APIRouter()
protected_router = APIRouter(dependencies=[Depends(require_auth)])


def _get_manager(request: Request) -> StreamManager:
    return request.app.state.stream_manager


@protected_router.get(
    "/api/v1/config",
    response_model=GateConfigSchema,
    tags=["config"],
)
def get_config(request: Request, claims: dict = Depends(require_auth)) -> GateConfigSchema:
    """Return active PersistenceGate and alarm configuration.

    The webhook address works like a password, so it is blank for anyone but an admin.
    """
    config = _get_manager(request).get_config()
    return config if is_admin(claims) else config.model_copy(update={"webhook_url": None})


@protected_router.patch(
    "/api/v1/config",
    response_model=GateConfigSchema,
    dependencies=[Depends(require_admin)],
    tags=["config"],
)
def update_config(
    payload: UpdateGateConfigRequest,
    request: Request,
) -> GateConfigSchema:
    """Update runtime decision gate thresholds or alarm duration."""
    return _get_manager(request).update_config(payload)


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(request: Request) -> HealthResponse:
    """Return service health, CUDA availability, and active stream count."""
    manager = _get_manager(request)
    return HealthResponse(
        status="ok",
        cuda=manager.cuda,
        mode=manager.mode,
        active_streams=len(manager.workers),
        version=__version__,
        model=manager.model_path,
    )


@protected_router.get(
    "/api/v1/streams",
    response_model=List[StreamInfoSchema],
    tags=["streams"],
)
def list_streams(request: Request) -> List[StreamInfoSchema]:
    """List only currently connected and active camera streams."""
    manager = _get_manager(request)
    return manager.list_streams()


@protected_router.post(
    "/api/v1/streams/scan",
    response_model=ScanCamerasResponse,
    dependencies=[Depends(require_admin)],
    tags=["streams"],
)
def scan_streams(request: Request) -> ScanCamerasResponse:
    """Probe connected USB/UVC cameras and return updated active stream list."""
    manager = _get_manager(request)
    streams = manager.scan_and_sync_usb_cameras()
    return ScanCamerasResponse(connected_count=len(streams), streams=streams)


@protected_router.post(
    "/api/v1/streams/connect",
    response_model=StreamInfoSchema,
    tags=["streams"],
)
def connect_stream(
    payload: ConnectStreamRequest,
    request: Request,
) -> StreamInfoSchema:
    """Connect a USB index, RTSP URL, HTTP phone stream, or local video file."""
    manager = _get_manager(request)
    info = manager.connect_stream(
        source=payload.source, name=payload.name, answers=payload.answers
    )
    if info is None:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot open camera/video source: {payload.source}",
        )
    return info


@protected_router.delete(
    "/api/v1/streams/{stream_id}",
    dependencies=[Depends(require_admin)],
    tags=["streams"],
)
def disconnect_stream(stream_id: str, request: Request) -> dict[str, str]:
    """Disconnect and remove an active camera stream."""
    manager = _get_manager(request)
    if not manager.disconnect_stream(stream_id):
        raise HTTPException(status_code=404, detail=f"Stream {stream_id} not found")
    return {"stream_id": stream_id, "status": "disconnected"}


@protected_router.get("/api/v1/streams/{stream_id}/video", tags=["streams"])
async def stream_video_mjpeg(stream_id: str, request: Request) -> StreamingResponse:
    """Serve live annotated MJPEG video frames for a connected stream."""
    manager = _get_manager(request)
    worker = manager.workers.get(stream_id)
    if worker is None or not worker.is_alive:
        raise HTTPException(status_code=404, detail=f"Stream {stream_id} not found")

    async def _mjpeg_generator() -> AsyncIterator[bytes]:
        # Bind to this exact worker instance so disconnect/reconnect cleanly closes old streams.
        while manager.workers.get(stream_id) is worker and worker.is_alive:
            if await request.is_disconnected():
                break
            jpeg = worker.get_latest_jpeg()
            if jpeg is not None:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    + f"Content-Length: {len(jpeg)}\r\n\r\n".encode("ascii")
                    + jpeg
                    + b"\r\n"
                )
            await asyncio.sleep(0.06)

    return StreamingResponse(
        _mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


@protected_router.post("/api/v1/streams/{stream_id}/frames", status_code=204, tags=["streams"])
async def upload_frame(stream_id: str, request: Request, session: str = Query()) -> None:
    """Take one JPEG frame (the raw request body) for a browser webcam.

    Responds 404 when the camera or its session is gone, so the browser stops sending.
    """
    worker = _get_manager(request).workers.get(stream_id)
    if worker is None or not worker.is_alive or worker.session_id != session:
        raise HTTPException(status_code=404, detail="Camera not found")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_FRAME_BYTES:
            raise HTTPException(status_code=413, detail="Frame is too large")
    frame = cv2.imdecode(np.frombuffer(bytes(data), np.uint8), cv2.IMREAD_COLOR) if data else None
    if frame is None:
        raise HTTPException(status_code=400, detail="Body is not an image")
    if not worker.push_frame(frame):
        raise HTTPException(status_code=404, detail="Not a browser camera")


@protected_router.post(
    "/api/v1/infer/window",
    response_model=WindowInferenceResponse,
    tags=["inference"],
)
def infer_window(
    payload: WindowInferenceRequest,
    request: Request,
) -> WindowInferenceResponse:
    """Run window inference and PersistenceGate evaluation."""
    manager = _get_manager(request)
    return manager.infer_window(payload)


@protected_router.get(
    "/api/v1/alerts",
    response_model=List[AlertEventSchema],
    tags=["alerts"],
)
def list_alerts(
    request: Request,
    stream_id: Optional[str] = Query(default=None),
    state: Optional[AlertState] = Query(default=None),
) -> List[AlertEventSchema]:
    """List confirmed FIRE/SMOKE alert events."""
    manager = _get_manager(request)
    return manager.get_alerts(stream_id=stream_id, state=state)


@protected_router.get("/api/v1/alerts/{event_id}/snapshot", tags=["alerts"])
def get_alert_snapshot(event_id: str) -> FileResponse:
    """Return the saved JPEG snapshot for a specific confirmed alert event."""
    if not event_id.isalnum():
        raise HTTPException(status_code=400, detail="Invalid event_id")
    snap_path = Path("outputs/alerts") / f"{event_id}.jpg"
    if not snap_path.is_file():
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return FileResponse(snap_path, media_type="image/jpeg")


@protected_router.get(
    "/api/v1/metrics/summary",
    response_model=MetricsSummaryResponse,
    responses={404: {"description": "No evaluation has been run yet"}},
    tags=["metrics"],
)
def metrics_summary(request: Request) -> MetricsSummaryResponse:
    """Return evaluation metrics, FAH 95% Poisson CI, and latency summary.

    Responds 404 when no evaluation results exist, so no figure is made up.
    """
    manager = _get_manager(request)
    summary = manager.get_metrics_summary()
    if summary is None:
        raise HTTPException(status_code=404, detail="No evaluation has been run yet")
    return summary


@protected_router.post(
    "/api/v1/streams/{stream_id}/reset",
    response_model=ResetStreamResponse,
    dependencies=[Depends(require_admin)],
    tags=["streams"],
)
def reset_stream(stream_id: str, request: Request) -> ResetStreamResponse:
    """Reset the PersistenceGate state for a given stream_id."""
    manager = _get_manager(request)
    state = manager.reset_stream(stream_id)
    return ResetStreamResponse(stream_id=stream_id, status="reset", state=state)


@protected_router.post(
    "/api/v1/streams/{stream_id}/relearn",
    response_model=RelearnStreamResponse,
    dependencies=[Depends(require_admin)],
    tags=["streams"],
)
def relearn_stream(stream_id: str, request: Request) -> RelearnStreamResponse:
    """Make a camera learn its surroundings again (after it was moved or the scene changed).

    Responds 404 when the camera is unknown or has scene learning switched off.
    Do not use it right after a real fire: smoke that lingers could be learned as background.
    """
    manager = _get_manager(request)
    if not manager.relearn_stream(stream_id):
        raise HTTPException(status_code=404, detail="Camera not found or scene learning is off")
    return RelearnStreamResponse(stream_id=stream_id, status="relearning")


@router.websocket("/api/v1/streams/{stream_id}/events")
async def stream_events(websocket: WebSocket, stream_id: str) -> None:
    """WebSocket endpoint for real-time per-window inference & alert streaming."""
    claims = await verify_websocket_auth(websocket)
    if claims is None:
        return
    await websocket.accept()
    manager: StreamManager = websocket.app.state.stream_manager
    try:
        while True:
            data = await websocket.receive_json()
            try:
                data.setdefault("stream_id", stream_id)
                req = WindowInferenceRequest(**data)
                resp = manager.infer_window(req)
                await websocket.send_json(resp.model_dump(mode="json"))
            except ValidationError as exc:
                await websocket.send_json(
                    {"error": "validation_error", "details": exc.errors()}
                )
    except WebSocketDisconnect:
        return


router.include_router(protected_router)
