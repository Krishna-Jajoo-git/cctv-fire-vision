# 15-Day Solo Execution Plan (MVP scope)

Assumption: ~7–9 focused hours/day, one beginner with AI guidance, B200 for training, deployment
demo on a normal PC. This plan is deliberately cut down from the full spec — see "Not in this plan".

## Goal at the end of Day 15

A working demo that:

1. Takes a video file (or webcam/RTSP) and outputs alerts with a snapshot.
2. Uses YOLO11s (fire/smoke) + a temporal head with attention + a 3-of-5 persistence gate.
3. Reports precision, recall, F1, FPR, mAP@50, mAP@50:95, TTD, FAH/hour, FPS, ms/window, peak VRAM.
4. Shows a minimal dashboard: live snapshot, active alerts, acknowledge, mark-false-alarm.
5. Has a short demo video and a report with results tables.

## In scope vs out of scope

| In (must) | Out (defer or drop) |
|---|---|
| YOLO11s 2-class training (public labeled data + your clips for testing) | TensorRT engine build |
| Spatial attention + ConvLSTM + temporal attention | Cloud deployment, multi-camera fleet |
| 3-of-5 gate + optical-flow consistency (basic) | Full auth/user roles |
| mAP, TTD, FAH, FPS, VRAM evaluation | Full React dashboard |
| Event JSON + snapshot/clip + Streamlit dashboard | 3-seed ablation matrix (do 1 seed + 1 comparison) |
| Demo video + report | Per-condition slices if data doesn't have them |

If time runs out, drop in this order: optical flow → dashboard polish → clip saving → second seed.

## Definitions (the words that confused you)

- **Box / "how big is the smoke"**: in YOLO labels, smoke is a rectangle
  `(x_center, y_center, width, height)`, all normalized 0–1. At 640×640, a 0.02 width = 13 px.
  "Early smoke" = small boxes. There is no physical unit (no grams, no ppm) — it is pixels.
- **Confidence**: a number 0–1 from the model. The alert threshold (e.g. 0.5) is chosen by you from
  validation data, not learned as "prone to fire".
- **TTD**: seconds between real smoke start and the first alert. The real start comes from your
  physical detector reading / hand annotation, not from the model.
- **FAH**: false alarms per hour of video with no fire.
- **Generalization**: no model works on "every camera". You get close with: diverse training
  cameras, fog/rain/light augmentation, resolution-normalized input, per-camera ROI, and reporting
  results on at least 3 camera types. Claim "robust across the tested cameras", not "universal".

## Day-by-day

| Day | Work | Done when |
|---|---|---|
| 1 | B200 environment (NGC PyTorch container), verify GPU; download a labeled public set (D-Fire subset); create `data/` layout | `torch.cuda.is_available()` true, dataset on disk |
| 2 | Frame extractor (OpenCV, 2–3 FPS) + video-level split + 8-frame window builder; extract your own room clips | 1 command turns a video into windows + a split JSON |
| 3 | Train YOLO11s 2-class on the B200; evaluate mAP@50 / mAP@50:95 | First real mAP number + confusion matrix |
| 4 | Print real P3/P4 shapes via hooks; build fusion + spatial attention + shape tests | Feature tensor has the configured shape; test passes |
| 5 | Cache or stream features; train ConvLSTM + temporal attention on one small set | Overfit 8 frames → loss near 0 (proves the head works) |
| 6 | Wire spatial → temporal; tune thresholds on validation videos | Precision/recall/F1/FPR reported |
| 7 | Optical flow: mean upward velocity + box area growth on candidate ROIs | Physics check runs on a clip, returns consistent/inconsistent |
| 8 | 3-of-5 gate end-to-end; TTD + FAH on held-out videos | One command outputs an event list |
| 9 | Profiler: ms/window, FPS, peak VRAM; event writer (JSON + snapshot + clip) | Numbers in a CSV; event folder per alert |
| 10 | Streamlit dashboard MVP: latest snapshot, active alerts, acknowledge, false-alarm button | Browser shows an alert in real time |
| 11 | Test on your own surveillance videos; reduce false alarms (ROI, thresholds); record demo | Demo video recorded |
| 12 | Ablation: spatial only vs +temporal vs +attention (1 seed, same split) | One comparison table |
| 13 | Report: method, datasets, metrics, limitations | Draft PDF |
| 14 | Buffer: bugs, dirty data, failed runs | All commands work from a clean shell |
| 15 | Final demo + submission | Packaged |

## Data plan (this is the schedule risk)

- **Do not label 10k frames in 15 days.** Train YOLO on a public labeled fire/smoke dataset
  (D-Fire / FASDD) and use your own clips for testing, demo and TTD/FAH.
- Hand-label only a **small test set**: ~100–200 frames across 10–20 clips.
- Use the **physical detector reading** as the onset timestamp for TTD on your clips.
- If your scraped clips are unlabeled, they are demo/negative material, not training labels.

## Hardware plan

- **B200**: training only. Treat it as temporary — save weights to disk/Git LFS or external storage
  every session. B200 = Blackwell, needs a recent PyTorch + CUDA 12.8 build; the easiest path is an
  NGC PyTorch container, not `pip install` on the host.
- **Control-center PC** (normal GPU or even CPU for a demo): runs inference + dashboard.
- **Raspberry Pi**: can run a small YOLO at a few FPS with NCNN/ONNX, but not this full pipeline.
  Use the Pi or ESP32 only as the **siren/relay/actuator controller**, not the detector.
- **ESP32**: cannot run YOLO. It can receive an MQTT "siren on" command.

## What to confirm before Day 1

1. Are your scraped clips labeled, or only video clips?
2. Is the B200 access stable for all 15 days, or a short session?
3. What exactly is the "detector's reading" — smoke sensor alarm with timestamps?
4. Do you have a second PC for the demo (no B200 at the control center)?
