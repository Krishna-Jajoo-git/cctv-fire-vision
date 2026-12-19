# True Project Condition — `cctv-fire-vision`

**Snapshot date:** 17 December 2026.
**Purpose:** What actually runs today, what only records, what is still empty, and what is missing.

---

## 1. Executive reality check

`cctv-fire-vision` is a **working YOLO11s fire and smoke monitor with time-based confirmation, severity stages, per-place settings and a web console**. Spatial attention and the ConvLSTM from the title were built and tested, but **neither decides any alarm**.

What works end to end:

- **Detection.** `models/best.pt` (YOLO11s, fine-tuned on D-Fire + FASDD; class 0 = smoke, class 1 = fire) on USB, RTSP, phone and video-file sources.
- **Confirmation.** `PersistenceGate` (N-of-M), `SmokeMotionCheck` (drops smoke that never moves) and scene learning.
- **Stages.** `SeverityTracker`, stage 1 to 3, one webhook alert per step.
- **Per-place settings.** Four onboarding answers set the window, thresholds and first-alarm stage.
- **Website.** Public pages, a five-camera demo of recorded clips, a placeholder login and the monitoring console.

Runs but **only records** its opinion next to an alert:

- Optical flow (`model/physics/optical_flow.py`).
- ConvLSTM temporal model (`models/convlstm_64ch.pt`, not published). On independent clips it did worse than a simple 3-of-8 rule.

Tested and **left out**: spatial attention (no gain in the first run or the retune).

**Not built:** real authentication, cloud deployment, per-user phone alerts and calls, ONNX/TensorRT export, uncertainty estimation and calibration.

---

## 2. Verified build and test health

| Check | Command | Result (17 Dec, macOS) | Caveat |
| :--- | :--- | :--- | :--- |
| Config validation | `.venv/bin/python run_eval.py --config shared/configs/config.yaml --dry-run` | Passed | Checks the config only. |
| Tests | `.venv/bin/python -m pytest -q` | **80 passed** | |
| Frontend build and lint | `npm run build`, `npm run lint` in `frontend/my-app` | Passed | |
| Browser check | Chrome, manual | Dashboard, live view, settings and a narrow window looked right with four no-fire clips | An alarm and the incident list have not been viewed in the new design. |

---

## 3. Component matrix

| Component | File(s) | Condition | Notes |
| :--- | :--- | :--- | :--- |
| Detector | `backend/api/camera_worker.py`, `models/best.pt` | **Working** | About 71 ms per frame for one camera on the Mac CPU; four cameras took 0.7 to 1 s. 3.9 ms on the B200. |
| Persistence gate | `backend/decision/persistence_gate.py` | **Working** | |
| Smoke motion check | `backend/decision/smoke_motion.py` | **Working** | Made no difference on 80 clips. |
| Scene learning | `backend/decision/scene_baseline.py` | **Working**; unvalidated on real sites | No gain on intermittent look-alikes. |
| Location profiles | `backend/decision/location_profile.py` | **Working**; values unvalidated | Detection is never switched off. |
| Severity stages | `backend/decision/severity.py` | **Working**; heuristic | No labelled growth data. |
| Optical flow | `model/physics/optical_flow.py` | **Record only** | Thresholds unvalidated. |
| ConvLSTM | `model/temporal/temporal_convlstm.py` | **Record only** | Off if the weights file is missing. |
| Spatial attention | `model/detectors/attention.py` | **Experiment only** | Not in the live model. |
| Alert history | `backend/storage/alert_store.py` | **Working** | |
| API | `backend/api/` | **Working** | No login on any route. |
| Console and website | `frontend/my-app/src/` | **Working** | The contact form sends nothing. |
| Evaluation | `model/eval/`, `scripts/` | **Working** | |
| Spatial detector wrapper | `model/detectors/spatial_detector.py` | Stub | |
| Frame extractor | `model/data/frame_extractor.py` | Stub | |
| Export | `model/deploy/export.py` | Stub | |

---

## 4. What has been measured

All from public data, not our cameras. Full tables are in [AIM_FULFILLMENT_STATUS.md](AIM_FULFILLMENT_STATUS.md).

| Test | Result |
| :--- | :--- |
| D-Fire test set (4,302 images) | mAP50 0.826 (old model 0.772) |
| 80 video clips, `balanced/normal` | recall 0.92, precision 1.00 |
| 5.12 h of normal CCTV (UCF-Crime) | 3.1 false alarms per hour (old model 34.2); 15 of 16 from one mall clip |
| Still images with no fire or smoke | 0.25% raised a detection |
| Simulated rain and darkness (400 images) | recall falls from 0.77 to under 0.50 |
| ConvLSTM on independent clips | worse than a 3-of-8 rule |
| Spatial attention | no gain |

Not measured: real fog, rain or night footage, any per-place preset, the stage rule, our own cameras.

---

## 5. Gap to a usable product

| Milestone | Work |
| :--- | :--- |
| Deploy | Sign-in, a login check on the server, cloud VM, phone alerts tested end to end. |
| Validate | Each place preset and the stage rule on matching footage. |
| Robustness | Real weather and night footage; more normal CCTV. |
| Research | More video for the temporal model; another attention design; calibration. |
| Harden | Per-camera settings, camera reconnect, webhook retries, Docker build, ONNX/TensorRT. |

Known bugs are in [PROBLEMS.md](PROBLEMS.md); parts of it predate this snapshot.
