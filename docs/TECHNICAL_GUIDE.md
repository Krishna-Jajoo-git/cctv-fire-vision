# Technical Guide — `cctv-fire-vision`

**Framework:** PyTorch 2.x + Ultralytics YOLO11s + FastAPI + React/Vite  
**Purpose:** Complete reference of the repository's directory layout, folder responsibilities, and file-by-file roles (classes, functions, and data flow).

---

## 1. Complete Project File Structure

```text
cctv-fire-vision/
├── backend/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── app.py
│   │   ├── camera_worker.py
│   │   ├── routes.py
│   │   ├── schemas.py
│   │   └── stream_manager.py
│   └── decision/
│       ├── __init__.py
│       ├── persistence_gate.py
│       ├── smoke_motion.py
│       └── state.py
├── model/
│   ├── __init__.py
│   ├── data/
│   │   ├── __init__.py
│   │   ├── frame_extractor.py
│   │   └── sliding_window.py
│   ├── deploy/
│   │   ├── __init__.py
│   │   └── export.py
│   ├── detectors/
│   │   ├── __init__.py
│   │   └── spatial_detector.py
│   ├── eval/
│   │   ├── __init__.py
│   │   ├── metrics.py
│   │   └── video_eval.py
│   ├── physics/
│   │   ├── __init__.py
│   │   └── optical_flow.py
│   ├── temporal/
│   │   ├── __init__.py
│   │   └── temporal_convlstm.py
│   └── utils/
│       ├── __init__.py
│       ├── logger.py
│       └── seed.py
├── frontend/
│   ├── my-app/
│   │   ├── index.html
│   │   ├── package.json
│   │   ├── vite.config.ts
│   │   ├── tsconfig.json
│   │   └── src/
│   │       ├── main.tsx
│   │       ├── App.tsx
│   │       ├── CameraCard.tsx
│   │       ├── Login.tsx
│   │       ├── Root.tsx
│   │       ├── StatusBanners.tsx
│   │       └── index.css
│   └── src/
│       ├── components/.gitkeep
│       ├── mocks/.gitkeep
│       ├── services/.gitkeep
│       └── types/.gitkeep
├── shared/
│   ├── configs/
│   │   └── config.yaml
│   └── contracts/
│       └── openapi.json
├── scripts/
│   ├── detect_video.py
│   └── eval_videos.py
├── data/
│   ├── raw/.gitkeep
│   ├── processed/.gitkeep
│   ├── feature_cache/.gitkeep
│   └── manifests/.gitkeep
├── docs/
│   ├── TECHNICAL_GUIDE.md
│   ├── PROJECT_CONDITION.md
│   ├── AIM_FULFILLMENT_STATUS.md
│   ├── PROBLEMS.md
│   ├── GLOBAL_PARALLEL_DEV_PLAN.md
│   ├── BACKEND_FRONTEND_SPEC.md
│   ├── SYSTEM_DESIGN.md
│   ├── data_flow_graph.html
│   └── code_knowledge_graph.html
├── tests/
│   ├── __init__.py
│   ├── test_api.py
│   ├── test_gate.py
│   ├── test_metrics.py
│   └── test_video_eval.py
├── .dockerignore
├── .gitignore
├── AGENTS.md
├── Dockerfile
├── Dockerfile.cpu
├── docker-compose.yml
├── README.md
├── RUN_GUIDE.md
├── dataset.md
├── requirements.txt
└── run_eval.py
```

---

## 2. Folders & Their Roles

| Folder | Role | Equivalent Concept |
| :--- | :--- | :--- |
| `backend/` | FastAPI web server, REST/WebSocket routes, request/response schemas, and alert state machine | **Controllers, Routes, DTOs & Business Logic** |
| `backend/api/` | HTTP & WebSocket API layer exposing inference, alerts, metrics, and stream resets | **API Controllers & Routes** |
| `backend/decision/` | Temporal persistence gate (`3-of-5`) and 4-value `AlertState` machine | **Domain / Alert Decision Logic** |
| `model/` | ML pipeline: frame extraction, sliding windows, YOLO11s, ConvLSTM, optical flow, metrics, export | **AI / ML Engine** |
| `frontend/my-app/` | React + TypeScript + Vite monitoring dashboard UI | **View / Presentation Layer** |
| `shared/` | Single source of truth for YAML configuration and exported OpenAPI schema | **Shared Config & API Contract** |
| `scripts/` | Standalone CLI utilities (e.g., running trained `.pt` weights on video/webcam) | **CLI Tools** |
| `data/` | Local storage placeholders for raw videos, extracted frames, cached `P3`/`P4` features, and manifests | **Data Storage** |
| `tests/` | Automated unit and API integration test suite (`pytest`) | **Automated Tests** |
| `docs/` | Architecture guides, parallel development plans, and specifications | **Documentation** |

---

## 3. Files & Their Roles

### 3.1 `backend/` (Server, Controllers & Decision Gate)

| File | Role & Key Functions / Classes |
| :--- | :--- |
| `backend/__init__.py` | Package marker exposing `__version__`. |
| `backend/api/app.py` | `create_app()` — FastAPI application factory, CORS middleware (ports `5173`, `3000`, `8501`), and `lifespan` hook initializing `StreamManager`. |
| `backend/api/camera_worker.py` | `CameraWorker`, `probe_usb_cameras()` — background thread reading USB/IP camera frames, running YOLO11s + `PersistenceGate`, and buffering annotated JPEG frames. |
| `backend/api/routes.py` | Defines REST & WebSocket endpoints: `health()`, `list_streams()`, `scan_streams()`, `connect_stream()`, `disconnect_stream()`, `stream_video_mjpeg()`, `infer_window()`, `list_alerts()`, `metrics_summary()`, `reset_stream()`, and `stream_events()` (WS). |
| `backend/api/schemas.py` | Pydantic v2 DTOs: `SpatialDetectionSchema`, `TemporalScoresSchema`, `PhysicsSchema`, `DecisionSchema`, `WindowInferenceRequest`, `WindowInferenceResponse`, `AlertEventSchema`, `MetricsSummaryResponse`, `HealthResponse`, `ResetStreamResponse`. |
| `backend/api/stream_manager.py` | `StreamManager` — loads `shared/configs/config.yaml`, resolves `mock` vs `live` mode, isolates one `PersistenceGate` per `stream_id`, runs `infer_window()`, stores alerts (`get_alerts()`), and serves `get_metrics_summary()`. |
| `backend/decision/state.py` | `AlertState` (`SMOKE`, `FIRE`, `UNCERTAIN`, `NO_EVENT`), `FrameEvidence`, and `GateDecision` dataclasses. |
| `backend/decision/persistence_gate.py` | `PersistenceGate` (3-of-5 FIFO windowing, hysteresis, cooldown, optional physics agreement) + Phase 2 stubs `gate(..., sigma=None)` and `calibrate(logits, temperature=None)`. |
| `backend/decision/smoke_motion.py` | `SmokeMotionCheck` — per-camera ring-normalized `1.5s` pixel-change check filtering static glare on borderline smoke (`< 0.55`) while letting moving/high-confidence smoke through. |

### 3.2 `model/` (ML Pipeline, Physics, Eval & Deployment)

| File | Role & Key Functions / Classes |
| :--- | :--- |
| `model/data/frame_extractor.py` | `ExtractedFrame`, `FrameExtractor` — fixed-FPS (`2–3 FPS`) video frame extraction interface (Phase 2 stub). |
| `model/data/sliding_window.py` | `TemporalWindow`, `SlidingWindowDataset.build_windows()` — slices ordered frame indices into overlapping 8-frame windows (`stride: 2`). |
| `model/detectors/spatial_detector.py` | `SpatialDetection`, `SpatialDetector` (`load`, `predict_frame`, `extract_features`) — Ultralytics YOLO11s wrapper with `P3`/`P4` feature hooks (Phase 2 stub). |
| `model/temporal/temporal_convlstm.py` | `ConvLSTMCell`, `TemporalConvLSTM` — 2-layer `64`-channel ConvLSTM taking `(B, T, 256, H, W)` feature maps and outputting `(B, 3)` logits. |
| `model/physics/optical_flow.py` | `BuoyancyPriorResult`, `OpticalFlowAnalyzer.compute_buoyancy_prior()` — ROI-restricted Farnebäck optical flow (`mean_vy`, `area_growth_rate`, `edge_gradient_degradation`) stub. |
| `model/eval/metrics.py` | `BinaryMetrics`, `compute_binary_metrics()`, `compute_time_to_detection()`, `compute_false_alarm_rate_per_hour()`, `compute_fah_poisson_ci()`, plus Phase 2 stubs `compute_ece()` and `plot_reliability_diagram()`. |
| `model/deploy/export.py` | `ExportConfig`, `export_onnx()`, `build_tensorrt_engine()` — Phase 2 ONNX/TensorRT export stubs. |
| `model/utils/logger.py` | `get_logger()` — structured stdout + optional file logger. |
| `model/utils/seed.py` | `set_seed()` — deterministic seeding across Python, NumPy, and PyTorch/cuDNN. |

### 3.3 `frontend/`, `shared/`, `scripts/`, `tests/`, `docs/` & Root

| File | Role & Key Details |
| :--- | :--- |
| `frontend/my-app/src/App.tsx` | Main React + TypeScript monitoring dashboard UI. |
| `frontend/my-app/src/main.tsx` | React DOM mount entrypoint. |
| `frontend/my-app/src/Root.tsx` | `Root` — switches between login and dashboard. |
| `frontend/my-app/src/Login.tsx` | `Login` — demo sign-in accepting any `@gmail.com` address and any password (not real authentication). |
| `frontend/my-app/src/StatusBanners.tsx` | `StatusBanners` — fire/smoke, lost-connection, mock-mode and stopped-camera warnings shown on every tab. |
| `frontend/my-app/src/CameraCard.tsx` | `CameraCard` — one camera tile: video with retry, snapshot, fullscreen, reset and disconnect. |
| `frontend/my-app/src/index.css` | Tailwind entry, the Midnight stamp, the base layer, the icon class and the head voice. |
| `frontend/my-app/index.html` | Vite HTML shell hosting `#root`, plus the font links (Mona Sans, Material Symbols). |
| `frontend/my-app/package.json` | Frontend npm dependencies (`react`, `vite`, `tailwindcss`) and scripts (`dev`, `build`, `lint`). |
| `frontend/my-app/tailwind.config.js` | Hallmark Midnight theme: the only place a colour, face or radius is declared. |
| `frontend/my-app/postcss.config.js` | PostCSS pipeline that runs Tailwind and Autoprefixer over `index.css`. |
| `frontend/my-app/vite.config.ts` | Vite bundler & dev server configuration. |
| `frontend/my-app/tsconfig*.json` / `eslint.config.js` | TypeScript compiler configs and ESLint rules. |
| `shared/configs/config.yaml` | Single source of truth for hyperparameters, thresholds, and paths. |
| `shared/contracts/openapi.json` | Exported FastAPI OpenAPI schema for Frontend type generation. |
| `scripts/detect_video.py` | Standalone CLI (`parse_args()`, `main()`) running YOLO `.pt` weights + `PersistenceGate` on `.mp4` files, RTSP CCTV streams, laptop webcam (`0`), USB mobile webcam (`1` via Iriun/DroidCam), or HTTP streams (`IP Webcam`) with snapshot saving. |
| `run_eval.py` | **Main evaluation CLI entrypoint** (`load_config()`, `parse_args()`, `main()`) and default `Dockerfile`/`Dockerfile.cpu` `CMD`. Loads `shared/configs/config.yaml`, initializes `get_logger()` and `set_seed()`, validates config with `--dry-run`, and serves as the Phase 2 hook for full dataset evaluation (`mAP`, `TTD`, `FAH` + 95% Poisson CI). |
| `tests/test_api.py` | FastAPI REST & WebSocket integration tests (`TestBackendAPI`). |
| `tests/test_gate.py` | `PersistenceGate`, 4-state enum, and Phase 2 stub unit tests (`TestPersistenceGate`). |
| `tests/test_metrics.py` | Binary metrics, TTD, FAH, Poisson CI, and ECE stub unit tests (`TestMetrics`). |
| `model/eval/video_eval.py` | Video-level scoring: `load_labels()`, `score_video()` under three rules (single frame, gate with fixed and with auto thresholds), `summarise()`. |
| `scripts/eval_videos.py` | CLI that runs the detector over labelled videos, prints the comparison, saves `outputs/video_eval.json`, and with `--publish` writes `outputs/eval_summary.json` for the dashboard. |
| `tests/test_video_eval.py` | Unit tests for video-level scoring with hand-made detections (`TestVideoEval`). |
| `AGENTS.md` | Rules for AI coding agents (no auto-commits, mandatory docstrings/comments, keep `TECHNICAL_GUIDE.md` updated). |
| `README.md` | Project overview, setup instructions, Docker commands, and Phase 1/2 summary. |
| `dataset.md` | Dataset acquisition, composition, and preparation notes. |
| `Dockerfile` / `Dockerfile.cpu` | GPU (CUDA 12.4) and CPU-only container build definitions. |
| `docker-compose.yml` | Multi-mount GPU service running `uvicorn backend.api.app:app`. |
| `requirements.txt` | Pinned Python dependencies (`torch`, `ultralytics`, `fastapi`, `uvicorn`, `pytest`, etc.). |
| `.gitignore` / `.dockerignore` | Excludes `.venv/`, caches, weights, and large local data from Git and Docker build contexts. |
| `docs/TECHNICAL_GUIDE.md` | This guide — complete tree, folder roles, and file-by-file reference. |
| `docs/PROJECT_CONDITION.md` | Honest snapshot of what currently works live, what is still a stub/untrained, verified test/build results, and active faults. |
| `docs/AIM_FULFILLMENT_STATUS.md` | Progress tracker mapping each research objective/aim to implemented features and remaining gaps. |
| `docs/PROBLEMS.md` | Verified fault analysis log (severity, root cause, impact, and proposed fixes awaiting approval). |
| `docs/data_flow_graph.html` | Self-contained interactive HTML data-flow graph with scenario simulation and node inspector. |
| `docs/code_knowledge_graph.html` | Interactive HTML code &amp; function knowledge explorer (signatures, inputs/outputs, call chains, and live trace). |
| `RUN_GUIDE.md` | Step-by-step setup and run guide (root) for Backend, Frontend, CLI/Camera tools, tests, and Docker. |
| `docs/GLOBAL_PARALLEL_DEV_PLAN.md` | **Master Planner:** core vision & definitions, track ownership, OpenAPI sync, phased roadmap, and verification gate. |
| `docs/BACKEND_FRONTEND_SPEC.md` | Canonical model output shapes, FastAPI endpoints, and UI spec. |
| `docs/SYSTEM_DESIGN.md` | Edge-first vs. cloud architecture, storage, and dashboard design. |

---

## 4. End-to-End Request & Data Flow

```text
Video / Live Camera (RTSP | Webcam 0/1 | HTTP Stream | MP4)
   │
   ▼
[model/data] FrameExtractor (2-3 FPS) ──► SlidingWindowDataset (T=8, stride=2)
   │
   ▼
[model/detectors + temporal + physics] YOLO11s (P3/P4) + ConvLSTM + Farnebäck Flow
   │
   ▼
[backend/decision] PersistenceGate (3-of-5 windows + cooldown) ──► GateDecision
   │
   ▼
[backend/api] StreamManager ──► FastAPI REST / WebSocket (JSON via schemas.py)
   │
   ▼
[frontend/my-app] React + Vite Monitoring Dashboard
```
