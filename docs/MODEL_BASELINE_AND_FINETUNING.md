# Model Baseline, Multi-Camera Locations, and Fine-Tuning Plan

**Purpose:** Record the current detector baseline so future model versions can be compared fairly, define how camera locations appear in a multi-camera dashboard, and list the next fine-tuning steps.

## 1. Current checkpoint baseline

### Artifact and training record

| Field | Recorded value |
|---|---|
| Checkpoint | `models/best.pt` |
| SHA-256 | `19c14729a8230742242b36332656017c0f1717a2f61d2328246a35f22197d6e3` |
| File size | 19,156,634 bytes |
| Model family | Ultralytics YOLO11s, object detection |
| Classes in checkpoint | `0: smoke`, `1: fire` |
| Training initialization | Pretrained `yolo11s.pt`, then fine-tuned |
| Training data path in checkpoint | `/home/labuser-AI-12/data/raw/d-fire/data.yaml` (D-Fire) |
| Completed epochs in embedded history | 50 |
| Training image size / batch | 640 / 32 |
| Checkpoint metadata date | 2026-12-07 09:47 UTC |
| Baseline inspected and recorded | **2026-12-09 15:08 IST (09:38 UTC)** |

The checkpoint includes an embedded 50-epoch validation history. Its `epoch` field is stripped (`-1`), so the precise epoch used to save the final weights cannot be confirmed from this artifact alone. Each metric below is the maximum entry for that metric in the saved training history; they occurred in different epochs and are not one combined checkpoint result. These are training-run validation values, not an independent test-set result.

### Recorded validation metrics

| Metric | Best logged value | Epoch | Final logged value (epoch 50) |
|---|---:|---:|---:|
| Precision (aggregate) | 79.32% | 49 | 78.76% |
| Recall (aggregate) | 71.92% | 42 | 71.36% |
| mAP@50 (aggregate) | 78.25% | 44 | 77.59% |
| mAP@50:95 (aggregate) | 46.16% | 43 | 45.70% |

**Interpretation:** this is a useful general-purpose starting detector, not yet evidence of precision on the intended building cameras. No per-class metrics, held-out camera results, false alarms per camera-hour, event-level detection delay, or target-hardware latency report was found locally. The local `data/` folders contain placeholders only, so the D-Fire validation run cannot currently be reproduced from this checkout.

### Baseline issues to resolve before the next run

1. **Class ID order differs:** this checkpoint has `0: smoke, 1: fire`; `shared/configs/config.yaml` currently says `0: fire, 1: smoke`. The CLI checks class names, but training labels, exported metadata, evaluation, and any code using numeric IDs must agree. Update one canonical class map before training again.
2. **No application-camera test set:** the checkpoint was trained on D-Fire, not clips from the intended rooms and viewpoints.
3. **No standalone evaluation artifact:** `outputs/eval_summary.json` and a held-out test report are absent. `run_eval.py` is currently a configuration dry-run/scaffold.
4. **Two different sampling rates:** the CLI defaults to 3 FPS while the YAML config says 2 FPS. Record the actual rate for every latency comparison.
5. **Current gate adds delay:** the CLI uses a 3-of-5 persistence gate. At 3 samples/second, three positive samples can span about 0.67 seconds when consecutive, or as much as 1.33 seconds across a five-sample window, before other processing time. A clear, unexpected flame should have a separately tested fast path; do not wait for visible growth. Keep certified alarm signals independent of the AI pipeline.

## 2. Multi-camera location model

“Location” means the physical area shown on the dashboard—not a separate model for every room. One building may have many rooms, and a room may have several cameras. Use one shared detector across cameras by default, then keep room and camera metadata and camera-specific settings with each stream.

### Location hierarchy

```text
Site
└── Building
    └── Floor / zone
        └── Room / area
            ├── Camera A (one view and camera profile)
            ├── Camera B (another view and camera profile)
            └── Camera C (another view and camera profile)
```

Every camera needs a stable `camera_id` and its own stream/gate state. Store a location record such as:

```json
{
  "site_id": "site_01",
  "building_id": "building_a",
  "floor": "2",
  "room_id": "kitchen_2f",
  "room_name": "Kitchen",
  "camera_id": "cam_014",
  "camera_name": "Kitchen north view",
  "stream_id": "cam_014",
  "profile_id": "kitchen_standard",
  "roi_zones": [],
  "expected_sources": ["cooking"],
  "small_fire_sensitivity": "high"
}
```

Do not store camera passwords in dashboard-visible metadata. Keep credentials in a protected secret store or environment configuration.

### Dashboard and alert behavior

- Show one camera tile per `camera_id`; group or filter tiles by site, building, floor, and room.
- Let a room contain multiple camera tiles. Give each tile a clear angle/name so an operator can tell which view raised the alert.
- Every alert should include **building, floor/zone, room, camera name/ID, time, event type, confidence, snapshot, and clip**.
- Example: **“Likely smoke — Building A, Floor 2, Kitchen, Camera cam_014 (north view), 15:08:25 IST.”**
- Keep stream histories and decision windows isolated per camera. Never merge frames or persistence history from different cameras.
- If two cameras see the same event, retain both camera observations and link them to a shared event only as a later correlation feature. Do not use cross-camera matching to delay a camera’s urgent alert.
- If a camera is offline, blocked, or too dark, show a camera-coverage fault for its location rather than implying the room is clear.

The current backend already isolates the decision gate by `stream_id`, but its alert schema returns only `stream_id` and timestamp. It needs a camera/location registry and the alert response needs location fields before the dashboard can identify the room. The frontend currently uses mock data.

### Camera profile versus model

Use a per-camera profile for view-specific information: expected flame sources, regions of interest, lighting, airflow, nearby combustibles, and small-fire sensitivity. Do **not** train an entirely separate detector for every camera as the default. First train one shared model on representative scenes across rooms, then check per-camera results. Fine-tune or specialize further only when held-out evaluation shows a consistent camera-specific gap and enough labeled examples exist.

## 3. Fine-tune for the actual application

### A. Define coverage and collect data

1. Create the camera registry above, including every camera, room, floor, and building.
2. For each view, record normal scenes across day/night and different lighting. Include relevant hard negatives such as cooking steam/smoke, incense, cigarette smoke, glare, reflections, headlights, dust, and outdoor haze.
3. Add positive fire/smoke clips from permitted, labeled sources. Do not create a fire or smoke event for data collection.
4. Keep a manifest that records source video, date collected, camera/room, scenario, labels, and whether it is train, validation, or test.
5. Split by whole video, event, and preferably camera/room. Keep a final held-out set from cameras or sessions never used to train or tune thresholds.

### B. Label the detector data

- Keep detector classes as visible `fire` and visible `smoke`, with a single consistent class-ID map.
- Draw boxes around all visible flame and smoke that fit the project’s labeling policy, including small/distant examples.
- For frames with no visible fire or smoke, use empty YOLO label files. Keep those hard-negative frames for false-positive evaluation.
- Do not label actual cooking/incense smoke as “not smoke” in the detector dataset. Teach source/context distinctions in the separate verifier or camera profile; the smoke detector should still learn that visible smoke is smoke.
- Review a sample of labels from each camera before training, especially small objects and smoke boundaries.

### C. Train the detector baseline again

Fine-tune from the current checkpoint, and compare against a run initialized from the standard YOLO11s pretrained weights if compute allows. Use the same train/validation/test split for every model. A starting command, after creating a valid dataset YAML, is:

```bash
yolo detect train \
  model=models/best.pt \
  data=data/application/data.yaml \
  epochs=50 imgsz=640 batch=32 \
  project=runs/application name=yolo11s_camera_v1
```

This is only a starting configuration. Choose batch size for the training GPU, watch validation metrics for overfitting, and do not choose a model solely because it ran more epochs. If distant flames/smoke are missed, test higher input resolution or carefully defined crops/tiles and measure the added latency.

### D. Add the image verifier as a second model

After the detector baseline is measured, train a small crop classifier (for example, MobileNetV3-Small) on candidate regions and nearby context. Possible verifier labels include `likely_fire`, `cooking_or_steam`, `incense`, `cigarette_smoke`, `lighting_artifact`, and `uncertain`, with classes adjusted to the actual site. Use only labeled training data to fit it; use validation data to tune confidence thresholds.

Run the verifier on uncertain detections or candidate crops rather than every full frame. A clear unexpected flame should take a fast alert path; do not wait for the flame to grow. Treat verifier output as evidence, not proof, and never let it override a certified fire alarm. Evaluate the one-model and detector-plus-verifier systems on the same held-out clips; keep the verifier only if it lowers nuisance alerts without unacceptable missed events or latency.

## 4. Comparison record for every model version

Use a new row for each immutable checkpoint and keep the final test set unchanged. Do not overwrite old results. Record metrics with a timestamp and artifact hash so future results can be compared directly.

| Recorded at (timezone) | Version / checkpoint | SHA-256 | Dataset / split ID | Epochs | Precision | Recall | F1 | mAP@50 | mAP@50:95 | FAH per camera-hour | TTD / alert latency | FPS / hardware | Notes |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 2026-12-09 15:08 IST | `models/best.pt` (D-Fire training validation history, peak logged mAP@50:95) | `19c14729a8230742242b36332656017c0f1717a2f61d2328246a35f22197d6e3` | D-Fire; exact split unavailable locally | 50 | 78.44% | 70.89% | Not recorded | 78.09%* | 46.16%* | Not measured | Not measured | Not measured | Aggregate history at epoch 43; not a target-camera test |

\* The best logged mAP@50 value (78.25%) occurred at epoch 44, while the table’s precision/recall/mAP@50:95 values are from epoch 43. Do not interpret the row as if every metric came from one epoch. The final epoch 50 values were P 78.76%, R 71.36%, mAP@50 77.59%, and mAP@50:95 45.70%.

For the next evaluation, report both model-level image metrics and system-level event metrics, broken down by fire/smoke class, camera, room, lighting, object size, and nuisance scenario:

- Precision, recall, F1, mAP@50, and mAP@50:95.
- Missed dangerous events and small/distant fire recall.
- False alert events per camera-hour, with confidence interval where possible.
- Time to detection from the first visible labeled evidence, and end-to-end notification latency.
- Throughput / processed FPS, device, image resolution, and peak memory.
- Verifier confusion matrix and uncertain-case frequency, if the second model is added.

Keep the model confidence threshold and event-alert policy fixed when comparing versions, or record each policy change as a separate system version. Report both per-camera results and the total; a good building-wide average can hide a camera with poor coverage.

## 5. Current next steps, in order

1. Fix and document the class ID mapping (`fire`, `smoke`) across dataset, checkpoint use, config, and evaluation.
2. Add the camera/location registry and include its fields in alerts and dashboard cards.
3. Prepare application-specific training, validation, and held-out test manifests by video/event/camera.
4. Run and save the current checkpoint’s evaluation on a labeled held-out set to create the first comparable baseline. The checkpoint’s embedded D-Fire metrics are not a replacement for this.
5. Fine-tune YOLO11s on the application data; compare it against the current checkpoint and, if practical, a pretrained YOLO11s baseline.
6. Review errors per camera. Add the small verifier only if the errors are mainly confusing-source false positives and its measured latency fits the target.
7. Measure event false alarms and delay end-to-end, tune camera profiles and thresholds, and test outages/blocked views.
8. Keep certified, correctly installed fire alarms active. The camera AI is an additional layer and must not delay or replace them.
