# Backend Development Plan (Person 1 — API & Inference Service)

**Project:** `cctv-fire-vision`  
**Shared Contract:** [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md)  
**Goal:** Build the FastAPI service wrapping the `model/` and `backend/decision/` detection engine so the Frontend can connect immediately (via mock mode first, then live Member 2 weights).

---

## 1. Owned Directories & Files

Work strictly inside `backend/api/` and `tests/test_api.py` to avoid merge conflicts with Frontend (`frontend/`) or Model Training (`model/`):

```text
backend/
└── api/
    ├── __init__.py
    ├── schemas.py        # Pydantic v2 models for Section 1.2 JSON contract
    ├── stream_manager.py # Per-stream PersistenceGate & mock/live runner
    ├── routes.py         # REST + WebSocket endpoints
    └── app.py            # FastAPI entrypoint, CORS, lifespan model loader
tests/
└── test_api.py           # FastAPI TestClient tests (health, infer, reset, alerts)
```

---

## 2. Parallel Execution Tasks (Unblocked Immediately)

### Step 1: Define Pydantic Schemas (`backend/api/schemas.py`)
Implement exact models matching [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md#12-canonical-json-output-schema-per-window-inference-result):
- `SpatialDetectionSchema`: `class_id`, `class_name` (`"fire" | "smoke"`), `confidence`, `bbox_xyxy` (`[x1, y1, x2, y2]`)
- `TemporalScoresSchema`: `no_event`, `fire`, `smoke`, `sigma: Optional[float] = None`
- `PhysicsSchema`: `mean_vy`, `area_growth_rate`, `edge_gradient_degradation`, `mean_magnitude`, `is_consistent`
- `DecisionSchema`: `state` (`"smoke" | "fire" | "uncertain" | "no_event"`), `alert_active`, `active_class`, `confidence`, `window_hits`, `window_size`, `cooldown_remaining`, `reason`
- `WindowInferenceResponse`: `stream_id`, `window_index`, `frame_index`, `timestamp_sec`, `inference_latency_ms`, `spatial_detections`, `temporal_scores`, `physics`, `decision`

### Step 2: Per-Stream Gate & Mock/Live Runner (`backend/api/stream_manager.py`)
- Maintain a `dict[str, PersistenceGate]` keyed by `stream_id`, initialized from `shared/configs/config.yaml` (`fire_threshold: 0.55`, `smoke_threshold: 0.50`, `n_of_m_required: 3`, `n_of_m_window: 5`, `cooldown_frames: 6`).
- Support **`MOCK_MODE=true`** (default until Member 2 delivers checkpoints) so Frontend can test live WebSocket events and REST endpoints immediately using synthetic `FrameEvidence` fed through the real `PersistenceGate`.
- When `outputs/weights/yolo11s_fire_smoke.pt` and `outputs/weights/convlstm_64ch.pt` exist, load them in `app.py` lifespan.

### Step 3: Implement Endpoints (`backend/api/routes.py` & `backend/api/app.py`)
- `GET /health` → `{ "status": "ok", "cuda": <bool>, "mode": "mock" | "live" }`
- `POST /api/v1/infer/window` → Accepts `stream_id` + 8 frames (or base64/file), returns `WindowInferenceResponse`
- `WS /api/v1/streams/{stream_id}/events` → Streams `WindowInferenceResponse` JSON every stride (`2` frames)
- `GET /api/v1/alerts` → Returns persisted `FIRE` / `SMOKE` alert events (filterable by `stream_id`, `state`)
- `GET /api/v1/metrics/summary` → Reads `outputs/eval_summary.json` (or mock metrics) returning `precision`, `recall`, `f1`, `ttd_sec`, `fah_per_hour`, `fah_ci_95`, `latency_ms`
- `POST /api/v1/streams/{stream_id}/reset` → Calls `PersistenceGate.reset()` for that `stream_id`
- Enable **CORS** for the Frontend origin (`http://localhost:5173` for Vite / `http://localhost:8501` for Streamlit).

### Step 4: Write API Tests (`tests/test_api.py`)
- Verify `/health`, `/api/v1/infer/window`, `/api/v1/streams/{stream_id}/reset`, `/api/v1/alerts`, and `/api/v1/metrics/summary` using `fastapi.testclient.TestClient`.

---

## 3. Run & Verify

```powershell
# Local dev (inside .venv)
uvicorn backend.api.app:app --host 0.0.0.0 --port 8000 --reload

# Run tests
pytest tests/test_api.py -v
```

### Definition of Done
- [ ] All 6 endpoints return schemas matching [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md)
- [ ] `PersistenceGate` state is isolated per `stream_id`
- [ ] `MOCK_MODE=true` works end-to-end for Frontend integration without waiting for Member 2 weights
- [ ] `pytest tests/test_api.py -v` passes 100%
