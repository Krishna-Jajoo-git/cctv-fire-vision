# Frontend Development Plan (Person 2 — Monitoring Dashboard UI)

**Project:** `cctv-fire-vision`  
**Shared Contract:** [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md)  
**Goal:** Build the real-time CCTV monitoring dashboard consuming the Backend REST & WebSocket APIs. You can build and test every component immediately using the mock JSON fixture below without waiting for Backend or Model Training.

---

## 1. Owned Directory

Work strictly inside `frontend/` (React + Vite + TypeScript or Streamlit) to avoid merge conflicts with Backend (`src/api/`) or Model Training (`src/models/`):

```text
frontend/
├── src/
│   ├── types/
│   │   └── api.d.ts            # Auto-generated from docs/contracts/openapi.json
│   ├── mocks/
│   │   └── sampleEvents.ts     # Mock stream events for offline UI development
│   ├── services/
│   │   └── apiClient.ts        # REST + WebSocket client (http://localhost:8000)
│   └── components/
│       ├── VideoOverlay.tsx    # Frame viewer + bbox_xyxy SVG/Canvas boxes
│       ├── GateStatusCard.tsx  # AlertState badge + 3/5 N-of-M progress bar
│       ├── PhysicsCard.tsx     # Farneback mean_vy, area_growth_rate, consistency
│       ├── AlertTimeline.tsx   # Chronological FIRE/SMOKE event log + TTD
│       └── MetricsPanel.tsx    # mAP@50, F1, FAH + 95% Poisson CI, latency_ms
└── package.json
```

---

## 2. Parallel Execution Tasks (Unblocked Immediately)

### Step 1: Create Data Types & Mock Fixture
Mirror the exact JSON contract from [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md#12-canonical-json-output-schema-per-window-inference-result) so swapping from mock data to the live Backend requires zero component changes:

```json
{
  "stream_id": "cam_corridor_01",
  "window_index": 42,
  "frame_index": 84,
  "timestamp_sec": 42.0,
  "inference_latency_ms": 34.8,
  "spatial_detections": [
    {
      "class_id": 1,
      "class_name": "smoke",
      "confidence": 0.78,
      "bbox_xyxy": [210.5, 145.0, 312.0, 268.4]
    }
  ],
  "temporal_scores": { "no_event": 0.09, "fire": 0.12, "smoke": 0.79, "sigma": null },
  "physics": {
    "mean_vy": -1.42,
    "area_growth_rate": 0.085,
    "edge_gradient_degradation": 0.21,
    "mean_magnitude": 1.65,
    "is_consistent": true
  },
  "decision": {
    "state": "smoke",
    "alert_active": true,
    "active_class": "smoke",
    "confidence": 0.79,
    "window_hits": 3,
    "window_size": 5,
    "cooldown_remaining": 6,
    "reason": "smoke_threshold_met"
  }
}
```

### Step 2: Build Core UI Components
1. **Live Camera & Bounding-Box Overlay (`VideoOverlay`)**
   - Render the `640×640` frame/stream and draw `spatial_detections[].bbox_xyxy` (`[x1, y1, x2, y2]`).
   - Color-code: `fire` = red (`#EF4444`), `smoke` = amber (`#F59E0B`), showing `class_name` + `confidence%`.
2. **Persistence Gate Status (`GateStatusCard`)**
   - **4-State Badge:** `no_event` (green), `smoke` (amber/red), `fire` (red), `uncertain` (gray, log-only).
   - **N-of-M Bar:** Show `window_hits / window_size` (e.g. `3 / 5`) and `cooldown_remaining` frames.
3. **Emergence Physics Readout (`PhysicsCard`)**
   - Show `mean_vy` (highlight upward rise when `< 0`), `area_growth_rate`, and `is_consistent` indicator.
4. **Alert Timeline (`AlertTimeline`)**
   - Table/feed of confirmed alerts (`alert_active === true`) with `timestamp_sec`, `stream_id`, `active_class`, `confidence`, and `reason`.
5. **Evaluation & Latency Telemetry (`MetricsPanel`)**
   - Display `precision`, `recall`, `f1`, `ttd_sec` (`3–6 s` target), `fah_per_hour` with **95% Poisson CI** (`[ci_low, ci_high]`), and `inference_latency_ms` (`< 80 ms/window` target).

### Step 3: Wire Backend API & WebSocket (`apiClient.ts`)
- `GET http://localhost:8000/health` → show Backend & GPU status indicator
- `WS ws://localhost:8000/api/v1/streams/{stream_id}/events` → live updates to `VideoOverlay`, `GateStatusCard`, `PhysicsCard`
- `GET http://localhost:8000/api/v1/alerts` → populate `AlertTimeline`
- `GET http://localhost:8000/api/v1/metrics/summary` → populate `MetricsPanel`
- `POST http://localhost:8000/api/v1/streams/{stream_id}/reset` → "Reset Stream Gate" button

---

## 3. Definition of Done
- [ ] All 5 UI panels render cleanly with mock data (`sampleEvents.ts`)
- [ ] Switching `USE_MOCK=false` connects seamlessly to `http://localhost:8000`
- [ ] Bounding boxes scale accurately to the displayed video/canvas aspect ratio
- [ ] `inference_latency_ms` and `ttd_sec` are displayed as separate metrics
