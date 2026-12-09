"""FastAPI REST and WebSocket routes for cctv-fire-vision."""

from typing import List, Optional

from fastapi import APIRouter, Query, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from backend import __version__
from backend.api.schemas import (
    AlertEventSchema,
    HealthResponse,
    MetricsSummaryResponse,
    ResetStreamResponse,
    WindowInferenceRequest,
    WindowInferenceResponse,
)
from backend.api.stream_manager import StreamManager
from backend.decision.state import AlertState

router = APIRouter()


def _get_manager(request: Request) -> StreamManager:
    """Retrieve the shared StreamManager instance stored on FastAPI app.state."""
    return request.app.state.stream_manager


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(request: Request) -> HealthResponse:
    """Return service health, CUDA availability, and active stream count."""
    manager = _get_manager(request)
    return HealthResponse(
        status="ok",
        cuda=manager.cuda,
        mode=manager.mode,
        active_streams=len(manager.gates),
        version=__version__,
    )


@router.post(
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


@router.get(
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


@router.get(
    "/api/v1/metrics/summary",
    response_model=MetricsSummaryResponse,
    tags=["metrics"],
)
def metrics_summary(request: Request) -> MetricsSummaryResponse:
    """Return evaluation metrics, FAH 95% Poisson CI, and latency summary."""
    manager = _get_manager(request)
    return manager.get_metrics_summary()


@router.post(
    "/api/v1/streams/{stream_id}/reset",
    response_model=ResetStreamResponse,
    tags=["streams"],
)
def reset_stream(stream_id: str, request: Request) -> ResetStreamResponse:
    """Reset the PersistenceGate state for a given stream_id."""
    manager = _get_manager(request)
    state = manager.reset_stream(stream_id)
    return ResetStreamResponse(stream_id=stream_id, status="reset", state=state)


@router.websocket("/api/v1/streams/{stream_id}/events")
async def stream_events(websocket: WebSocket, stream_id: str) -> None:
    """WebSocket endpoint for real-time per-window inference & alert streaming."""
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
