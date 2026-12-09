# Pipelines (how the project is built and run)

A **pipeline** is just an assembly line: each step takes an input, does one job, and passes its
output to the next step. We make 3 pipelines. Each one is a separate set of scripts/commands.

---

## Pipeline A — Training pipeline (offline, on B200)

**Purpose:** teach the model. Run this when you have labeled images. No real-time video here.

```
labeled images + label files
        │
        ▼
[1] Prepare data
    - put images/labels in the right folders
    - split by VIDEO (not by frame) into train / val / test
    - make a small data.yaml (class names: fire, smoke)
        │
        ▼
[2] Train YOLO (spatial model)
    - YOLO looks at each image and the correct rectangle
    - learns to draw fire/smoke boxes
    - OUTPUT: best.pt  (the trained "brain" weights)
        │
        ▼
[3] Train temporal + attention head (later)
    - take short 8-frame clips
    - learn "is this real smoke across frames, or just steam/glare?"
    - OUTPUT: temporal_best.pt
        │
        ▼
[4] Save weights
    - copy best.pt / temporal_best.pt to your Mac or Drive
    - (B200 session may end; never keep the only copy there)
```

**Where it runs:** B200 (fast GPU). You can write code on Mac and run training on B200.
**Input:** D-Fire labeled images (already have rectangles).
**Output:** model weight files (`.pt`).

**How to make it (simple):** one command/script per step.

```bash
# Step 2 example (YOLO training) — run on B200
yolo detect train model=yolo11s.pt data=data/raw/d-fire/data.yaml epochs=50 imgsz=640 batch=32 workers=4 device=0 project=runs name=fire_smoke
```

That one command *is* the YOLO training pipeline (Ultralytics handles the inside steps).

---

## Pipeline B — Real-time detection pipeline (online, on Mac / control-center PC)

**Purpose:** watch live video and raise alerts. Run this after training. No labels needed.

```
live camera / video file / webcam
        │
        ▼
[1] Read frames
    - open RTSP link (real camera) OR video file OR webcam
    - grab 2-3 frames per second (not all 25-30)
        │
        ▼
[2] Make 8-frame windows
    - keep the last 8 frames as one "clip window"
    - also keep a ring buffer so we can save 10s before the alert
        │
        ▼
[3] Spatial detection (YOLO + attention)
    - for each frame: draw boxes, give confidence (0-1)
    - "fire 0.82 at this rectangle"
        │
        ▼
[4] Temporal check (ConvLSTM + attention) + motion check
    - look across the 8 frames: does it persist/grow?
    - optional: optical flow checks upward smoke motion
        │
        ▼
[5] Decision gate (3-of-5 rule)
    - if fire/smoke seen in 3 of the last 5 windows -> CONFIRMED alert
    - if only 1 frame flicker -> ignore (this cuts false alarms)
        │
        ▼
[6] Output / action
    - save event JSON + snapshot + short clip
    - show on dashboard / send notification / trigger siren (MQTT)
```

**Where it runs:** MacBook for demo; control-center PC in real life. Same code, only the video source
changes:
- video file: `"path/to/video.mp4"`
- webcam: `0`
- real CCTV: `"rtsp://user:pass@192.168.1.20:554/stream"`

**Input:** live/unlabeled video + trained `best.pt`.
**Output:** alerts (box + type + confidence + time + snapshot/clip).

**How it works in real time:** it never waits for the whole video. It reads one frame, processes it,
reads the next. Because it samples 2-3 frames/sec and each window is fast (<80 ms), it keeps up with
live video.

---

## Pipeline C — Evaluation pipeline (offline, after training)

**Purpose:** measure if the model is good. This gives the numbers for your report.

```
test videos/images (never used in training) + ground truth
        │
        ▼
[1] Run the model on test data
        │
        ▼
[2] Compare predictions with ground truth
        │
        ▼
[3] Report numbers
    - mAP@50, mAP@50:95        (are the boxes correct?)
    - Precision / Recall / F1  (how many right, how many missed)
    - FPR / FAH per hour        (false alarms on no-fire video)
    - TTD                       (seconds from smoke start -> first alert)
    - FPS / ms per window / VRAM (is it fast enough?)
```

**Where it runs:** Mac or B200.
**Input:** test split + (for TTD) the smoke start time (from detector alarm or hand-marked frame).
**Output:** a results table/CSV for the report.

---

## How to make these pipelines in code (rookie-friendly)

Do **not** build one giant program. Build small scripts that each do one job and save files:

```
scripts/
  01_extract_frames.py      # video -> images
  02_split_dataset.py       # make train/val/test split by video id
  03_train_yolo.sh          # train YOLO (one command)
  04_eval_yolo.py           # mAP/precision/recall
  05_run_realtime.py        # Pipeline B: video in -> alerts out
  06_measure_fah_ttd.py     # Pipeline C on videos
```

Each script reads from a folder/config and writes to a folder. That way:
- if step 3 fails, you don't redo step 1-2;
- you can test one step at a time;
- the B200 runs training, the Mac runs the rest.

The repo already has the building blocks for this:
- `model/data/frame_extractor.py`      -> step 1
- `model/data/sliding_window.py`        -> step 2 of Pipeline B
- `model/detectors/spatial_detector.py` -> YOLO
- `model/temporal/temporal_convlstm.py` -> temporal head
- `backend/decision/persistence_gate.py` -> 3-of-5 rule
- `model/eval/metrics.py`               -> numbers

## Build order (what to do first)

1. Pipeline A step 1-2 only (get a YOLO mAP number).  ← **start here**
2. Pipeline C for mAP.
3. Pipeline B minimal (video file -> boxes on screen).
4. Add temporal + gate to Pipeline B.
5. Pipeline C for TTD/FAH.
6. Dashboard/alerts.

Do not build the dashboard before Pipeline B works on a video file.