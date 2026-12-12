# Master Planner & Parallel Development Guide — `cctv-fire-vision`

**Framework:** PyTorch 2.x + Ultralytics YOLO11s + FastAPI + React/Vite  
**Purpose:** Single master planner consolidating project vision, core definitions, directory isolation, contract-first sync rules, phased execution roadmap, and pre-merge verification.

> **Related Docs:**
> - Architecture & File Roles: [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md)
> - API & Output Contract: [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md)
> - Edge vs. Cloud Design: [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md)
> - Live Status & Gaps: [PROJECT_CONDITION.md](PROJECT_CONDITION.md) | [AIM_FULFILLMENT_STATUS.md](AIM_FULFILLMENT_STATUS.md) | [PROBLEMS.md](PROBLEMS.md)

---

## 1. Core Vision & Key Principles

> **The One-Line Output:** A video goes in. If real fire or smoke appears, the system draws a box around it and raises an alert with **where, what, how sure, and when** — while ignoring steam, fog, dust, sunlight, and glare.

### Essential Definitions & Scientific Rules
- **Early smoke = small bounding boxes:** At `640×640`, a normalized YOLO width of `0.02` is ~`13 px`. Early detection means catching small/faint plumes without waiting for large flames — measured in pixels and bounding boxes, not physical ppm/grams.
- **Temporal consistency over single frames:** Every alert must pass `3-of-5` window persistence (`PersistenceGate`) and/or temporal motion verification (`SmokeMotionCheck`) rather than firing on single-frame flickers.
- **Latency Separation Rule:** Always report **compute speed** (`inference_latency_ms`, target `< 80 ms`) separately from **emergence-to-alert delay** (`ttd_sec`, seconds between ground-truth fire/smoke onset and first confirmed alert). Never merge them.
- **FAH (False Alarms per Hour):** False alerts per hour of negative (non-fire) surveillance video — must be reported with 95% Poisson confidence intervals.
- **Generalization Honesty Rule:** No model works on "every camera." Achieve robustness via diverse training cameras, fog/rain/low-light augmentation, resolution-normalized input, and per-camera motion/ROI checks — and claim **"robust across the tested cameras/conditions,"** not "universal."

---

## 2. Parallel Track Ownership (Zero Merge Conflicts)

Each team track owns distinct directories. Do not edit files outside your track without review from the owning track:

| Track | Primary Focus | Owned Paths |
| :--- | :--- | :--- |
| **Model & Physics** | YOLO11s (`P3`/`P4`), ConvLSTM, Farnebäck optical flow | `model/detectors/`, `model/temporal/`, `model/physics/`, `data/feature_cache/`, `outputs/weights/` |
| **Data & Eval** | Frame extraction, sliding windows, metrics, Poisson CI | `model/data/`, `model/eval/`, `data/manifests/`, `run_eval.py` |
| **Backend & Gate** | `PersistenceGate`, `SmokeMotionCheck`, FastAPI REST/MJPEG/WS | `backend/decision/`, `backend/api/`, `tests/test_gate.py`, `tests/test_api.py` |
| **Frontend UI** | 4-tab monitoring dashboard, live camera slots, telemetry | `frontend/my-app/` |
| **Shared (Locked)** | Config, dependencies, Docker, OpenAPI contracts | `shared/configs/config.yaml`, `shared/contracts/`, `requirements.txt`, `Dockerfile` |

---

## 3. Global Consistency & Contract-First Sync Rules

1. **Single Config Source (`shared/configs/config.yaml`)**
   - Never hardcode thresholds (`fire_threshold`, `smoke_threshold`, `n_of_m_required: 3`, `n_of_m_window: 5`, `window_size: 8`, `image_size: [640, 640]`, `smoke_motion`) in Python or Frontend code.
   - All Python modules read `shared/configs/config.yaml`; Frontend reads live config/metrics via `GET /api/v1/metrics/summary` and `GET /api/v1/config`.
2. **Single Enum & Naming Convention**
   - **JSON keys:** Strictly `snake_case` everywhere with explicit unit suffixes (`_sec`, `_ms`, `_per_hour`, `_xyxy`).
   - **State enum:** `AlertState` (`"smoke"`, `"fire"`, `"uncertain"`, `"no_event"`) is defined **once** in `backend/decision/state.py` and imported into `backend/api/schemas.py`.
   - **Class IDs:** `{0: "smoke", 1: "fire"}` in `yolo11s_fire_smoke.pt` (`{0: "no_event", 1: "fire", 2: "smoke"}` in `TemporalConvLSTM`).
3. **Contract-First OpenAPI Sync**
   ```text
   backend/decision/state.py + backend/api/schemas.py  (Single Source of Truth)
                      │
                      ▼  (FastAPI exports OpenAPI schema)
          shared/contracts/openapi.json
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
   Backend (pytest)       Frontend (openapi-typescript)
   ```
   Whenever `schemas.py` or `routes.py` changes, regenerate `shared/contracts/openapi.json` and run `npx openapi-typescript shared/contracts/openapi.json -o frontend/my-app/src/types/api.d.ts`.

---

## 4. Phased Execution Roadmap (Current Status → Completion)

| Phase | Scope & Deliverables | Status |
| :--- | :--- | :--- |
| **Phase 1 — Core Live Pipeline** | YOLO11s weights (`yolo11s_fire_smoke.pt`), `PersistenceGate` (`3-of-5`), FastAPI dynamic USB/RTSP/IP/MP4 streaming, 4-tab React/Vite dashboard, `5s`/`120s` alarm duration, `SmokeMotionCheck` static-glare filter | **Done (Live)** |
| **Phase 1.5 — Stability & Bug Fixes** | Fix [PROBLEMS.md](PROBLEMS.md) #1 (`auto_threshold` inflation), #3 (`config.yaml` class order), #4 (`infer_window` `frames_b64`), #5 (hysteresis clamp), #6 (`metrics/summary` live latency), #7 (bounded `alerts`), #8 (`detect_video.py` config) | **Next Up** |
| **Phase 2 — Spatiotemporal & Physics** | Implement `SpatialDetector` (`P3`/`P4` hooks), train `TemporalConvLSTM` (`outputs/weights/convlstm_64ch.pt`), wire `OpticalFlowAnalyzer` (`mean_vy < 0`, `d(Area)/dt`), add glare hard negatives | **Planned** |
| **Phase 3 — Multi-Condition Eval & Ablation** | Implement `FrameExtractor`, wire `run_eval.py` for fog, rain, low-illumination, and complex-background splits (MIVIA, UCF-Crime, FIgLib), run ablation table (Spatial vs. +Temporal vs. +Attention) & generate `outputs/eval_summary.json` | **Planned** |
| **Phase 4 — Edge Deployment** | Set `alarm.use_prototype_duration: false` (`120s`), implement ONNX FP16 / TensorRT export in `model/deploy/export.py`, verify GPU/CPU Docker builds | **Future** |

---

## 5. Git Branching & Pre-Merge Verification Gate

- **No Automatic Commits/Pushes:** Only commit or push when explicitly requested; resolve PR reviews before merging into `main`.
- **Pre-Merge Verification Checklist:**
  1. **Evaluation Dry-Run:** `.\.venv\Scripts\python.exe run_eval.py --config shared/configs/config.yaml --dry-run`
  2. **Backend & ML Tests:** `.\.venv\Scripts\python.exe -m pytest -v`
  3. **Frontend Build & Lint:** `npm --prefix frontend\my-app run lint` and `npm --prefix frontend\my-app run build`
  4. **Docs Sync:** Update [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) whenever files are added, renamed, moved, or deleted.
