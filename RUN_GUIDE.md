# Run Guide — `cctv-fire-vision`

Step-by-step guide to set up, run, and verify the entire project (Backend, Frontend, Model CLI, Tests, and Docker) smoothly on Windows PowerShell.

---

## 1. Prerequisites

- **Python 3.11** (for `.venv`)
- **Node.js & npm** (for `frontend/my-app`)
- **NVIDIA GPU + Driver** (for CUDA acceleration; CPU fallback is supported for tests and `Dockerfile.cpu`)
- **Docker Desktop** *(optional, for containerized runs)*

---

## 2. One-Time Environment Setup

### 2.1 Python Virtual Environment (`.venv`)
```powershell
# Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install CUDA-enabled PyTorch 2.x first (prevents CPU-only PyTorch from PyPI)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124

# Install all project & backend dependencies
pip install -r requirements.txt
```

> **Tip:** If PowerShell blocks `Activate.ps1`, run once:
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`

### 2.2 Frontend Dependencies
```powershell
npm --prefix frontend\my-app install
```

---

## 3. Run the Full Application Locally (Backend + Frontend)

Open **two terminals** at the repository root (`cctv-fire-vision/`):

### Terminal 1 — FastAPI Backend (Port `8000`)
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000 --reload
```
- **Swagger UI / Docs:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/health

### Terminal 2 — React + Vite Frontend (Port `5173`)
```powershell
npm --prefix frontend\my-app run dev -- --port 5173
```
- **Dashboard UI:** http://localhost:5173/

*(The backend loads the detector from `models/best.pt`. If that file is missing it starts in `mock` mode: `/health` then reports mock mode and nothing is detected.)*

### On macOS or Linux

Use the same commands with forward slashes and `.venv/bin/python`:
```bash
DISABLE_CAMERA_PROBE=1 .venv/bin/python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
npm --prefix frontend/my-app run dev -- --host 127.0.0.1 --port 5173
```
`DISABLE_CAMERA_PROBE=1` stops the backend scanning for USB cameras when it starts.

### What you will see in the browser

1. **Public site** (white theme, nine pages, reached from the header): Home, How it works, Solutions, Demo, About, Contact, Privacy, Terms and Login. Home explains the project and has **Watch the demo** and **Log in**. The Contact form sends nothing; it builds a message to copy.
2. **Demo**: five cameras of one station replaying recorded clips; the fire camera shows its stage rising and the phone alerts. The clips are recorded, not live.
3. **Login**: this is a placeholder. `admin@gmail.com` with password `admin` signs in as admin and can do everything. Any other Gmail address with any password signs in as a user, who can watch cameras, view incidents and add devices, but does not see Settings, Diagnostics, Export, Scan USB, Reset alert gate, Disconnect or Stop all. This only hides controls in the page; the backend has no login.
4. **After login**: a "Connect your first camera" dialog asks for the camera (a USB index such as `0`, an RTSP or phone URL, or a video file path) and four questions: where the camera is, indoors or outdoors, whether flame or smoke is part of normal work there, and how sensitive detection should be. The answers set how long the system watches and when it first alarms. The places are grouped by fire risk (cooking areas, homes, outdoor areas, storage, server and chemical rooms, offices and schools). After connecting, the camera spends its first 20 seconds learning its surroundings (the card shows "Learning"): a still wall, lamp or reflection it mistakes for smoke is remembered and ignored, while fire and moving or growing smoke still alarm. An admin can restart this with the **Learn surroundings again** button (graduation-cap icon) on the camera card. "Skip for now" closes the dialog without connecting.
5. **+ Add device** (sidebar): the same dialog, for more cameras. "Scan USB cameras (default settings)" adds cameras without asking the questions, using the balanced settings.

Each camera card shows "Stage N/3" and the settings name. A camera whose place treats flame or smoke as routine shows Stage 1 but only raises the red banner and siren once the fire has grown to Stage 2.

---

## 4. Run CLI Tools & Verification

### 4.1 Validate Config & Pipeline Entrypoint
```powershell
.\.venv\Scripts\python.exe run_eval.py --config shared/configs/config.yaml --dry-run
```

### 4.2 Run Standalone Video / Real-Time Camera Detection

- **Video File (`.mp4`):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/detect_video.py --source path\to\video.mp4 --model models/best.pt --save-video outputs\demo.mp4
  ```

- **Laptop Webcam (`--source 0`, press `q` to quit):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/detect_video.py --source 0 --model models/best.pt --show
  ```

- **IP CCTV Camera (RTSP Stream):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/detect_video.py --source "rtsp://user:pass@<camera-ip>:554/stream1" --model models/best.pt --show
  ```

- **Android Mobile Phone Camera:**
  Android phones connect over USB as `WPD` (MTP storage) by default rather than a UVC camera. To stream your phone camera into `detect_video.py`:
  1. **USB Webcam (Iriun Webcam / DroidCam):** Install the app on your phone + Windows client so it registers as camera index `1`:
     ```powershell
     .\.venv\Scripts\python.exe scripts/detect_video.py --source 1 --model models/best.pt --show
     ```
  2. **Direct HTTP Stream (IP Webcam app — no PC driver required):** Start the server on your phone and pass its stream URL:
     ```powershell
     .\.venv\Scripts\python.exe scripts/detect_video.py --source "http://<phone-ip>:8080/video" --model models/best.pt --show
     ```

### 4.3 Run Automated Tests
```powershell
# Backend, decision gate, severity stages, place settings, API and evaluation tests (49 tests on 13 Dec 2026)
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript & production build check
npm --prefix frontend\my-app run build
```

`npm --prefix frontend\my-app run lint` currently reports 1 error (`react-hooks/purity` in `App.tsx`), which was there before the staged-alert work.

### 4.4 Regenerate the Demo Timeline

The demo's alert stages come from `frontend/my-app/public/demo/timeline.json`, the real output of the detector, gate and stage tracker on the fire clip:
```powershell
.\.venv\Scripts\python.exe scripts/make_demo_timeline.py --video path\to\fire8.avi --place other --max-seconds 16
```
Run it again whenever the model or the settings change, or the demo will show stale stages.

---

## 5. Run with Docker

Make sure **Docker Desktop** is running first.

### GPU Container (`Dockerfile` + `docker-compose.yml`)
```powershell
# Build image
docker build --pull=false -t cctv-fire-vision:phase1 .

# Start backend service with GPU + mounted ./shared, ./models, ./data, ./outputs
# Put your trained weights at models/best.pt first, or the API runs in mock mode.
docker compose up

# Run tests inside container
docker run --rm cctv-fire-vision:phase1 pytest -v
```

### CPU-Only Container (`Dockerfile.cpu`)
```powershell
docker build -f Dockerfile.cpu -t cctv-fire-vision:cpu .
docker run --rm cctv-fire-vision:cpu pytest -v

# Run the API with your trained weights
docker run --rm -p 8000:8000 -v ${PWD}/models:/app/models:ro cctv-fire-vision:cpu uvicorn backend.api.app:app --host 0.0.0.0 --port 8000
```

---

## 6. Quick Troubleshooting

- **`git push` says `no upstream branch`:** Run `git push -u origin <your-branch>` once.
- **Large `torch` download times out with `pip`:** Use `uv pip install` (`uv pip install --python .\.venv\Scripts\python.exe torch torchvision --index-url https://download.pytorch.org/whl/cu124`).
- **Docker `x509: certificate signed by unknown authority` on `docker build`:** Pull the base image first (`docker pull pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime`), then build with `docker build --pull=false -t cctv-fire-vision:phase1 .`.
