<div align="center">

<img src="frontend/my-app/public/favicon.svg" alt="CCTV Fire Vision logo" width="80" />

# CCTV FIRE VISION

Early fire and smoke detection for ordinary CCTV, USB and phone cameras. It tries to alert early while ignoring things that only look like fire, and tunes how patient it is to the place each camera watches.

[![YOLO11s](https://img.shields.io/badge/YOLO11s-Detector-111f68)](https://docs.ultralytics.com/models/yolo11/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.x-ee4c2c?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Strict-3178c6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS-v3-38bdf8?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

</div>

> It supplements certified fire detectors and alarms. It does not replace them.

## FEATURES

### DETECTION AND FALSE ALARM CONTROL

- YOLO11s fine-tuned on D-Fire and FASDD detects smoke and fire in each frame
- N-of-M persistence gate: one odd frame never raises an alarm
- Smoke motion check drops smoke boxes that never move, such as glare
- Scene learning: a new camera spends 20 seconds learning still, smoke-like spots and then ignores them
- Staged alerts: stage 1 on confirmation, one stage up as the detection grows, at most 3

### PER-PLACE BEHAVIOUR

- Four questions per camera: where it is, indoors or outdoors, whether flame is normal there, how sensitive to be
- The answers choose the watching time, thresholds and the stage that first alarms
- Detection is never switched off by any answer

### MONITORING CONSOLE

- Operations overview with camera, alert and detector status
- Live wall with a searchable camera list and three grid layouts
- Snapshot, fullscreen and reload on every camera tile
- Incident list with acknowledgement, alarm sound, and warnings for lost or stopped cameras
- Admin-only settings and diagnostics (a browser-side restriction only, see limitations)

### ALERTS

- Alarm in the browser and an HTTP webhook from the server, for example to an [ntfy](https://ntfy.sh) topic
- The server sends the webhook even when the website is closed

### RESEARCH MODULES (RECORD ONLY)

- Optical flow and a ConvLSTM temporal model run beside the detector and record their opinion
- Neither can raise or block an alarm
- Spatial attention was trained and compared, and is not in the live model

## RESULTS

| Test | Result |
| --- | --- |
| D-Fire test set | mAP50 0.826, precision 0.812, recall 0.759 |
| 80 video clips (balanced preset) | recall 0.92, precision 1.00 |
| 5.12 hours of normal CCTV (UCF-Crime) | 3.1 false alarms per hour (34.2 before retraining) |
| Still images with no fire or smoke | 0.25% raised a detection |
| Speed on a B200 GPU | 3.9 ms per frame |

**Where it is weak**

| Test | Result |
| --- | --- |
| Simulated rain and darkness (400 images) | recall drops from 0.77 to under 0.50 |
| ConvLSTM on independent clips | worse than a simple 3-of-8 rule |
| Spatial attention | no real gain yet |

Details and future scope: [docs/AIM_FULFILLMENT_STATUS.md](docs/AIM_FULFILLMENT_STATUS.md).

## ARCHITECTURE

```text
camera / video file
   │  sampled at 2 frames per second
   ▼
YOLO11s (models/best.pt)  ──►  fire / smoke boxes with confidence
   ▼                              ┊
SmokeMotionCheck, SceneBaseline   ┊┄►  optical flow, ConvLSTM (record only)
   ▼
PersistenceGate           ──►  N-of-M window, thresholds from the camera's profile
   ▼
SeverityTracker           ──►  stage 1..3, and whether a phone alert is due
   ▼
FastAPI  ──►  React console and webhook
```

Thresholds and profiles live in [shared/configs/config.yaml](shared/configs/config.yaml).

## GETTING STARTED

### 1. Model weights

Weights are not stored in Git. Download `best.pt` from the [`model-v2` release](https://github.com/meeta13-byte/cctv-fire-vision/releases/tag/model-v2) and save it as `models/best.pt`. Check it with `shasum -a 256 models/best.pt` against the value on the release page.

Without weights the backend starts in mock mode and detects nothing real. The ConvLSTM weights are optional and not published.

### 2. Install and run (macOS or Linux)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm --prefix frontend/my-app install

# backend (DISABLE_CAMERA_PROBE=1 skips scanning for USB cameras at startup)
DISABLE_CAMERA_PROBE=1 .venv/bin/python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000

# website, in a second terminal
npm --prefix frontend/my-app run dev -- --host 127.0.0.1 --port 5173
```

**Login is on by default.** For local demo use, put `AUTH_ENABLED=false` in a `.env` file in the project folder. On a server, leave it on, set up Firebase, and list addresses in `ALLOWED_EMAILS` (may use the app) and `ADMIN_EMAILS` (may change settings and stop cameras).

Open http://127.0.0.1:5173. Choose **Demo** for the recorded station, or **Login** (`admin@gmail.com` / `admin` for admin, any other Gmail address for a user). A video file path works as a camera source.

Windows steps are in [RUN_GUIDE.md](RUN_GUIDE.md).

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Mode (live or mock), device and model |
| `GET /api/v1/streams` | Connected cameras |
| `POST /api/v1/streams/connect` | Add a camera |
| `DELETE /api/v1/streams/{id}` | Remove a camera |
| `GET /api/v1/streams/{id}/video` | Annotated video |
| `GET /api/v1/alerts` | Alert history |
| `GET`, `PATCH /api/v1/config` | Alarm settings |

Full contract: [shared/contracts/openapi.json](shared/contracts/openapi.json).

## PROJECT STRUCTURE

| Path | Purpose |
| --- | --- |
| `backend/api/` | FastAPI service and camera workers |
| `backend/decision/` | Persistence gate, motion check, profiles, severity |
| `backend/storage/` | Alert history |
| `model/` | Data, detector, temporal model, optical flow, evaluation |
| `frontend/my-app/` | React website and monitoring console |
| `shared/` | Configuration and API contract |
| `scripts/` | Training and evaluation scripts |
| `tests/` | Automated tests |
| `docs/` | Design, progress and technical guide |

## COMMANDS

| Command | What it does |
| --- | --- |
| `.venv/bin/python -m pytest -v` | Run the tests |
| `.venv/bin/python run_eval.py --config shared/configs/config.yaml --dry-run` | Check the configuration |
| `.venv/bin/python scripts/eval_videos.py --help` | Evaluate on labelled videos |
| `npm --prefix frontend/my-app run build` | Production build |
| `npm --prefix frontend/my-app run lint` | Lint the website |

## LIMITATIONS

- **No real authentication.** The login is a placeholder and the backend has none. Do not expose it to the internet as it is.
- **Not tested on our own cameras.** Results come from public data, and the per-place settings are unvalidated starting values.
- **Speed.** Four cameras on a laptop CPU took 0.7 to 1 second per frame.
- **Docker** files have not been built or run since the current model was added.

## FUTURE SCOPE

- Sign-in, cloud deployment and alerts to a verified phone number
- More video for the temporal model, and a different attention design or a longer retune
- Testing and training with real fog, rain and night footage
- Uncertainty estimation and calibration
- Training for specific locations, and subscriptions

Placeholders already in the code for later work:

| Contract | Location | Behaviour now |
| --- | --- | --- |
| `AlertState.UNCERTAIN` | [state.py](backend/decision/state.py) | Reserved, never raises an alert |
| `gate(..., sigma=None)` | [persistence_gate.py](backend/decision/persistence_gate.py) | Accepts `sigma` and ignores it |
| `calibrate(logits, temperature=None)` | [persistence_gate.py](backend/decision/persistence_gate.py) | Returns its input unchanged |
| `compute_ece`, `plot_reliability_diagram` | [metrics.py](model/eval/metrics.py) | Do nothing |
| `export_onnx(model, path)` | [export.py](model/deploy/export.py) | Raises `NotImplementedError` |

## CREDITS

- Datasets: D-Fire, FASDD, MIVIA, KMU, FURG and UCF-Crime, each under its own terms
- Demo fire video: [RachnaChaudhary1](https://commons.wikimedia.org/wiki/File:Mountain_Forest_Fire_in_Pauri_Garhwal_District.webm), CC BY-SA 4.0, resized and looped
- The other demo clips come from the MIVIA set; their licence is not confirmed

Contributor rules: [AGENTS.md](AGENTS.md). File-by-file guide: [docs/TECHNICAL_GUIDE.md](docs/TECHNICAL_GUIDE.md).
