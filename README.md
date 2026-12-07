# cctv-fire-vision

A video-only spatiotemporal early fire and smoke detection framework built on **PyTorch 2.x** and **Ultralytics YOLO11s**, designed to detect early smoke emergence while suppressing false alarms from visually similar distractors (fog, clouds, steam, dust, and glare).

---

## Architecture Overview

1. **Data Ingestion (`model/data/`)**
   - [frame_extractor.py](model/data/frame_extractor.py): Fixed-FPS (`2.0–3.0 FPS`) RGB frame extraction interface from CCTV streams.
   - [sliding_window.py](model/data/sliding_window.py): Overlapping **8-frame** temporal window generator (`window_size: 8`, `window_stride: 2`).
2. **Spatial Backbone (`model/detectors/spatial_detector.py`)**
1. **Data Ingestion (`model/data/`)**
   - [frame_extractor.py](model/data/frame_extractor.py): Fixed-FPS (`2.0–3.0 FPS`) RGB frame extraction interface from CCTV streams.
   - [sliding_window.py](model/data/sliding_window.py): Overlapping **8-frame** temporal window generator (`window_size: 8`, `window_stride: 2`).
2. **Spatial Backbone (`model/detectors/spatial_detector.py`)**
   - Ultralytics **YOLO11s** (`yolo11s.pt`) fine-tuned for 2 classes (`fire`, `smoke`) with forward hooks at **`P3` (stride 8)** and **`P4`** to preserve small early-stage plumes.
3. **Temporal Head (`model/temporal/temporal_convlstm.py`)**
3. **Temporal Head (`model/temporal/temporal_convlstm.py`)**
   - 2-layer **ConvLSTM** (`hidden_channels: 64`, `kernel_size: 3`) operating over 8-frame spatial feature sequences.
4. **Emergence Physics (`model/physics/optical_flow.py`)**
4. **Emergence Physics (`model/physics/optical_flow.py`)**
   - ROI-restricted **Farnebäck** dense optical flow evaluating upward plume velocity ($\bar{v}_y < 0$), bounding-box expansion rate $d(\text{Area})/dt$, and regional edge-gradient degradation.
5. **Decision & Backend API (`backend/`)**
   - Deterministic **N-of-M (`3-of-5` windows)** FIFO persistence gate with cooldown hysteresis in [persistence_gate.py](backend/decision/persistence_gate.py).
   - 4-value operational `AlertState` enum in [state.py](backend/decision/state.py): `SMOKE`, `FIRE`, `NO_EVENT`, and `UNCERTAIN`.
   - FastAPI REST & WebSocket service in [backend/api/](backend/api/app.py).
6. **Evaluation & Deployment (`model/eval/`, `model/deploy/`)**
   - [metrics.py](model/eval/metrics.py): Binary classification metrics, Time-to-Detection (`TTD`), and False Alarms per Hour (`FAH`) with **95% Poisson confidence intervals**.
   - [export.py](model/deploy/export.py): Phase 2 ONNX (`export_onnx`) and TensorRT (`build_tensorrt_engine`) export interfaces.
7. **Frontend (`frontend/my-app/`)**
   - Vite + React + TypeScript monitoring console UI (Phase 1 demo/mock view) showing live feed status, alert states, and evaluation metrics.

---

## Project Structure

```text
cctv-fire-vision/
├── model/                       # [Model & Eval Track]
├── model/                       # [Model & Eval Track]
│   ├── data/                    # FrameExtractor & SlidingWindowDataset
│   ├── detectors/               # SpatialDetector (YOLO11s + P3/P4 hooks)
│   ├── temporal/                # TemporalConvLSTM (2-layer, 64 ch)
│   ├── detectors/               # SpatialDetector (YOLO11s + P3/P4 hooks)
│   ├── temporal/                # TemporalConvLSTM (2-layer, 64 ch)
│   ├── physics/                 # OpticalFlowAnalyzer (Farnebäck kinematics)
│   ├── eval/                    # Binary metrics, TTD, FAH & 95% Poisson CI
│   ├── eval/                    # Binary metrics, TTD, FAH & 95% Poisson CI
│   ├── deploy/                  # ONNX / TensorRT export stubs
│   └── utils/                   # Structured logging & deterministic seeding
├── backend/                     # [Backend Track]
│   ├── api/                     # API package (Phase 2 service wiring placeholder)
│   └── decision/                # AlertState & PersistenceGate (3-of-5)
├── frontend/                    # [Frontend Track]
│   └── src/
│       ├── types/               # Auto-generated OpenAPI types (api.d.ts)
│       ├── mocks/               # Offline mock stream fixtures
│       ├── services/            # REST & WebSocket API client
│       └── components/          # VideoOverlay, GateStatus, Physics, Timeline, Metrics
├── shared/                      # [Shared Single Source of Truth]
│   ├── configs/config.yaml      # Centralized model, gate, physics, and eval config
│   └── contracts/               # Shared OpenAPI schema (openapi.json)
├── data/                        # Raw, processed, cached P3/P4 features & manifests
├── docs/                        # Plans & parallel dev guides
├── tests/                       # Unit & API tests (test_gate.py, test_metrics.py)
├── Dockerfile                   # Single-command CUDA container build
├── docker-compose.yml           # GPU-enabled compose service
├── requirements.txt             # Python dependencies
└── run_eval.py                  # CLI evaluation & config validation entrypoint
```

---

## Setup & Quick Start (Windows PowerShell)

### 1. Create & Activate Virtual Environment (Python 3.11)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

*(If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once first.)*

### 2. Install CUDA-Enabled PyTorch & Dependencies

Install the CUDA 12.x PyTorch build first so `pip` does not pull CPU-only wheels, then install the remaining dependencies:

```powershell
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
```

### 3. Verify Installation

```powershell
# Validate config & environment
python run_eval.py --config shared/configs/config.yaml --dry-run

# Run FastAPI backend
uvicorn backend.api.app:app --host 0.0.0.0 --port 8000 --reload

# Run unit tests
pytest -v
```

### 4. Run Frontend (Monitoring Console)

```powershell
cd frontend/my-app
npm install
npm run dev
```

For a production build:

```powershell
npm run build
npm run preview
```

---

## Docker (Single-Command Build & Run)

The [Dockerfile](Dockerfile) uses `pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime` and packs all dependencies from [requirements.txt](requirements.txt).

```powershell
# Build the image with a single command
docker build -t cctv-fire-vision:phase1 .

# Run config validation (GPU)
docker run --rm --gpus all cctv-fire-vision:phase1

# Run unit tests inside the container
docker run --rm cctv-fire-vision:phase1 pytest -v

# Or build and run with Docker Compose
docker compose up --build
```

---

## Latency Definitions & Hardware Notes

- **Inference Latency** (`< 80 ms / window` target): Compute time to process one 8-frame sliding window through the pipeline on a local RTX GPU.
- **Detection Delay / TTD** (`3–6 s` target): Elapsed wall-clock video time from initial smoke emergence to the first confirmed alert.
- **6 GB VRAM Note (e.g., RTX 4050 Laptop)**: `640×640` training and inference fit within 6 GB VRAM. If scaling to `960`/`1280 px`, keep the spatial backbone frozen, use batch size `1–2` with gradient accumulation, and cache `P3`/`P4` features before training the ConvLSTM.

---

## Phase 1 vs. Phase 2 Handoff Contracts

Phase 1 delivers the deterministic detection engine, evaluation harness, and verified Phase 2 interface stubs:

| Contract | Location | Phase 1 Behavior | Phase 2 Target |
| :--- | :--- | :--- | :--- |
| `AlertState.UNCERTAIN` | [backend/decision/state.py](backend/decision/state.py) | Reserved enum value (never triggers alerts) | Epistemic variance ($\sigma^2$) routing |
| `gate(..., sigma=None)` | [backend/decision/persistence_gate.py](backend/decision/persistence_gate.py) | Accepts `sigma` and ignores it | Adaptive uncertainty-aware gating |
| `calibrate(logits, temperature=None)` | [backend/decision/persistence_gate.py](backend/decision/persistence_gate.py) | Identity pass-through | Post-hoc temperature scaling |
| `compute_ece` / `plot_reliability_diagram` | [model/eval/metrics.py](model/eval/metrics.py) | No-op stubs | Calibration error & reliability plots |
| `export_onnx(model, path)` | [model/deploy/export.py](model/deploy/export.py) | Raises `NotImplementedError` | ONNX FP16 / TensorRT deployment |
| `AlertState.UNCERTAIN` | [backend/decision/state.py](backend/decision/state.py) | Reserved enum value (never triggers alerts) | Epistemic variance ($\sigma^2$) routing |
| `gate(..., sigma=None)` | [backend/decision/persistence_gate.py](backend/decision/persistence_gate.py) | Accepts `sigma` and ignores it | Adaptive uncertainty-aware gating |
| `calibrate(logits, temperature=None)` | [backend/decision/persistence_gate.py](backend/decision/persistence_gate.py) | Identity pass-through | Post-hoc temperature scaling |
| `compute_ece` / `plot_reliability_diagram` | [model/eval/metrics.py](model/eval/metrics.py) | No-op stubs | Calibration error & reliability plots |
| `export_onnx(model, path)` | [model/deploy/export.py](model/deploy/export.py) | Raises `NotImplementedError` | ONNX FP16 / TensorRT deployment |
