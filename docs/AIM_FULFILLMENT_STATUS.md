# Project Aim & Challenge Fulfillment Status — `cctv-fire-vision`

**Framework:** PyTorch 2.x + Ultralytics YOLO11s + FastAPI + React/Vite  
**Purpose:** Honest, code-verified progress tracker mapping your exact **5 Objectives** and **3 Challenges** to what is currently implemented, tested, and running.

---

## 1. Objectives Fulfillment Matrix

| # | Objective | Status | Completion | What Works Today | Remaining Gap |
| :-: | :--- | :--- | :---: | :--- | :--- |
| **1** | **Develop a deep learning-based framework for detecting fire and smoke in surveillance videos.** | **Fulfilled (Live)** | ~90% | Trained `yolo11s_fire_smoke.pt` (`mAP@50: 0.772` on D-Fire) running live in FastAPI (`CameraWorker`), CLI (`scripts/detect_video.py`), and 4-tab Stitch React UI (`USB`, `RTSP`, `IP Webcam`, `MP4`). | Add `UCF-Crime` / glare hard negatives for fewer reflections. |
| **2** | **Integrate spatial attention and temporal feature extraction to improve detection accuracy.** | **Partial** | ~45% | YOLO11s (`C2PSA` spatial attention) is live; `TemporalConvLSTM` (2-layer 64ch) and `SlidingWindowDataset` (`T=8`) are implemented and unit-tested. | `SpatialDetector` (`P3`/`P4` hooks) is a stub; `convlstm_64ch.pt` is not trained or wired into `CameraWorker` yet. |
| **3** | **Develop a temporal verification mechanism to reduce false-positive fire and smoke alarms.** | **Substantially Fulfilled** | ~70% | `PersistenceGate` (`3-of-5` FIFO window, cooldown, hysteresis, 4-state enum) is live in `CameraWorker` and `detect_video.py`, eliminating single-frame spikes. | `OpticalFlowAnalyzer` is not wired (`physics_consistent=True` hardcoded), so stationary light reflections can still pass `3-of-5` ([PROBLEMS.md](PROBLEMS.md) #2, #9). |
| **4** | **Evaluate model performance under different environmental conditions (fog, rain, low illumination, complex backgrounds).** | **Harness Ready** | ~35% | `model/eval/metrics.py` (`Precision`, `Recall`, `F1`, `TTD`, `FAH` + 95% Poisson CI) and `run_eval.py` exist (`17/17` pytest passing). | Run full per-condition evaluation slices (fog, rain, night, complex backgrounds) on MIVIA, UCF-Crime, and FIgLib. |
| **5** | **Optimize the proposed framework for real-time video inference.** | **Achieved (GPU)** | ~80% | Live `CameraWorker` + `yolo11s_fire_smoke.pt` runs at **`~24 ms/frame`** on RTX 4050 Laptop GPU (well under `< 80 ms` target). | Implement Phase 2 ONNX FP16 / TensorRT export in `model/deploy/export.py`. |

---

## 2. Challenges Fulfillment Status

| Challenge | Target Goal | Current Status | What Is Working vs. Missing |
| :--- | :--- | :--- | :--- |
| **Early detection** | Identify fire and smoke at an early stage rather than waiting for large visible flames. | **Partial (~55%)** | `yolo11s_fire_smoke.pt` detects smoke (`Smoke mAP@50: 0.834` on D-Fire) and `P3` stride-8 is configured in `config.yaml`; however `auto_threshold` has a faint-fire inflation bug ([PROBLEMS.md](PROBLEMS.md) #1) and `TemporalConvLSTM` (`convlstm_64ch.pt`) is not wired yet. |
| **False alarm reduction** | Distinguish actual smoke and fire from clouds, fog, dust, steam, sunlight, and visually similar objects. | **Partial (~50%)** | `3-of-5` `PersistenceGate` blocks transient 1–2 frame spikes; however static light reflections / glare still trigger false `SMOKE` alerts because `OpticalFlowAnalyzer` + two-tier temporal ROI check are not wired yet ([PROBLEMS.md](PROBLEMS.md) #9). |
| **Temporal consistency** | Verify detections across consecutive video frames rather than making decisions based on individual images. | **Substantially Fulfilled (~75%)** | `PersistenceGate` enforces `3-of-5` consecutive window confirmation with hysteresis & cooldown per camera (`stream_id`), verified on `police_car_fire_ccvt.mp4` and `videoplayback (4).mp4`. |

---

## 3. Recommended Next Priority (Highest Impact)
1. **Fix [PROBLEMS.md](PROBLEMS.md) #1 & #9** (`auto_threshold` math + two-tier temporal ROI check in `CameraWorker` / `OpticalFlowAnalyzer`) so faint early smoke is caught **and** static light reflections are rejected.
2. **Train & wire `TemporalConvLSTM`** (`outputs/weights/convlstm_64ch.pt` + `P3`/`P4` hooks) to complete Objective #2.
3. **Run per-condition evaluation** (fog, rain, night, complex backgrounds) to complete Objective #4.
