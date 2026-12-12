# True Project Condition — `cctv-fire-vision`

**Snapshot Date:** 2026-12-12  
**Repository State:** Working prototype (`main...origin/main [behind 4]`, uncommitted local docs/diagram updates)  
**Purpose:** Unvarnished engineering truth of what actually runs today, what is still a stub or mock, what is broken, and what is missing for production or final academic defense.

---

## 1. Executive Reality Check

`cctv-fire-vision` is currently a **working real-time YOLO11s + PersistenceGate prototype**, **not yet** a full spatiotemporal ConvLSTM + optical-flow physics system.

- **What genuinely works end-to-end today:**
  - Live video ingestion via OpenCV (`CameraWorker` in [backend/api/camera_worker.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/api/camera_worker.py)) and CLI ([scripts/detect_video.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/scripts/detect_video.py)) using the fine-tuned `yolo11s_fire_smoke.pt` weights (`19,156,634` bytes, D-Fire trained, classes `{0: 'smoke', 1: 'fire'}`).
  - Temporal `3-of-5` window confirmation (`PersistenceGate` in [backend/decision/persistence_gate.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/decision/persistence_gate.py)) with per-camera isolation, cooldown, and 4-state `AlertState` (`SMOKE`, `FIRE`, `UNCERTAIN`, `NO_EVENT`).
  - Dynamic FastAPI REST + MJPEG + WebSocket backend ([backend/api/](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/api/routes.py)) and 4-tab React + Vite monitoring dashboard ([frontend/my-app/src/App.tsx](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/frontend/my-app/src/App.tsx)) supporting `USB`, `RTSP`, `IP Webcam`, and `MP4` sources plus `5s` prototype / `120s` production alarm duration.
- **What does NOT run live yet (despite existing in `config.yaml` / `docs/`):**
  - `TemporalConvLSTM` (`convlstm_64ch.pt` does not exist; `P3`/`P4` backbone hooks are unimplemented).
  - `OpticalFlowAnalyzer` (Farnebäck upward-plume physics is a `NotImplementedError` stub; `CameraWorker` hardcodes `physics_consistent=True`).
  - Multi-condition benchmark evaluation (`run_eval.py` is a Phase 1 dry-run scaffold; `data/` contains only `.gitkeep` placeholders and no `eval_summary.json` exists).
  - ONNX / TensorRT edge deployment (`model/deploy/export.py` raises `NotImplementedError`).

---

## 2. Verified Build & Test Health

Directly observed on **2026-12-12**:

| Check | Command | Observed Result | Reality Caveat |
| :--- | :--- | :--- | :--- |
| **Config validation** | `.\.venv\Scripts\python.exe run_eval.py --config shared/configs/config.yaml --dry-run` | **Passed** (`seed=42`) | Validates YAML syntax only; does not run dataset evaluation. |
| **Backend & ML unit tests** | `.\.venv\Scripts\python.exe -m pytest -v` | **17 passed, 0 failed** (`3.87s`) | `test_api.py` runs in deterministic/mock `StreamManager` mode and explicitly expects Phase 2 stubs to raise `NotImplementedError`. |
| **Frontend lint** | `npm --prefix frontend\my-app run lint` | **Passed** (`0` errors) | — |
| **Frontend production build** | `npm --prefix frontend\my-app run build` | **Passed** (`120 ms`, `dist/assets/index-DiKBON7i.js` `245.74 kB`) | TypeScript compilation (`tsc -b`) + Vite bundle clean. |

---

## 3. Component-by-Component Reality Matrix

| Component | File(s) | True Condition | Details & Caveats |
| :--- | :--- | :--- | :--- |
| **Spatial Detector (Live)** | `backend/api/camera_worker.py`, `outputs/weights/yolo11s_fire_smoke.pt` | **Live & Working** | Calls `ultralytics.YOLO` directly on BGR frames. Verified on demo videos (`outputs/demo.mp4`, `outputs/demo_videoplayback4.mp4`) and live cameras. |
| **Spatial Detector (ML Wrapper)** | `model/detectors/spatial_detector.py` | **Stub (`NotImplementedError`)** | `load()`, `predict_frame()`, and `extract_features()` (`P3`/`P4` taps) are not implemented yet. |
| **Temporal ConvLSTM** | `model/temporal/temporal_convlstm.py` | **Coded, Untrained, Unwired** | `ConvLSTMCell` and `TemporalConvLSTM` (`256 -> 64ch`, `3` classes) are valid PyTorch modules, but no trained `convlstm_64ch.pt` weights exist and `CameraWorker` does not call it. |
| **Physics / Optical Flow** | `model/physics/optical_flow.py` | **Stub (`NotImplementedError`)** | `OpticalFlowAnalyzer.compute_buoyancy_prior()` raises `NotImplementedError`. Live `CameraWorker` passes `physics_consistent=True` unconditionally. |
| **Frame Extractor** | `model/data/frame_extractor.py` | **Stub (`NotImplementedError`)** | `FrameExtractor.extract_from_video()` raises `NotImplementedError`. |
| **Sliding Window Dataset** | `model/data/sliding_window.py` | **Implemented** | Slices ordered frame indices into `T=8, stride=2` windows for training/offline pipelines. |
| **Persistence Gate** | `backend/decision/persistence_gate.py`, `backend/decision/state.py` | **Live (with Known Bugs)** | `3-of-5` windowing, hysteresis, cooldown, and 4-value `AlertState` work, **but** `auto_threshold` inflates on faint fires ([PROBLEMS.md](PROBLEMS.md) #1) and hysteresis floor drops to `0.25` ([PROBLEMS.md](PROBLEMS.md) #5). |
| **FastAPI Backend** | `backend/api/routes.py`, `app.py`, `stream_manager.py`, `schemas.py` | **Live (with API Gaps)** | Dynamic camera probing, MJPEG streaming, WebSocket events, and 5s/120s alarm duration work. However `POST /api/v1/infer/window` ignores `frames_b64` ([PROBLEMS.md](PROBLEMS.md) #4), `metrics/summary` returns `0.0` without `eval_summary.json` (#6), and `self.alerts` is unbounded (#7). |
| **React + Vite Dashboard** | `frontend/my-app/src/App.tsx` | **Live & Working** | Builds cleanly; dynamically renders connected camera slots and 4 monitoring tabs. Requires backend (`uvicorn`) running on port `8000`. |
| **Evaluation Harness** | `model/eval/metrics.py`, `run_eval.py` | **Scaffold / Partial** | Metric math (`Precision`, `Recall`, `F1`, `TTD`, `FAH`, Poisson CI) is implemented and unit-tested. `compute_ece()` / `plot_reliability_diagram()` are Phase 2 stubs, `data/` has no datasets, and `run_eval.py` does not run model inference yet. |
| **Deployment / Export** | `model/deploy/export.py` | **Stub (`NotImplementedError`)** | `export_onnx()` and `build_tensorrt_engine()` raise `NotImplementedError`. |

---

## 4. Real-World Behavior & Active Faults

These issues directly affect live detection accuracy today (documented in detail in [PROBLEMS.md](PROBLEMS.md)):

1. **False `SMOKE` Alerts on Light Reflections / Glare (Critical — #9, #2):**
   - `yolo11s_fire_smoke.pt` sees diffuse white/gray specular glare on desks, windows, or metallic surfaces as smoke-like texture. Because `OpticalFlowAnalyzer` is unwired (`physics_consistent=True`) and `TemporalConvLSTM` is not active, a **stationary** reflection lasting `>= 3` frames triggers a real `SMOKE` alarm.
2. **Emerging Faint Fires Can Be Suppressed by `auto_threshold` (Critical — #1):**
   - `effective_thresholds()` currently updates `_ambient_fire` / `_ambient_smoke` whenever `not fire_hit and not smoke_hit`, pushing the active threshold up toward `0.70` when a real fire starts faintly around `0.30`.
3. **Label Order Mismatch in Config (High — #3):**
   - [shared/configs/config.yaml](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/shared/configs/config.yaml) declares `0: "fire", 1: "smoke"`, whereas `outputs/weights/yolo11s_fire_smoke.pt` uses `{0: 'smoke', 1: 'fire'}`. Live inference reads `result.names` safely, but future training/eval scripts reading `config.yaml` will invert classes.
4. **Zero Quantitative Multi-Condition Benchmarks Measured Locally:**
   - The D-Fire test numbers (`mAP@50: 0.772`, `Smoke mAP@50: 0.834`, `Fire mAP@50: 0.711`) come from the model release card; **no** local benchmark metrics exist yet for **fog, rain, low illumination, or complex backgrounds** (Objective #4).

---

## 5. Gap to Final Submission / Production

| Milestone | Required Work |
| :--- | :--- |
| **1. Stabilize Live Detection (Immediate)** | Fix [PROBLEMS.md](PROBLEMS.md) #1 (`auto_threshold`), #3 (`config.yaml` class order), #5 (hysteresis clamp), and #9 (two-tier temporal ROI change / glare check without hurting faint-smoke recall). |
| **2. Complete Spatiotemporal Architecture** | Implement `SpatialDetector` (`P3`/`P4` hooks), train `TemporalConvLSTM` (`outputs/weights/convlstm_64ch.pt`), and wire `OpticalFlowAnalyzer` into `CameraWorker`. |
| **3. Complete API & Diagnostics Hygiene** | Fix `infer_window` (`frames_b64` decoding, #4), live latency fallback in `metrics_summary` (#6), bounded `alerts` deque (#7), and CLI config parity (#8). |
| **4. Run Real Multi-Condition Evaluation** | Wire `run_eval.py` to evaluate `yolo11s_fire_smoke.pt` (+ ConvLSTM) across fog, rain, low-light, and glare/complex-background splits and generate `outputs/eval_summary.json`. |
| **5. Production Hardening (Optional Phase 2)** | Set `alarm.use_prototype_duration: false` (`120s`), export ONNX FP16 / TensorRT (`model/deploy/export.py`), and sync/merge `main` with remote (`[behind 4]`). |
