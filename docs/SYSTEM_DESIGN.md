# System Design — where processing happens, what goes to the cloud, storage, actuators, dashboard

This answers four practical questions for the project. It assumes the model pipeline already
described in the README (YOLO11s → attention → ConvLSTM → optical flow → N-of-M gate).

---

> **Status (13 Dec 2026).** This is the target design. What exists today is one process on one machine: the FastAPI service reads cameras, runs the detector, gate and stage tracker, keeps the last 500 alerts in memory, and sends a webhook. There is no database, no stored snapshots or clips, no MQTT, and no roles. The model pipeline named below (attention, ConvLSTM, optical flow) is partly planned: the live pipeline is detector, N-of-M gate, glare filter and severity stage.

## 1. Edge vs cloud: process first, then send events

**Rule: never stream continuous video to the cloud. Process at the edge, send events to the cloud.**

Why:

| Reason | Consequence if you stream everything |
|---|---|
| Bandwidth | 1× 1080p H.264 camera ≈ 2–4 Mbps ≈ 1–2 GB/hour ≈ 24–48 GB/day. 10 cameras = 240–480 GB/day. |
| Latency | A fire alert must not wait on WAN round-trips. Local alarm in seconds. |
| Reliability | Internet outage must not disable detection on site. |
| Privacy / cost | CCTV footage usually should not leave the premises; cloud GPU + egress costs scale with video, not events. |
| Storage | You only need to keep the *event* (snapshot + 10–30 s clip), not 24/7 video. |

### Recommended topology

```
CAMERAS (RTSP)                EDGE BOX (on site)                     CLOUD / SERVER
──────────────                ──────────────────                     ──────────────
camera 1 ─┐                   decode @ 2–3 FPS                      API (FastAPI)
camera 2 ─┼──► local network ─► 8-frame sliding window               PostgreSQL
camera N ─┘                   YOLO11s + attention + ConvLSTM         object storage (MinIO/S3)
                              + optical flow + N-of-M gate           dashboard
                                   │                                  retraining jobs
                                   └── Event JSON + snapshot + clip ──►
```

- **Edge box** = a Jetson Orin Nano / small PC with the RTX GPU, or the local server in the same
  building. It runs the model and the alarm logic.
- **Cloud** = storage + dashboard + user management + retraining. It never needs live video.
- During development, one PC plays both roles. Keep them as separate processes/modules so you can
  split them later without rewriting logic.

### When cloud-first would be acceptable

Only if: 1–3 cameras, reliable upload, no privacy constraint, and you accept the bandwidth bill.
Even then, do detection at the edge when possible — it is cheaper and safer.

### What about training?

Training is offline and happens where the GPU is (local RTX, lab server, Colab/Kaggle, or cloud).
Raw videos never need to be on the edge. Training data flow is separate from the live pipeline:

```
raw videos ─► split by video (no leakage) ─► extract frames @2–3 FPS ─► labels (YOLO txt)
           ─► train YOLO11s ─► freeze backbone ─► cache or stream features ─► train attention+ConvLSTM
           ─► evaluate (mAP, TTD, FAH, FPS, VRAM) ─► export ONNX/TensorRT ─► deploy to edge
```

### Ring buffer (important for "early" detection)

Keep the last ~8–16 sampled frames in memory per camera. When the gate fires, you already have the
frames *before* the trigger, so the saved clip contains the emergence, not just the flame.

---

## 2. Outputs: what the model produces and what actuators receive

### 2a. Event record (stored + shown on dashboard)

```json
{
  "event_id": "cam03-20261206T143012Z-7f3a",
  "camera_id": "cam03",
  "site_id": "plant-a",
  "type": "smoke",                  // fire | smoke | uncertain (log-only)
  "stage": 2,                       // 1..3: raised each time the detection grows; a new alert is sent at each step
  "state": "active",               // active | acknowledged | resolved | false_alarm
  "confidence": 0.87,
  "started_at": "2026-12-06T14:30:12Z",
  "ended_at": null,
  "bboxes": [[412, 180, 508, 290]],
  "snapshot_url": "events/cam03/7f3a.jpg",
  "clip_url": "events/cam03/7f3a.mp4",
  "scores": { "spatial": 0.91, "temporal": 0.84, "flow_consistent": true },
  "model_version": "phase1-attn-v1"
}
```

### 2b. Actuator commands

Actuators subscribe over MQTT (or HTTP webhook for simple setups):

```
topic: site/plant-a/actuator/siren-1/cmd
{
  "command": "on",                 // on | off | pulse
  "source_event_id": "cam03-...-7f3a",
  "duration_sec": 30,
  "issued_at": "...",
  "idempotency_key": "7f3a-siren-1"
}
```

Actuator acknowledges on `.../cmd/ack`. Use idempotency keys and a TTL so a retried message cannot
keep a siren on forever.

### 2c. Safety rules (do not skip)

- **Automatic:** siren/strobe, dashboard alarm, push/SMS/email, PA announcement, video wall popup,
  door unlock (optional).
- **Human confirmation required:** fire suppression / sprinklers / gas shutoff. Never auto-discharge
  from a model that can see steam or sunlight. Always show snapshot + clip and require an operator
  ack.
- **Fail-safe local:** if the cloud link drops, the edge box must still alarm locally.
- Every actuator action is logged with the event id and the user who confirmed it (audit trail).

---

## 3. Storage

Two separate stores — do not mix training data with runtime data.

### Runtime (cloud/server)

| What | Where | Retention |
|---|---|---|
| Event snapshot (JPEG, 1 frame) | object storage / local disk | 90 days |
| Event clip (10–30 s MP4, pre-roll + post-roll) | object storage | 30–90 days |
| Event + detection metadata | PostgreSQL (SQLite for the demo) | 1 year |
| Continuous raw video | **not stored** (or 24–72 h ring only, if policy requires) | 24–72 h |
| Model versions + thresholds | DB table `model_versions` | forever |
| Audit log (acks, config changes) | DB table `audit_log` | 1 year |

Minimal schema:

```sql
cameras(id, site_id, name, rtsp_url, location, roi_json, thresholds_json, status, created_at,
        answers_json)   -- onboarding answers: place, environment, routine, sensitivity (the profile is derived from them)

events(id, camera_id, type, stage, state, confidence, started_at, ended_at,
       snapshot_url, clip_url, scores_json, model_version)

detections(id, event_id, ts, class_name, confidence, bbox_json,
           spatial_score, temporal_score, flow_json)

feedback(id, event_id, user_id, label, reason, created_at)   -- true/false alarm from operators
users(id, email, role, password_hash)
audit_log(id, user_id, action, target, detail_json, created_at)
```

`feedback` is the cheapest false-alarm reducer you will ever get: every "false alarm" click becomes a
hard-negative training sample (steam, fog, glare).

### Training data (local / lab)

```
data/raw/        original videos (gitignored)
data/processed/  extracted frames, resized
data/labels/     YOLO .txt labels
data/manifests/  split lists + SHA-256 hashes
```

Sizing: 2 FPS → 7,200 frames/hour. Frames at 640 px JPEG ≈ 50–100 KB → ~0.5 GB/hour. Cache only
projected features (e.g. 64 ch @ 40×40, fp16) if you cache at all; raw P3+P4 for 8 frames is ~20 MB
per window and fills disks fast.

---

## 4. Dashboard — MVP first

Build the MVP; everything else is later. (Streamlit is fastest for a demo; React + FastAPI is the
"real product" path.)

### MVP (must have for the demo)

1. **Live camera grid** — latest snapshot per camera with bounding boxes; 1 frame/second is enough
   for the demo (WebRTC/HLS only if you truly need smooth video).
2. **Active alerts** — snapshot, type, camera, time, confidence. Buttons: **Acknowledge**,
   **Mark false alarm** (with reason: steam/fog/glare/dust/other).
3. **Event history** — filter by date, camera, type, state; open event detail.
4. **Event detail** — clip playback, detection timeline, spatial/temporal/flow scores, gate history.
5. **Camera management** — add/edit RTSP URL, name, location. **Built (add only):** the "Add device" dialog asks the place questions before connecting and stores them as the camera's profile; editing a connected camera's answers is not built.
6. **ROI / zone drawing** — draw polygon(s) per camera to ignore sky, clouds, roads. This is the
   single highest-impact setting for false-alarm reduction.
7. **Settings** — per-camera thresholds, alert channels (email/webhook/MQTT), retention days.

### Later

- Site map with camera pins and alert markers
- Roles: admin / operator / viewer
- Analytics: TTD, FAH/hour, precision/recall, per-condition breakdown (fog/rain/low light)
- Model version rollout and A/B comparison
- Mobile push, SMS, on-call escalation
- Audit log viewer

---

## 5. Build order for this repo

1. **Dataset + YOLO baseline** (everything depends on it): video-level split, frame extractor,
   YOLO 2-class training, mAP@50 / mAP@50:95.
2. **Temporal + attention head**: P3/P4 fusion → spatial attention → ConvLSTM → temporal attention;
   ablation baseline vs +spatial vs +temporal.
3. **Physics + gate**: implement Farnebäck ROI kinematics and wire the N-of-M gate end to end.
4. **Eval harness**: TTD, FAH + Poisson CI, FPS, ms/window, peak VRAM, per-condition slices.
5. **Runtime**: event writer (JSON + snapshot + clip), FastAPI endpoints, WebSocket alerts.
6. **Dashboard**: the MVP list above.
7. **Deployment**: ONNX/TensorRT export, edge service, MQTT actuator bridge.

Do not start with the dashboard. It is the easiest part and proves nothing about the model.
