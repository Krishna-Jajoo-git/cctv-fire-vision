# cctv-fire-vision

Early fire and smoke detection for ordinary CCTV, USB and phone cameras, built on **PyTorch 2.x** and **Ultralytics YOLO11s**. It tries to alert early while ignoring things that only look like fire (fog, clouds, steam, dust, glare), and it tunes how patient it is to the place each camera watches.

It supplements certified fire detectors and alarms. It does not replace them.

---

## Model weights

Weights are not stored in git (`*.pt` is ignored). Download `best.pt` from the latest model release (`model-v2`: D-Fire + FASDD, https://github.com/meeta13-byte/cctv-fire-vision/releases/tag/model-v2) and save it as `models/best.pt`. The release page lists its SHA256; check it with `shasum -a 256 models/best.pt`. The earlier D-Fire-only model is release `model-v1`.

## What it does today

1. **Detects** fire and smoke in each frame with a YOLO11s model fine-tuned on D-Fire and FASDD (`models/best.pt`, swapped in 16 December; the older D-Fire-only model is `models/best_dfire_only.pt`; class 0 = smoke, class 1 = fire).
2. **Confirms over time** with an N-of-M persistence gate, so one odd frame never raises an alarm. A static-glare check (`SmokeMotionCheck`) drops smoke boxes that never move.
3. **Gives each alert a stage.** Stage 1 when fire or smoke is confirmed; one stage up each time the detection stays clearly bigger (smoke turning into fire is one step up); at most 3 stages. Every step up sends a new phone alert. The stage comes from how big the detection box becomes. That is a heuristic, not a measured severity.
4. **Adapts to the place.** When a camera is added, the user answers four questions: where it is, indoors or outdoors, whether flame or smoke is part of normal work there, and how sensitive detection should be. The answers choose how long the system watches, its thresholds, and the stage at which it first alarms (for example, where flame is normal work, such as a kitchen, it alarms only once the fire has grown). Places are grouped by how likely and how costly a fire is there, using Indian fire data (NCRB and others; see `docs/DESIGN_AND_RESEARCH.md`). Detection is never switched off by any answer. A new camera also spends its first 20 seconds learning its surroundings: still, smoke-like spots such as a wall are remembered and ignored, while fire and moving or growing smoke never are.
5. **Shows it in a website:** nine public pages on a white theme (including a Demo and a Login), a five-camera demo of recorded clips, a demo login, and a dashboard where "Add device" (+) connects more cameras.

### What is not built yet

The original plan also had a spatial attention block, a ConvLSTM temporal head and optical-flow motion checks. The ConvLSTM is an untrained shell, optical flow is an empty stub, and neither is used by the live pipeline. The live pipeline today is detector, gate, glare check, and severity stage. See [docs/TODO.md](docs/TODO.md) for the full list and for what the evaluation has and has not shown.

### Caveats

- The per-place settings (`location_profiles` in `shared/configs/config.yaml`) are **starting values that have not been validated on real sites**. Tune them on matching footage before relying on them.
- The evaluation so far uses public clips (MIVIA, D-Fire), not our own cameras, with only 14.8 minutes of true negatives. Numbers are in [docs/TODO.md](docs/TODO.md); a one-page summary of what is done and left is in [docs/PROJECT_PROGRESS.md](docs/PROJECT_PROGRESS.md).
- The website login is a **placeholder**, not authentication. `admin@gmail.com` with password `admin` is the admin (full access); any other Gmail address with any password is a user (watch cameras, view incidents, add devices; no Settings, Diagnostics, telemetry export, USB scan, reset or disconnect). The roles only hide controls in the page: the backend API has no login, so anyone who can reach it can call it directly.
- The recorded fire clip in the demo comes from the MIVIA set. Its licence is not confirmed and it carries a third-party watermark.

---

## How a frame becomes an alert

```text
camera / video file
   │  sampled at 2 frames per second
   ▼
YOLO11s (models/best.pt)  ──►  fire / smoke boxes with confidence
   ▼
SmokeMotionCheck          ──►  drops smoke that never moves (glare)
   ▼
PersistenceGate           ──►  N-of-M window, thresholds from the camera's profile
   ▼
SeverityTracker           ──►  stage 1..3, and whether a phone alert is due
   ▼
FastAPI  ──►  React dashboard and webhook (phone alert)
```

The profile (window, thresholds, growth factor, first alarm stage) comes from `backend/decision/location_profile.py`, which reads `shared/configs/config.yaml`. Observation time is set in seconds and converted to frames at the sample rate.

---

## Project structure

```text
cctv-fire-vision/
├── backend/
│   ├── api/                  # FastAPI REST and WebSocket service, camera workers
│   └── decision/             # PersistenceGate, SmokeMotionCheck, LocationProfile, SeverityTracker, AlertState
├── model/                    # data, detectors, temporal (shell), physics (stub), eval, deploy, utils
├── frontend/my-app/          # React + Vite website: Home, Demo, Login, dashboard, SetupDialog
├── shared/
│   ├── configs/config.yaml   # thresholds, gate, severity, location profiles (single source of truth)
│   └── contracts/openapi.json
├── scripts/                  # video evaluation, video detection, demo timeline
├── tests/
├── docs/
├── Dockerfile, docker-compose.yml, requirements.txt, run_eval.py
└── RUN_GUIDE.md
```

See [docs/TECHNICAL_GUIDE.md](docs/TECHNICAL_GUIDE.md) for the folder-by-folder and file-by-file breakdown, [RUN_GUIDE.md](RUN_GUIDE.md) for step-by-step running, and [AGENTS.md](AGENTS.md) for contributor and AI-agent rules.

---

## Quick start

macOS or Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm --prefix frontend/my-app install

.venv/bin/python run_eval.py --config shared/configs/config.yaml --dry-run
.venv/bin/python -m pytest -v

# backend (DISABLE_CAMERA_PROBE=1 skips scanning for USB cameras at startup)
DISABLE_CAMERA_PROBE=1 .venv/bin/python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
# website, in a second terminal
npm --prefix frontend/my-app run dev -- --host 127.0.0.1 --port 5173
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt

python run_eval.py --config shared/configs/config.yaml --dry-run
pytest -v
uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:5173. Choose **Demo** to see the five-camera station, or **Login** (`admin@gmail.com` / `admin` for admin, or any other Gmail address and password for a user), then answer the questions to connect a camera. A video file path works as a camera source.

### Docker

```powershell
docker build -t cctv-fire-vision:phase1 .
docker compose up --build
```

The Docker setup has not been built or run since the model was moved to `models/best.pt`; `docker-compose.yml` mounts it, but that is untested.

### Evaluating on video

```bash
.venv/bin/python scripts/eval_videos.py --help
```

It scores the detector plus the gate (and the glare check, unless `--no-smoke-motion`) on labelled clips, and `--cooldowns` compares alert hold times. To regenerate the demo timeline: `scripts/make_demo_timeline.py`.

---

## Reserved for later

| Contract | Location | Behaviour now | Later |
| :--- | :--- | :--- | :--- |
| `AlertState.UNCERTAIN` | [backend/decision/state.py](backend/decision/state.py) | Reserved value, never raises an alert | Uncertainty-aware routing |
| `gate(..., sigma=None)` | [backend/decision/persistence_gate.py](backend/decision/persistence_gate.py) | Accepts `sigma` and ignores it | Uncertainty-aware gating |
| `calibrate(logits, temperature=None)` | [backend/decision/persistence_gate.py](backend/decision/persistence_gate.py) | Identity pass-through | Temperature scaling |
| `compute_ece` / `plot_reliability_diagram` | [model/eval/metrics.py](model/eval/metrics.py) | No-op stubs | Calibration error and reliability plots |
| `export_onnx(model, path)` | [model/deploy/export.py](model/deploy/export.py) | Raises `NotImplementedError` | ONNX and TensorRT export |
