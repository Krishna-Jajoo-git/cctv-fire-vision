# True Project Condition — `cctv-fire-vision`

**Snapshot date:** 2026-12-16 (test and build results in section 2 are from 13 December and have not been rerun)
**Repository state:** `main` plus uncommitted work (staged alerts, per-place settings, website). Nothing from this round is committed or pushed.
**Purpose:** What actually runs today, what is a stub, what is broken, and what is missing.

---

## 1. Executive reality check

`cctv-fire-vision` is a **working real-time YOLO11s prototype with a persistence gate, a static-glare filter, severity stages, per-place settings and a website**. It is **not** the full spatiotemporal ConvLSTM + optical-flow system in the original plan.

What works end to end today:

- **Detection.** `models/best.pt` (YOLO11s, fine-tuned on D-Fire + FASDD, swapped in on 16 December; class 0 = smoke, class 1 = fire) runs on USB, RTSP, phone and video-file sources through `CameraWorker`.
- **Confirmation.** `PersistenceGate` (N-of-M window with hysteresis and cooldown, one per camera) and `SmokeMotionCheck` (drops smoke that never moves).
- **Stages.** `SeverityTracker` gives Stage 1 on confirmation and one stage up each time the detection stays clearly bigger, to a maximum of 3. Each step up creates an alert event for the phone webhook.
- **Per-place settings.** The camera onboarding answers (place, indoors/outdoors, routine flame or smoke, sensitivity) are turned into the window, thresholds, growth factor and first-alarm stage by `backend/decision/location_profile.py`. Detection can never be switched off by an answer.
- **Website.** Homepage, five-camera demo of recorded clips, demo login, dashboard, and an "Add device" (+) dialog that asks the questions before connecting.

What does **not** run yet:

- The ConvLSTM temporal head (untrained shell, not called by anything live).
- Optical-flow motion checks (`OpticalFlowAnalyzer` is a stub; `physics_consistent=True` is passed unconditionally).
- A spatial attention block, ONNX/TensorRT export, calibration.

---

## 2. Verified build and test health

Observed on 2026-12-13 on macOS (CPU):

| Check | Command | Result | Caveat |
| :--- | :--- | :--- | :--- |
| Config validation | `.venv/bin/python run_eval.py --config shared/configs/config.yaml --dry-run` | Passed (`seed=42`) | Checks the config only; it does not evaluate anything. |
| Tests | `.venv/bin/python -m pytest -q` | **73 passed** (rerun 16 Dec) | Includes 21 for severity, profiles and place groups, 13 for scene learning, 7 for the worker with learning, and an API test that connects a video with onboarding answers. |
| Frontend build | `npm run build` in `frontend/my-app` | Passed | `tsc -b` and Vite. |
| Frontend lint | `npm run lint` | **Clean** (16 Dec) | The earlier `react-hooks/purity` error is gone. |
| Browser check | Chrome, manual | Homepage, Demo, Login, first-run setup dialog and one connected camera worked | One fire clip connected as an outdoor parking camera reached Stage 1 and did not raise the dashboard alarm, as designed for that place. Not checked: a second stage in the live dashboard, console errors, the phone webhook. |

---

## 3. Component matrix

| Component | File(s) | Condition | Notes |
| :--- | :--- | :--- | :--- |
| Detector (live) | `backend/api/camera_worker.py`, `models/best.pt` | **Working** | Mean inference about 71 ms per frame on this CPU in the dashboard; 17.5 ms on the B200. |
| Spatial detector wrapper | `model/detectors/spatial_detector.py` | Stub | P3/P4 feature taps not implemented. |
| Temporal ConvLSTM | `model/temporal/temporal_convlstm.py` | Coded, untrained, unused | |
| Optical flow | `model/physics/optical_flow.py` | Stub | |
| Frame extractor | `model/data/frame_extractor.py` | Stub | |
| Sliding window | `model/data/sliding_window.py` | Implemented, unused live | |
| Persistence gate | `backend/decision/persistence_gate.py` | **Working**, with open issues | Auto-threshold can delay faint fires; hysteresis has no floor ([PROBLEMS.md](PROBLEMS.md) #1 and #5 (fixed 16 Dec)). |
| Glare filter | `backend/decision/smoke_motion.py` | **Working**; effect unmeasured | Live and in the eval. |
| Location profiles | `backend/decision/location_profile.py` | **Working**; values unvalidated | Tested for clamps (detection never off). |
| Research sources | `docs/DESIGN_AND_RESEARCH.md`, `frontend/my-app/src/places.ts` | **Written; figures unchecked** | Indian fire data by place and camera-market notes, all from search summaries; NCRB Table 1.11 not yet opened. |
| Scene learning | `backend/decision/scene_baseline.py` | **Working**; unvalidated on real wall footage | 20 s learning, then still smoke-like spots are ignored; fire and moving or growing smoke never are. Tested with a stand-in detector and a real fire clip. |
| Severity stages | `backend/decision/severity.py` | **Working**; rule is a heuristic | No labelled growth data. |
| FastAPI backend | `backend/api/` | **Working** | Connect route takes optional onboarding answers; stream info and alerts carry `stage`. Settings endpoint is global and has no login. |
| Dashboard | `frontend/my-app/src/App.tsx`, `SetupDialog.tsx`, `CameraCard.tsx` | **Working** | Banner and siren follow `alarm_due`. |
| Website | `SiteLayout.tsx`, `Home.tsx`, `InfoPages.tsx`, `Demo.tsx`, `Login.tsx`, `Root.tsx` | **Working** | 9 public pages on a white theme. Demo has all 5 slots filled (four lab clips, one watermarked fire clip); login is a placeholder; the contact form sends nothing. |
| Evaluation | `model/eval/video_eval.py`, `scripts/eval_videos.py` | **Working** | Includes the glare filter and a cooldown sweep. The sweep and the glare-filter rerun have not been run on the B200. |
| Export | `model/deploy/export.py` | Stub | |

---

## 4. What has been measured

All from public data, not our cameras (details in [TODO.md](TODO.md)):

- D-Fire test set, `models/best.pt`: smoke recall 0.79, fire recall 0.66.
- MIVIA set 1 (31 videos): fire found in 11 of 14, smoke in 11 to 13 of 15 depending on the rule.
- MIVIA set 2 (14.8 minutes of true negatives): fixed-threshold gate gave 4 false alarms per hour (95% range 0.05 to 23), recall 0.79.

**Added on 14 December (B200):**

- FASDD_CV test set, `models/best.pt`: mAP50 0.600 (smoke 0.464, fire 0.736). D-Fire test set: mAP50 0.772.
- 80 unique video clips (the earlier 114 included 34 duplicate copies), `balanced/normal` preset: recall 0.75, precision 0.98, median time to detection 2.4 s (mean 7.8 s), 13 of 53 events missed. Onset times are estimated (see `data/labels/mivia_onsets.csv`).
- **Retraining finished, 42 of 42 epochs on 16 December** (D-Fire + FASDD, validation mAP50 0.811 on a 4,000-image mix; smoke 0.861, fire 0.762). On the 80 video clips the final weights beat the old model on every preset (`balanced/normal`: recall 0.77 to 0.92, false alarms 3.2 to 0.0 per hour, missed 12 to 4). D-Fire test set (4,302 held-out images): mAP50 0.772 to 0.826 for the new model (smoke 0.833 to 0.866, fire 0.711 to 0.787). `models/best.pt` is now the new epoch-42 model (swapped in on 16 December); the old model is kept as `models/best_dfire_only.pt`. FASDD is not used for testing because the new model trains on it. Details and resume steps are in [TODO.md](TODO.md).

False alarms on 5.12 hours of normal UCF-Crime footage (16 Dec): old model 34.2 per hour, new model 3.1 per hour at `balanced/normal` (15 of 16 from one mall clip).

Not measured: the effect of the glare filter, behaviour in fog, rain or low light, any of the new per-place presets, and the stage rule.

---

## 5. Gap to a usable product

| Milestone | Work |
| :--- | :--- |
| Validate the new strategy | Test each place preset on matching footage and negatives; check the stage rule on clips with labelled growth; test the phone alert end to end. |
| Clean the demo | A fire clip we may publish, real clips for the two empty slots. |
| Stabilise live detection | [PROBLEMS.md](PROBLEMS.md) #1 and #5; measure the glare filter. |
| Finish the spatiotemporal parts | Attention block, ConvLSTM training and wiring, optical flow. |
| Harden | Per-camera settings with a login, real sign-in, camera reconnect, webhook retries, Docker build, ONNX/TensorRT. |
