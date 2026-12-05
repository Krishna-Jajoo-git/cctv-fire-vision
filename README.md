# cctv-fire-vision

A video-only spatiotemporal early fire and smoke detection framework built on **PyTorch 2.x** and **Ultralytics YOLO11s**, designed to detect early smoke emergence while suppressing false alarms from visually similar distractors (fog, clouds, steam, dust, and glare).

---

## Architecture Overview

1. **Data Ingestion (`src/data/`)**
   - [frame_extractor.py](src/data/frame_extractor.py): Fixed-FPS (`2.0–3.0 FPS`) RGB frame extraction interface from CCTV streams.
   - [sliding_window.py](src/data/sliding_window.py): Overlapping **8-frame** temporal window generator (`window_size: 8`, `window_stride: 2`).
2. **Spatial Backbone (`src/models/spatial_detector.py`)**
   - Ultralytics **YOLO11s** (`yolo11s.pt`) fine-tuned for 2 classes (`fire`, `smoke`) with forward hooks at **`P3` (stride 8)** and **`P4`** to preserve small early-stage plumes.
3. **Temporal Head (`src/models/temporal_convlstm.py`)**
   - 2-layer **ConvLSTM** (`hidden_channels: 64`, `kernel_size: 3`) operating over 8-frame spatial feature sequences.
4. **Emergence Physics (`src/physics/optical_flow.py`)**
   - ROI-restricted **Farnebäck** dense optical flow evaluating upward plume velocity ($\bar{v}_y < 0$), bounding-box expansion rate $d(\text{Area})/dt$, and regional edge-gradient degradation.
5. **Decision & Persistence Gate (`src/decision/`)**
   - Deterministic **N-of-M (`3-of-5` windows)** FIFO persistence gate with cooldown hysteresis in [persistence_gate.py](src/decision/persistence_gate.py).
   - 4-value operational `AlertState` enum in [state.py](src/decision/state.py): `SMOKE`, `FIRE`, `NO_EVENT`, and `UNCERTAIN` (reserved log-only for Phase 2 epistemic variance $\sigma^2$).
6. **Evaluation & Deployment (`src/eval/`, `src/deploy/`)**
   - [metrics.py](src/eval/metrics.py): Binary classification metrics, Time-to-Detection (`TTD`), and False Alarms per Hour (`FAH`) with **95% Poisson confidence intervals**.
   - [export.py](src/deploy/export.py): Phase 2 ONNX (`export_onnx`) and TensorRT (`build_tensorrt_engine`) export interfaces.

---

## Project Structure

```text
cctv-fire-vision/
├── configs/
│   └── config.yaml              # Centralized model, gate, physics, and eval config
├── data/
│   ├── raw/                     # Raw video corpora (gitignored)
│   ├── processed/               # Extracted frames & sequences
│   ├── feature_cache/           # Cached P3/P4 backbone features for ConvLSTM
│   └── manifests/               # Split definitions & SHA-256 dataset manifests
├── docs/                        # Project proposals & Phase 1 implementation plan
├── src/
│   ├── data/                    # FrameExtractor & SlidingWindowDataset
│   ├── models/                  # SpatialDetector (YOLO11s) & TemporalConvLSTM
│   ├── physics/                 # OpticalFlowAnalyzer (Farnebäck kinematics)
│   ├── decision/                # AlertState, PersistenceGate & Phase 2 stubs
│   ├── eval/                    # Binary metrics, TTD, FAH, Poisson CI & ECE stubs
│   ├── deploy/                  # ONNX / TensorRT export stubs
│   └── utils/                   # Structured logging & deterministic seeding
├── tests/
│   ├── test_gate.py             # Persistence gate, 4-state enum & stub tests
│   └── test_metrics.py          # Metrics, Poisson CI & calibration stub tests
├── requirements.txt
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
python run_eval.py --config configs/config.yaml --dry-run

# Run unit tests
pytest -v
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
| `AlertState.UNCERTAIN` | [src/decision/state.py](src/decision/state.py) | Reserved enum value (never triggers alerts) | Epistemic variance ($\sigma^2$) routing |
| `gate(..., sigma=None)` | [src/decision/persistence_gate.py](src/decision/persistence_gate.py) | Accepts `sigma` and ignores it | Adaptive uncertainty-aware gating |
| `calibrate(logits, temperature=None)` | [src/decision/persistence_gate.py](src/decision/persistence_gate.py) | Identity pass-through | Post-hoc temperature scaling |
| `compute_ece` / `plot_reliability_diagram` | [src/eval/metrics.py](src/eval/metrics.py) | No-op stubs | Calibration error & reliability plots |
| `export_onnx(model, path)` | [src/deploy/export.py](src/deploy/export.py) | Raises `NotImplementedError` | ONNX FP16 / TensorRT deployment |
