# Design, rules and research

**As of 16 December 2026.** One reference page that replaces three older docs (originals kept in [archive/](archive/)): `GLOBAL_PARALLEL_DEV_PLAN.md` (rules and roadmap), `SYSTEM_DESIGN.md` (target design) and `RESEARCH_SOURCES.md` (sources). For what is done and left, see [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md); for files and APIs, see [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) and [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md).

Contents: 1 Vision and project rules, 2 Working rules for the code, 3 Roadmap, 4 Target design (not built yet), 5 Research and sources.

---

## 1. Vision and project rules

**One line:** a video goes in; if real fire or smoke appears, the system draws a box around it and raises an alert saying where, what, how sure and when, while ignoring steam, fog, dust, sunlight and glare. The alert steps up a stage each time the fire grows, and how patient the system is depends on the place (questions answered before a camera is connected). It supplements certified fire detectors; it does not replace them.

**Strategy rules (13 December):**
- **Stages, not six classes.** The model says no event, smoke or fire. `SeverityTracker` (after the gate) gives Stage 1 on confirmation and +1 each time the detection stays clearly bigger, up to 3. Each step sends a phone alert. Stage is a box-size heuristic, so keep it out of accuracy claims.
- **Place-specific observation.** Four answers (place, indoors/outdoors, routine flame or smoke, sensitivity) set the window, thresholds and first-alarm stage through `backend/decision/location_profile.py`. All preset values are unvalidated starting points.
- **Detection is never switched off.** Thresholds are clamped (0.35 to 0.70), the window is at least 3 frames, and a growing fire always reaches an alarm.
- **Website.** Nine public pages, five-camera demo, placeholder login (`admin@gmail.com` / `admin`; never use for anything real), setup dialog and "Add device" button.

**Scientific rules to keep in the report:**
- **Early smoke means small boxes.** At 640x640 a normalized width of 0.02 is about 13 px. "Early" is measured in pixels and boxes, not ppm or grams.
- **Time over single frames.** Every alert passes the 3-of-5 `PersistenceGate` and/or `SmokeMotionCheck`.
- **Keep two latencies apart:** compute speed (`inference_latency_ms`, target under 80 ms) and emergence-to-alert delay (`ttd_sec`, ground-truth onset to first confirmed alert).
- **False alarms per hour (FAH)** are counted on negative footage only and reported with 95% Poisson intervals. With 18.6 minutes of negatives the interval is wide.
- **Generalization honesty.** Claim "robust across the tested cameras and conditions", never "every camera".
- **Test only on unseen data.** FASDD is training data now, so it is not a test set for the new model (decision of 16 December). Splits use each dataset's own split; video splits are by whole video with no video in two splits.

---

## 2. Working rules for the code

**Who owns what (so edits do not collide):**

| Track | Focus | Paths |
| :--- | :--- | :--- |
| Model and physics | YOLO11s, ConvLSTM, optical flow | `model/detectors/`, `model/temporal/`, `model/physics/` |
| Data and eval | frames, windows, metrics | `model/data/`, `model/eval/`, `data/manifests/`, `run_eval.py` |
| Backend and gate | gate, glare filter, stages, FastAPI | `backend/decision/`, `backend/api/`, `tests/` |
| Frontend | dashboard and website | `frontend/my-app/` |
| Shared (change with care) | config, dependencies, Docker, API contract | `shared/configs/config.yaml`, `shared/contracts/`, `requirements.txt`, `Dockerfile` |

**Consistency rules:**
1. **One config.** Thresholds, window sizes, `smoke_motion`, `severity` and `location_profiles` live only in `shared/configs/config.yaml`, never hard-coded.
2. **One naming scheme.** JSON keys are `snake_case` with unit suffixes (`_sec`, `_ms`, `_per_hour`, `_xyxy`). `AlertState` is defined once in `backend/decision/state.py`. Detector class ids are `{0: smoke, 1: fire}`.
3. **Contract first.** When `schemas.py` or `routes.py` changes, regenerate `shared/contracts/openapi.json` and the frontend types: `npx openapi-typescript shared/contracts/openapi.json -o frontend/my-app/src/types/api.d.ts`.
4. **Git.** No automatic commits or pushes; follow `AGENTS.md` section 1.1 for the fork and PR flow.

**Before merging:**
1. `.venv/bin/python run_eval.py --config shared/configs/config.yaml --dry-run`
2. `.venv/bin/python -m pytest -v`
3. `npm --prefix frontend/my-app run lint` and `npm --prefix frontend/my-app run build` (one known lint error: `react-hooks/purity` in `App.tsx`)
4. Update [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) whenever files are added, renamed or removed.

---

## 3. Roadmap

| Phase | Scope | Status (16 Dec) |
| :--- | :--- | :--- |
| 1 Core live pipeline | detector, `PersistenceGate`, FastAPI streaming, dashboard, glare filter | **Done** |
| 1.5 Stability fixes | [PROBLEMS.md](PROBLEMS.md): #3, #6, #7, #8 fixed; #4 partly; **#1 and #5 open** | Partly done |
| 1.6 Stages, presets, website | `SeverityTracker`, `LocationProfile`, setup dialog, site pages | Built, validation pending |
| 1.7 Detector retrain | D-Fire + FASDD fine-tune, 42 epochs, video test, model swapped in | **Done** (D-Fire test: mAP50 0.772 to 0.826) |
| 2 Spatiotemporal and physics | `SpatialDetector` hooks, attention block, temporal model, optical flow | Planned |
| 3 Multi-condition eval and ablation | fog, rain, low light, per-place; spatial vs +temporal vs +attention | Planned |
| 4 Edge deployment | ONNX FP16 / TensorRT export, real alarm duration (120 s), Docker builds | Future |

Build order that still applies: data and detector baseline, then temporal and attention, then physics and gate, then eval harness, then runtime event writer, then dashboard, then deployment. Do not polish the dashboard before the model work: it is the easiest part and proves nothing about detection.

---

## 4. Target design (not built yet)

Today there is one process on one machine: the API reads cameras, runs detector, gate and stage tracker, keeps the last 500 alerts in memory and sends a webhook. There is no database, stored clip, MQTT or roles. This section is the design to grow into, useful for the report's architecture and future-work chapters.

**Process at the edge, send events to the cloud.** Streaming video to the cloud costs bandwidth (a 1080p camera is about 1 to 2 GB per hour), adds latency to alarms, stops detection during an outage and sends private footage off site. Keep the edge box (a small GPU PC or Jetson) running decode at 2 to 3 FPS, the 8-frame window, the model and the gate. The cloud only stores events, serves the dashboard and handles users and retraining. During development one PC plays both roles; keep them separate modules.

**Training data flow** is separate from live: raw videos, split by video, frames at 2 to 3 FPS, YOLO labels, train YOLO11s, evaluate (mAP, time to detection, FAH, FPS, VRAM), export, deploy. Keep a ring buffer of the last 8 to 16 frames per camera so a saved clip includes the moments before the trigger.

**Event record** (stored and shown on the dashboard):
`event_id`, `camera_id`, `site_id`, `type` (fire/smoke/uncertain), `stage` (1 to 3), `state` (active, acknowledged, resolved, false_alarm), `confidence`, `started_at`, `ended_at`, `bboxes`, `snapshot_url`, `clip_url`, `scores` (spatial, temporal, flow), `model_version`.

**Actuators** (siren, strobe, PA, optional door unlock) would receive idempotent commands over MQTT or webhook with a time limit so a retry cannot keep a siren on. Safety rules:
- Automatic: siren, dashboard alarm, push/SMS/email.
- **Human confirmation required** for sprinklers, suppression or gas shutoff. Never auto-discharge from a model that can mistake steam or sunlight for smoke.
- The edge box must still alarm locally if the cloud link drops.
- Every action is logged with the event id and who confirmed it.

**Storage.** Keep snapshots (90 days), clips of 10 to 30 s (30 to 90 days) and event metadata in a database (SQLite for the demo, PostgreSQL later); do not store continuous video. Tables: `cameras` (with the onboarding answers), `events`, `detections`, `feedback`, `users`, `audit_log`. The `feedback` table is the cheapest false-alarm reducer: every "false alarm" click becomes a hard-negative training sample.

**Dashboard MVP:** live camera grid, active alerts (acknowledge, mark false alarm with a reason), event history and detail (clip, timeline, scores), camera management (add is built; edit is not), **zone drawing to ignore sky, roads and clouds (the single highest-impact false-alarm setting)**, and per-camera settings. Later: site map, roles, analytics (time to detection, FAH, per-condition), model rollout, mobile push, audit viewer.

---

## 5. Research and sources

**Trust note.** Every source below was found through web search and read from the search summary only, so figures must be checked against the original before being quoted outside this project. The full original write-up, with every URL and the US sources used in the first version, is in [archive/RESEARCH_SOURCES.md](archive/RESEARCH_SOURCES.md).

### Fire by place in India (drives `frontend/my-app/src/places.ts`)
- **Homes carry most recorded fires:** 4,028 of 7,566 accidents in 2022 (53%) and 3,585 of 5,971 in 2024 (60%); commercial buildings about 3 to 5%; factories 149 of 5,971 in 2024. Cooking gas and stove accidents were 23.6% of fire deaths in 2024. Sources: NCRB ADSI 2022 Table 1.11 (not yet opened by us), Factly, Dataful.
- **Electrical short circuits** are a leading named cause (about 15% to nearly 21% of fires to 2015, IndiaSpend). Hospital fires are frequent and often short-circuit related (Springer 2023; no central registry per Cureus 2025). Factory and warehouse causes named by the Bureau of Indian Standards: housekeeping, congestion, wiring, self-heating stock.
- **Do not mix years** (2022 and 2024 counts differ), and we do not quote a 2022 death total because the sources conflicted.
- **No Indian figure found for:** outdoor and open fires, schools, deaths by place in 2022, server rooms and chemical stores.

### Cameras in India
No reliable national count exists, and none for private cameras. Government is about 38% of 2025 CCTV revenue and industrial about 29% (Mordor Intelligence); commercial about 28% of video-surveillance spend; about 4.27 lakh police cameras in 2019 (64% in Telangana); over 84,000 Smart Cities cameras by March 2025. Public cameras are documented; private ones (shops, factories, societies, offices) are the bulk and uncounted.

### Where the system fits best (our reasoning, a hypothesis to test)
1. **Factories, warehouses, storage:** many cameras, visible smoke as the fire develops. Needs the sensitive setting and care with dust and steam.
2. **Shops, offices, commercial:** cameras already present, so the extra cost is low; value is out-of-hours cover.
3. **Housing society entrances, lobbies, parking:** homes have most fires, but cameras sit outside the dwelling, so fit is partial.
4. **Electrical, server and plant rooms:** few cameras, but high early-warning value.
5. **Weakest fit: public street cameras:** the fires that matter are indoors, and outdoor look-alikes (dust, exhaust, sun) are the hardest case.

### Papers that back the design (abstracts only)
- Elhanashi et al., *Applied Sciences* 2025, fire detection review: high false-alarm rates in sensor and vision systems, which supports the persistence gate.
- *Fire* 2023, video fire detection with deep learning: handcrafted features fail under changing light, which supports a learned detector.
- University of Pisa review 2025: YOLO and spatiotemporal models, the closest match to this project.
- *Artificial Intelligence Review* 2025, UAV fire management: steam, dust and cooking cause false alarms in sensor-only systems.
- FIgLib/SmokeyNet (arXiv 2112.08598): early wildfire smoke from image sequences. FASDD paper: flame is confused with lights and sun, smoke with clouds and waterfalls.
- An ordinary camera cannot see heat, so claim nothing before smoke or flame is visible; a thermal camera or smoke sensor is a possible extension.

### Datasets and tools (cited from memory; verify before citing)
D-Fire (Venancio et al., low-power fire and smoke detection), MIVIA fire detection dataset (Foggia, Saggese, Vento, IEEE TCSVT 2015; licence unconfirmed), FASDD_CV (CC BY 4.0), Ultralytics YOLO11.

### Research still to do
- Open NCRB ADSI Table 1.11 (2022 to 2024) and copy exact counts by place, including deaths.
- Find an Indian source for outdoor, vehicle and vegetation fires (state fire services, NDMA or NIDM) and a real private-camera count by sector.
- Read the D-Fire and MIVIA papers and confirm licences.
- Collect Indian-scene footage (kitchens, godowns, society CCTV) for testing; none of the current test footage is Indian.
