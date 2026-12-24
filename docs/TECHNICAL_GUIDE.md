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
│   │   ├── signup.py
│   │   ├── auth.py
│   │   ├── camera_worker.py
│   │   ├── push_capture.py
│   │   ├── routes.py
│   │   ├── schemas.py
│   │   └── stream_manager.py
│   └── decision/
│       ├── __init__.py
│       ├── location_profile.py
│       ├── persistence_gate.py
│       ├── scene_baseline.py
│       ├── severity.py
│       ├── shadow.py
│       ├── smoke_motion.py
│       └── state.py
│   (also backend/storage/: __init__.py, alert_store.py)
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
│   │   ├── attention.py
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
│   │   ├── public/
│   │   │   ├── favicon.svg
│   │   │   └── demo/
│   │   │       ├── timeline.json
│   │   │       ├── cam-fire.mp4
│   │   │       ├── cam-normal-1.mp4
│   │   │       ├── cam-normal-2.mp4
│   │   │       ├── cam-normal-3.mp4
│   │   │       └── cam-normal-4.mp4
│   │   └── src/
│   │       ├── main.tsx
│   │       ├── Root.tsx
│   │       ├── Logo.tsx
│   │       ├── siteLinks.ts
│   │       ├── places.ts
│   │       ├── SiteLayout.tsx
│   │       ├── Home.tsx
│   │       ├── InfoPages.tsx
│   │       ├── Demo.tsx
│   │       ├── SignUp.tsx
│   │       ├── Login.tsx
│   │       ├── SetupDialog.tsx
│   │       ├── browserCamera.ts
│   │       ├── App.tsx
│   │       ├── CameraCard.tsx
│   │       ├── CameraList.tsx
│   │       ├── Dashboard.tsx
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
│   ├── train_attention.py
│   ├── eval_attention.py
│   ├── train_temporal.py
│   ├── detect_video.py
│   ├── eval_presets.py
│   ├── eval_videos.py
│   ├── make_demo_timeline.py
│   ├── prepare_fasdd.py
│   ├── stop_training_after.py
│   └── train_detector.py
├── data/
│   ├── labels/
│   │   └── mivia_onsets.csv
│   ├── raw/.gitkeep
│   ├── processed/.gitkeep
│   ├── feature_cache/.gitkeep
│   └── manifests/.gitkeep
├── docs/
│   ├── TECHNICAL_GUIDE.md
│   ├── TODO.md
│   ├── IMPROVEMENT_PLAN.md
│   ├── PROJECT_CONDITION.md
│   ├── AIM_FULFILLMENT_STATUS.md
│   ├── PROBLEMS.md
│   ├── PROJECT_PROGRESS.md
│   ├── DESIGN_AND_RESEARCH.md
│   ├── BACKEND_FRONTEND_SPEC.md
│   └── archive/                 (older docs and graphs, see archive/README.md)
├── tests/
│   ├── __init__.py
│   ├── test_signup.py
│   ├── test_browser_camera.py
│   ├── test_reliability.py
│   ├── test_api.py
│   ├── test_gate.py
│   ├── conftest.py
│   ├── test_optical_flow.py
│   ├── test_shadow_and_store.py
│   ├── test_metrics.py
│   ├── test_scene_baseline.py
│   ├── test_scene_learning.py
│   ├── test_severity.py
│   └── test_video_eval.py
├── .dockerignore
├── .env.example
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
| `backend/api/auth.py` | `require_auth()`, `verify_websocket_auth()` — Firebase JWT verification for `/api/v1/*` HTTP & WebSocket endpoints when `AUTH_ENABLED=true`. |
| `backend/api/signup.py` | Email one-time-code sign-up (`/api/v1/signup/request-code`, `/verify`): 6-digit codes held in memory, sent by SMTP (printed to the log in local development), with expiry, attempt and send limits. `ALLOWED_EMAILS` limits who may sign up and use the API. |
| `backend/api/push_capture.py` | `PushCapture` — frame source for a webcam captured in the browser and uploaded to `POST /api/v1/streams/{id}/frames`. |
| `backend/api/camera_worker.py` | `CameraWorker`, `probe_usb_cameras()` — background thread reading USB/IP camera frames, running YOLO11s + `PersistenceGate` + `SmokeMotionCheck` + the camera's `SceneBaseline` (learning phase, `relearn()`) + its `SeverityTracker`, and buffering annotated JPEG frames. Sends an alert event (with its `stage`) only when the tracker says a phone alarm is due, and publishes `stage` and `alarm_due` in the stream info. |
| `backend/api/routes.py` | Defines REST & WebSocket endpoints: `health()`, `list_streams()`, `scan_streams()`, `connect_stream()`, `disconnect_stream()`, `stream_video_mjpeg()`, `infer_window()`, `list_alerts()`, `metrics_summary()`, `reset_stream()`, and `stream_events()` (WS). |
| `backend/api/schemas.py` | Pydantic v2 DTOs (stream info carries `stage`, `max_stage`, `alarm_due`, `profile`; alert events carry `stage`; `CameraAnswersSchema` is the onboarding answers on `ConnectStreamRequest`): `SpatialDetectionSchema`, `TemporalScoresSchema`, `PhysicsSchema`, `DecisionSchema`, `WindowInferenceRequest`, `WindowInferenceResponse`, `AlertEventSchema`, `MetricsSummaryResponse`, `HealthResponse`, `ResetStreamResponse`. |
| `backend/api/stream_manager.py` | `StreamManager` — loads `shared/configs/config.yaml`, resolves `mock` vs `live` mode, and on `connect_stream(source, name, answers)` turns the onboarding answers into that camera's `LocationProfile`, `PersistenceGate` and `SeverityTracker` (without answers: the `decision_gate` values from config). Also runs `infer_window()`, stores alerts (`get_alerts()`), and serves `get_metrics_summary()`. |
| `backend/decision/state.py` | `AlertState` (`SMOKE`, `FIRE`, `UNCERTAIN`, `NO_EVENT`), `FrameEvidence`, and `GateDecision` dataclasses. |
| `backend/decision/persistence_gate.py` | `PersistenceGate` (3-of-5 FIFO windowing, hysteresis, cooldown, optional physics agreement) + Phase 2 stubs `gate(..., sigma=None)` and `calibrate(logits, temperature=None)`. |
| `backend/decision/scene_baseline.py` | `SceneBaseline` (built from config with `from_config()`), `box_iou()` — a new camera first watches for `scene_baseline.learning_sec` (20 s). Still, smoke-like spots seen then (a wall, a lamp) are remembered and ignored afterwards. Only smoke is learned: fire is never background, and smoke that moves or grows is never ignored. `relearn` restarts it. |
| `backend/decision/location_profile.py` | `CameraAnswers`, `LocationProfile`, `resolve_profile()` — turns the onboarding answers (place, indoor/outdoor, routine flame or smoke, sensitivity) into the observation window (seconds to frames), thresholds, growth factor and the stage at which each class first sends a phone alarm. Presets live in `location_profiles` in `config.yaml` and are unvalidated starting values. |
| `backend/decision/severity.py` | `SeverityTracker`, `SeverityUpdate`, `largest_area_fraction()` — after the gate confirms an alert, Stage 1 starts; the stage rises each time the detection stays `growth_factor` times bigger (or smoke becomes fire), each rise triggering a new alarm. Heuristic, not a measured severity. Not yet wired into `CameraWorker`. |
| `backend/decision/shadow.py` | `TemporalScorer`, `ShadowVerifier` — count-only optical-flow and ConvLSTM checks recorded next to each alert; they never raise or block one. |
| `backend/storage/alert_store.py` | `MemoryAlertStore`, `JsonlAlertStore`, `build_alert_store()` — where alerts are kept (`storage.backend` in the config, or env `ALERT_STORE`). |
| `model/detectors/attention.py` | `SpatialAttention`, `add_spatial_attention()` — ablation layer on the P3/P4/P5 maps; not used live. |
| `scripts/train_attention.py`, `scripts/eval_attention.py` | B200 ablation: fine-tune with and without attention (`--lr-mult` gives the attention layers a faster learning rate), then score named runs on the D-Fire test set. |
| `scripts/train_temporal.py` | B200: trains the ConvLSTM on detector features (KMU, FURG, UCF-Crime train clips) and compares it with a persistence rule. |
| `tests/conftest.py`, `tests/test_optical_flow.py`, `tests/test_shadow_and_store.py` | Test setup (in-memory alerts, no notifications), optical-flow tests, and count-only check and storage tests. |
| `backend/decision/smoke_motion.py` | `SmokeMotionCheck` (built from config with `from_config()`) — per-camera ring-normalized `1.5s` pixel-change check filtering static glare on borderline smoke (`< 0.55`) while letting moving/high-confidence smoke through. |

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
| `frontend/my-app/src/App.tsx` | Main React + TypeScript monitoring dashboard UI. The sidebar "Add device" (`+`) button opens `SetupDialog`; camera tiles and the incident list show the severity stage; the banner and siren follow `alarm_due`, not `alert_active`. |
| `frontend/my-app/src/main.tsx` | React DOM mount entrypoint. |
| `frontend/my-app/src/Root.tsx` | `Root` — signed out: the public pages, one per hash address (`#/`, `#/how-it-works`, `#/solutions`, `#/demo`, `#/about`, `#/contact`, `#/privacy`, `#/terms`, `#/login`), with per-page tab titles; signed in: the dashboard, which opens the camera setup right after sign-in. |
| `frontend/my-app/src/siteLinks.ts` | `Route` type, `href()` and the shared button classes for the public pages. Kept apart from components so fast refresh works. |
| `frontend/my-app/src/places.ts` | `PLACE_GROUPS` and `PLACE_SOURCES` — the six place groups ordered by fire risk, with the Indian fire statistic behind each and what the camera does there. The one list used by the setup dialog, the home page and the Solutions page; keys must match `location_profiles.place_to_preset`. |
| `frontend/my-app/src/SiteLayout.tsx` | `SiteLayout` (skip link, sticky header with mobile menu, footer, focus moved to the main area on page change), plus `Section`, `Eyebrow`, `PageHero` and `CtaBand` building blocks. |
| `frontend/my-app/src/Logo.tsx` | `Logo` — the brand mark (a camera lens ring around a flame on a dark tile) as an inline SVG, used on the homepage, demo, login and dashboard sidebar. `frontend/my-app/public/favicon.svg` is the same drawing for the browser tab. |
| `frontend/my-app/src/Home.tsx` | `Home` — homepage: hero, figures, how it works, capabilities, places, stages, process, FAQ and closing call to action. |
| `frontend/my-app/src/InfoPages.tsx` | `HowItWorks`, `Solutions`, `About`, `Contact` (builds a message to copy; sends nothing), `Privacy` and `Terms`. Privacy text describes what the code does. |
| `frontend/my-app/src/Demo.tsx` | `Demo` — page inside `SiteLayout`; five camera slots of one station replaying recorded clips. On the fire camera the stage and phone alerts replay `public/demo/timeline.json`, the real recorded output of the detector and alert logic. Empty slots say so. |
| `frontend/my-app/src/SetupDialog.tsx` | `SetupDialog` — add-device dialog: camera source plus the onboarding questions (place, indoor/outdoor, is flame or smoke routine, sensitivity); posts `{source, name, answers}` to `/api/v1/streams/connect`. |
| `frontend/my-app/src/Login.tsx` | `Login` and the `Role` type — demo sign-in (not real authentication): `admin@gmail.com` with password `admin` is `admin`; any other `@gmail.com` address with any password is `user`. Rendered inside `SiteLayout`. |
| `frontend/my-app/src/SignUp.tsx` | `SignUp` — two-step account creation (email a code, then enter it with a password), opened from the login page. |
| `frontend/my-app/src/browserCamera.ts` | Opens this device's webcam and uploads JPEG frames to the backend until the camera is removed or the user signs out. |
| `frontend/my-app/public/demo/` | Demo assets: `timeline.json` (recorded stages for the fire clip) and five clips from the MIVIA set (`cam-fire.mp4` from `fire8`; `cam-normal-1/2.mp4` from `fire30/31`; `cam-normal-3/4.mp4` are later 16 s segments of `fire31` and `fire30`, cropped to the door and the cabinets so they look like other cameras). The real detector finds nothing in the four normal clips. Licence for the MIVIA clips is not confirmed, and `cam-fire.mp4` carries a third-party watermark. |
| `frontend/my-app/src/StatusBanners.tsx` | `StatusBanners` — fire/smoke, lost-connection, mock-mode and stopped-camera warnings shown on every tab. |
| `frontend/my-app/src/CameraCard.tsx` | `CameraCard` — one camera tile: video with retry, snapshot, fullscreen, reset and disconnect. |
| `frontend/my-app/src/Dashboard.tsx` | `Dashboard` — console overview: key figures, status rings and recent incidents, all from live backend data. |
| `frontend/my-app/src/CameraList.tsx` | `CameraList` — searchable camera list on the Live page; picking one shows it on its own. |
| `frontend/my-app/src/index.css` | Tailwind entry, colour values (light public site, dark `.console` for the signed-in app), base layer (16px text, 3px focus rings, skip link), the icon class and the head voice. |
| `frontend/my-app/index.html` | Vite HTML shell hosting `#root`, plus the font links (Mona Sans, Material Symbols). |
| `frontend/my-app/package.json` | Frontend npm dependencies (`react`, `vite`, `tailwindcss`) and scripts (`dev`, `build`, `lint`). |
| `frontend/my-app/tailwind.config.js` | The light theme (white background): the only place a colour, face, radius or shadow is declared. Token names still start with `dark-` so components did not change; only the values did. |
| `frontend/my-app/postcss.config.js` | PostCSS pipeline that runs Tailwind and Autoprefixer over `index.css`. |
| `frontend/my-app/vite.config.ts` | Vite bundler & dev server configuration. |
| `frontend/my-app/tsconfig*.json` / `eslint.config.js` | TypeScript compiler configs and ESLint rules. |
| `shared/configs/config.yaml` | Single source of truth for hyperparameters, thresholds, and paths, including `severity` (max stage, size floor) `location_profiles` (presets including `low_risk`, place-to-preset map grouped by fire risk, answer adjustments) and `scene_baseline` (learning time and rules). The preset values are unvalidated starting points. |
| `scripts/make_demo_timeline.py` | CLI that runs the detector, gate and severity tracker on one video for a chosen place and writes the demo's `timeline.json`. |
| `shared/contracts/openapi.json` | Exported FastAPI OpenAPI schema for Frontend type generation. |
| `scripts/detect_video.py` | Standalone CLI (`parse_args()`, `main()`) running YOLO `.pt` weights + `PersistenceGate` on `.mp4` files, RTSP CCTV streams, laptop webcam (`0`), USB mobile webcam (`1` via Iriun/DroidCam), or HTTP streams (`IP Webcam`) with snapshot saving. |
| `run_eval.py` | **Main evaluation CLI entrypoint** (`load_config()`, `parse_args()`, `main()`) and default `Dockerfile`/`Dockerfile.cpu` `CMD`. Loads `shared/configs/config.yaml`, initializes `get_logger()` and `set_seed()`, validates config with `--dry-run`, and serves as the Phase 2 hook for full dataset evaluation (`mAP`, `TTD`, `FAH` + 95% Poisson CI). |
| `tests/test_api.py` | FastAPI REST & WebSocket integration tests (`TestBackendAPI`), including connecting a camera with onboarding answers. |
| `tests/test_signup.py` | Sign-up code checks: single use, expiry, attempt and resend limits, approved-email rules. |
| `tests/test_reliability.py` | Login on by default, server-side admin rights, camera reconnect and notification retries. |
| `tests/test_browser_camera.py` | Browser webcam checks: frame buffering, upload size, session and removal. |
| `tests/test_gate.py` | `PersistenceGate`, 4-state enum, and Phase 2 stub unit tests (`TestPersistenceGate`). |
| `tests/test_metrics.py` | Binary metrics, TTD, FAH, Poisson CI, and ECE stub unit tests (`TestMetrics`). |
| `model/eval/video_eval.py` | Video-level scoring: `load_labels()`, `score_video()` under three rules (single frame, gate with fixed and with auto thresholds), `summarise()`, `sweep_cooldowns()` (re-scores saved detections at several alert hold times) and `drop_static_smoke()` (the live static-glare filter applied to one frame's smoke boxes). |
| `scripts/eval_presets.py` | CLI that runs the detector once per labelled video (`--set VIDEOS=LABELS`, repeatable), caches the detections in `outputs/preset_detections.pkl`, then replays the persistence gate under every preset in `location_profiles.presets` (each with normal, high and low sensitivity) and prints recall, precision, false alarms per hour and missed events. Saves `outputs/preset_eval.json`. |
| `scripts/train_detector.py` | B200-server script (on the server it is `~/cctv-b200/train_full.py`): fine-tunes `best.pt` on D-Fire + FASDD for 42 epochs, validating on a fixed 4,000-image subset; resumes automatically from `last.pt`. Not runnable on a laptop (paths assume the server's home folder). |
| `scripts/prepare_fasdd.py` | B200-server script (`~/cctv-b200/prep_fasdd.py`): makes a YOLO copy of FASDD_CV with class ids swapped to our order (0 smoke, 1 fire). Images must be hard-linked, not symlinked. |
| `scripts/eval_motion_classifier.py` | Cross-validated test of a learned motion-feature check (`model/temporal/motion_features.py`) against a persistence-rule baseline; result 16 Dec: no gain. |
| `scripts/download_ucf_normal.sh` / `run_ucf_normal_eval.sh` | B200-server scripts: download the 120 UCF-Crime normal videos (evaluation only, do not redistribute) and score both models on them for false alarms per hour. |
| `scripts/stop_training_after.py` | B200-server script (`~/cctv-b200/stop_after.py`): waits until N epochs are logged, then stops training cleanly and checks the resume checkpoint. |
| `data/labels/mivia_onsets.csv` | Estimated onset second (when fire or smoke first appears) for the 53 positive clips, with uncertainty and source. 25 were estimated from frame strips, 28 set to 0 because the detector fired in the first 2 s. Used to measure time to detection. |
| `scripts/eval_videos.py` | CLI that runs the detector over labelled videos (with the `SmokeMotionCheck` filter unless `--no-smoke-motion`), prints the comparison, optionally a hold-time table (`--cooldowns`), saves `outputs/video_eval.json`, and with `--publish` writes `outputs/eval_summary.json` for the dashboard. |
| `tests/test_scene_baseline.py` | Unit tests for `SceneBaseline`: a still spot becomes background, moving or grown smoke does not, flickering spots are not learned, reset relearns. |
| `tests/test_scene_learning.py` | Worker-level tests with a stand-in detector: a confident still wall alarms without learning, never alarms with it; fire during learning still alarms; moving smoke on a learned spot is not ignored; relearn. |
| `tests/test_severity.py` | Unit tests for location profiles (using the real `config.yaml`) and the severity tracker: growth, hold time, stage cap, quiet-until-grown places, and that detection can never be switched off. |
| `tests/test_video_eval.py` | Unit tests for video-level scoring, the hold-time sweep and the static-smoke filter, using hand-made detections and synthetic frames (`TestVideoEval`). |
| `docs/TODO.md` | Working to-do list: where the project stopped, measured results, what is done and what remains. |
| `AGENTS.md` | Rules for AI coding agents (no auto-commits, mandatory docstrings/comments, keep `TECHNICAL_GUIDE.md` updated). |
| `README.md` | Project overview, setup instructions, Docker commands, and Phase 1/2 summary. |
| `dataset.md` | Dataset acquisition, composition, and preparation notes. |
| `Dockerfile` / `Dockerfile.cpu` | GPU (CUDA 12.4) and CPU-only container build definitions. |
| `docker-compose.yml` | Multi-mount GPU service running `uvicorn backend.api.app:app`. |
| `requirements.txt` | Pinned Python dependencies (`torch`, `ultralytics`, `fastapi`, `uvicorn`, `pytest`, etc.). |
| `.gitignore` / `.dockerignore` | Excludes `.venv/`, caches, weights, and large local data from Git and Docker build contexts. |
| `.env.example` / `frontend/my-app/.env.example` | Environment variable templates for Backend (`AUTH_ENABLED`, Firebase Admin, alerts) and Frontend (`VITE_API_BASE`, Firebase Web SDK). |
| `docs/TECHNICAL_GUIDE.md` | This guide — complete tree, folder roles, and file-by-file reference. |
| `docs/IMPROVEMENT_PLAN.md` | Improvement areas by priority, biggest challenges, cost-effectiveness for industry and roadmap. |
| `docs/PROJECT_CONDITION.md` | Honest snapshot of what currently works live, what is still a stub/untrained, verified test/build results, and active faults. |
| `docs/AIM_FULFILLMENT_STATUS.md` | Progress tracker mapping each research objective/aim to implemented features and remaining gaps. |
| `docs/PROBLEMS.md` | Verified fault analysis log (severity, root cause, impact, and proposed fixes awaiting approval). |
| `docs/PROJECT_PROGRESS.md` | One-page roll-up: what is done, what is left, rough completion, and where each detail lives. |
| `docs/DESIGN_AND_RESEARCH.md` | Vision and project rules, code ownership and consistency rules, roadmap, target design (edge/cloud, storage, dashboard) and research sources. Replaces the old dev plan, system design and research-sources docs. |
| `docs/archive/` | Superseded docs, the two interactive graphs (outdated since 12 December) and `TODO_HISTORY_12-14Dec.md`. |
| `RUN_GUIDE.md` | Step-by-step setup and run guide (root) for Backend, Frontend, CLI/Camera tools, tests, and Docker. |
| `docs/BACKEND_FRONTEND_SPEC.md` | Canonical model output shapes, FastAPI endpoints, and UI spec. |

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
[backend/decision] PersistenceGate (window and thresholds from the camera's LocationProfile) ──► GateDecision
   │
   ▼
[backend/decision] SeverityTracker (Stage 1 on confirmation; +1 each time the detection stays
                   growth_factor times bigger, or smoke becomes fire) ──► stage, notify, alarm_due
   │
   ▼
[backend/api] StreamManager ──► FastAPI REST / WebSocket (JSON via schemas.py)
   │
   ▼
[frontend/my-app] Home / Demo / Login ──► Dashboard + "Add device" (onboarding questions) ──► phone alerts
```

### Per-camera settings

When a camera is added, the onboarding answers (`place`, `environment`, `routine`, `sensitivity`)
are sent with the connect request. `resolve_profile()` picks a preset from
`location_profiles` in `config.yaml`, scales it by the answers, and returns the observation window
(seconds converted to frames at `sample_fps`), the two thresholds, the growth factor and the stage at
which fire and smoke first send a phone alarm. Rules that hold for every combination (and are
tested): detection is never switched off, a notify stage is never above 2, thresholds stay between
0.35 and 0.70, and the window never exceeds 15 s. A camera added without answers (for example by
"Scan USB cameras") uses the plain `decision_gate` values.

### Stages, not six classes

The model output stays three categories (no event, smoke, fire, plus the reserved `uncertain`). On
top of that the severity tracker gives a stage from 0 (nothing) up to `severity.max_stage` (default
3). The stage is a heuristic driven by how big the detection becomes, not a measured severity.
