# Known Problems & Fault Analysis — `cctv-fire-vision`

**Status:** Pending user verification before applying fixes  
**Scope:** Verified faults in the current codebase affecting detection accuracy, false-alarm rate, and runtime behavior.

---

## 1. Critical — Auto-Thresholding Math Suppresses Emerging Fires
- **Location:** [backend/decision/persistence_gate.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/decision/persistence_gate.py) (`effective_thresholds()`, `_evaluate_frame_hit()`)
- **Root Cause:** `_ambient_fire` and `_ambient_smoke` append scores whenever `not fire_hit and not smoke_hit`, and `effective_thresholds()` computes `min_threshold + avg * 1.5` (up to `0.70`).
- **Impact on Outcome:** If a real fire starts faintly at `0.30` (just below `min_fire_threshold: 0.35`) for several frames, the ambient baseline rises to `0.30` and pushes the active threshold up to **`0.70`**, actively suppressing the growing fire.
- **Proposed Fix:** Only update the ambient noise baseline on low background frames (or use a slow EMA / median), and cap upward adjustment safely so emerging plumes are not penalized.

---

## 2. High — Optical Flow Physics (`OpticalFlowAnalyzer`) & `TemporalConvLSTM` Not Wired Live
- **Location:** [backend/api/camera_worker.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/api/camera_worker.py) (`_process_frame()`), [model/physics/optical_flow.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/model/physics/optical_flow.py), [model/detectors/spatial_detector.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/model/detectors/spatial_detector.py)
- **Root Cause:** `CameraWorker._process_frame()` hardcodes `physics_consistent=True`. `OpticalFlowAnalyzer.compute_buoyancy_prior()` and `SpatialDetector` are still `NotImplementedError` stubs, and `outputs/weights/convlstm_64ch.pt` is not yet trained.
- **Impact on Outcome:** Live detection is **spatial-only** (`YOLO11s` + `3-of-5` gate) without upward-plume motion verification ($\bar{v}_y < 0$), so static orange lights, reflections, or clouds scoring above threshold for 3 frames trigger false alarms.
- **Proposed Fix:** Implement Farnebäck ROI optical flow in `OpticalFlowAnalyzer` and wire it into `CameraWorker` (between `prev_frame` and `curr_frame` for detected boxes).

---

## 3. High — `data.classes` Order Swapped in Config vs. Trained `yolo11s_fire_smoke.pt`
- **Location:** [shared/configs/config.yaml](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/shared/configs/config.yaml) (`data.classes`)
- **Root Cause:** `config.yaml` lists `0: "fire", 1: "smoke"`, whereas `outputs/weights/yolo11s_fire_smoke.pt` was trained with `{0: 'smoke', 1: 'fire'}`.
- **Impact on Outcome:** Live `CameraWorker` and `detect_video.py` read `result.names` dynamically so they are unaffected, but any training/evaluation script reading `data.classes` from `config.yaml` will swap `fire` and `smoke` labels.
- **Proposed Fix:** Update `shared/configs/config.yaml` `data.classes` to `0: "smoke"`, `1: "fire"`.

---

## 4. High — `POST /api/v1/infer/window` Ignores `frames_b64` & Uses Dummy Boxes
- **Location:** [backend/api/stream_manager.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/api/stream_manager.py) (`infer_window()`)
- **Root Cause:** `WindowInferenceRequest` accepts `frames_b64`, but `infer_window()` ignores it, defaults scores to `0.05`, and emits hardcoded `bbox_xyxy` coordinates when `fire_score`/`smoke_score` are passed manually.
- **Impact on Outcome:** Direct API window inference requests do not run `yolo11s_fire_smoke.pt` on submitted image frames.
- **Proposed Fix:** Decode `frames_b64` via OpenCV/NumPy when provided and run `self.yolo_model.predict(...)` + real `bbox_xyxy` extraction.

---

## 5. Medium — Hysteresis Floor Drops Too Low (`0.25`) During Active Alerts
- **Location:** [backend/decision/persistence_gate.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/decision/persistence_gate.py) (`_evaluate_frame_hit()`)
- **Root Cause:** When `auto_threshold` sets `eff_fire = 0.35`, subtracting `hysteresis_delta = 0.10` drops the sustain threshold to **`0.25`**.
- **Impact on Outcome:** Once triggered, an alert can stay active on very weak `0.25` noise.
- **Proposed Fix:** Clamp the hysteresis-adjusted threshold so it never drops below `max(0.30, base_threshold - hysteresis_delta)` (or scale hysteresis proportionally).

---

## 6. Medium — `GET /api/v1/metrics/summary` Hardcodes `0.0` Without `eval_summary.json`
- **Location:** [backend/api/stream_manager.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/api/stream_manager.py) (`get_metrics_summary()`)
- **Root Cause:** When `outputs/eval_summary.json` is missing, `precision`, `recall`, `f1`, and `inference_latency_ms` are hardcoded to `0.0`.
- **Impact on Outcome:** The Model Diagnostics tab shows `0.00` instead of live measured `inference_latency_ms` from active `CameraWorker` instances.
- **Proposed Fix:** Compute live average `inference_latency_ms` from active `self.workers` when `eval_summary.json` is absent.

---

## 7. Medium — Unbounded `StreamManager.alerts` List Growth
- **Location:** [backend/api/stream_manager.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/api/stream_manager.py) (`self.alerts`)
- **Root Cause:** `self.alerts` is an unbounded Python `list` with no cap or eviction.
- **Impact on Outcome:** On long-running 24/7 streams, memory usage and `GET /api/v1/alerts` payload size grow indefinitely.
- **Proposed Fix:** Use `collections.deque(maxlen=500)` (or configurable cap) for in-memory alert history.

---

## 8. Low — `scripts/detect_video.py` Ignores `decision_gate` Settings in `config.yaml`
- **Location:** [scripts/detect_video.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/scripts/detect_video.py) (`main()`)
- **Root Cause:** Instantiates `PersistenceGate()` with hardcoded defaults instead of reading `decision_gate` (`fire_threshold`, `smoke_threshold`, `auto_threshold`, `n_of_m_required`, `n_of_m_window`) from `--config shared/configs/config.yaml`.
- **Impact on Outcome:** CLI runs behave slightly differently from the FastAPI backend if `config.yaml` thresholds are changed.
- **Proposed Fix:** Load `decision_gate` from `--config` in `detect_video.py` (following `AGENTS.md` Single Source of Truth rule).

---

## 9. Critical — Light-Reflecting Objects Trigger False `SMOKE` Alerts (Trade-Off With Faint Smoke Recall)
- **Location:** [backend/api/camera_worker.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/api/camera_worker.py) (`_process_frame()`), [model/physics/optical_flow.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/model/physics/optical_flow.py), [backend/decision/persistence_gate.py](file:///c:/Users/Krishna/Desktop/NVIDIA/cctv-fire-vision/backend/decision/persistence_gate.py)
- **Root Cause:** On a single RGB frame, soft specular glare/reflections (on desks, windows, metallic surfaces) look visually similar to diffuse gray/white smoke to `yolo11s_fire_smoke.pt`. Because `physics_consistent=True` is hardcoded and `TemporalConvLSTM` (`convlstm_64ch.pt`) is not wired yet, a **stationary** reflection persisting for `1.5s` (`3-of-5` windows) triggers a false `SMOKE` alert.
- **Fixes to AVOID (Break Faint/Early Smoke Recall):**
  - **Do NOT** blindly raise `smoke_threshold` / `min_smoke_threshold` (e.g., to `0.55+`) — faint, early-stage ("less smoky") plumes typically score `0.32–0.45` and would be missed.
  - **Do NOT** require strong upward optical flow ($\bar{v}_y \ll 0$) on every frame — early or distant faint smoke has very weak vertical pixel velocity and would be rejected.
- **Safe, Non-Regressing Solutions:**
  1. **Two-Tier Temporal Change Check for Borderline Smoke (`0.35–0.54`):**
     - High-confidence smoke (`>= 0.55`) triggers directly through `PersistenceGate`.
     - Faint smoke (`0.35–0.54`) only requires **subtle temporal variation** inside the ROI (`mean(|ROI_t - ROI_{t-1}|) > static_noise_floor` or bbox area growth $d(\text{Area})/dt > 0$). Static light reflections have near-zero frame-to-frame change and route to `AlertState.UNCERTAIN` (log-only), while even faint drifting smoke passes.
  2. **Static-Box Suppression:**
     - If the exact same `(x1, y1, x2, y2)` bounding box repeats at `0.35–0.48` with zero pixel change or area growth for `> 10` consecutive windows, treat it as stationary glare (`UNCERTAIN`) rather than an emerging plume.
  3. **Model-Level Separation (Member 2 Training):**
     - Wire `TemporalConvLSTM` (`convlstm_64ch.pt`) over 8-frame sequences and include glare/reflection hard negatives in `YOLO11s` fine-tuning so faint drifting smoke vs. static reflections are separated directly in feature space.

