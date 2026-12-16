# Known Problems — `cctv-fire-vision`

**Status as of 13 Dec 2026.** Each item was re-checked against the current code. "Fixed" means the code now does the right thing; it does not mean the effect has been measured on real footage.

## Original nine problems

| # | Problem | Status now | What the code does |
| :-: | :--- | :--- | :--- |
| 1 | Auto thresholds (`decision_gate.auto_threshold: true`) can delay a faint, growing fire, because scores below the threshold are fed into the noise baseline and raise the threshold | **Fixed (16 Dec)** | The baseline still takes every non-hit frame (`persistence_gate.py`, `_ambient_*`). In a simulated slow smoke build-up the first alert came at 51 s against 31 s with fixed thresholds. A camera connected with onboarding answers replaces the window and the two thresholds from its place profile, but `gate_overrides()` leaves `auto_threshold` as configured, so the adjustment still applies on top. Set it to `false` or fix the baseline. | **Fix:** `decision_gate.auto_threshold` is now `false` in `config.yaml`, matching every evaluation (fixed thresholds gave 4 false alarms per hour against 24 with auto). The code path is unchanged, so setting it back to `true` restores the old behaviour.
| 2 | Optical flow and the ConvLSTM are not in the live pipeline | **Open** | `physics_consistent=True` is still passed unconditionally by `camera_worker.py` and `stream_manager.py`. `OpticalFlowAnalyzer` is a stub; the ConvLSTM is an untrained shell. |
| 3 | Class order in the config was swapped against the model | **Fixed** | `data.classes` is now `0: smoke`, `1: fire`, the order of `models/best.pt`. |
| 4 | `POST /api/v1/infer/window` ignored the frames and returned made-up boxes | **Partly fixed** | The made-up boxes and motion values are gone, and the docstring says plainly that no model runs there and `frames_b64` is ignored. It still does not run the detector on submitted frames. |
| 5 | The hysteresis offset can lower the sustain threshold to about 0.25 | **Fixed (16 Dec)** | `max(0.0, base - offset)`: there is no floor above zero. | **Fix:** new `sustain_floor` (0.30) keeps an active alert from being held below that score; test added in `tests/test_gate.py`.
| 6 | The metrics endpoint reported zeros when nothing had been measured | **Fixed** | It returns nothing when `eval_summary.json` does not exist. (A live-latency fallback was not added.) |
| 7 | The in-memory alert list grew without limit | **Fixed** | It is cut to the last 500 alerts. |
| 8 | `scripts/detect_video.py` ignored the config thresholds | **Fixed** | It reads `--config` (`shared/configs/config.yaml`). |
| 9 | Static light reflections can raise a false smoke alert | **Partly addressed** | `SmokeMotionCheck` (static-glare filter) is built into each live camera worker and into the evaluation (`--no-smoke-motion` turns it off). Its effect on false alarms has **not been measured on real video yet**; that rerun is waiting for the B200. |

## New in this round

| Problem | Where | Detail |
| :--- | :--- | :--- |
| Stages come from box size, which is a heuristic | `backend/decision/severity.py` | A growing box is not proof of a growing fire (the camera can zoom, a person can walk in front of it). There is no labelled data for stage, so the stage rule is untested against real growth. Do not quote it in accuracy claims. |
| Per-place presets are guesses | `location_profiles` in `shared/configs/config.yaml` | Window, thresholds, growth factor and notify stage per place come from reasoning, not measurement. They need matching footage and negatives for each place type. |
| Waiting for growth can miss a real fire | `fire_notify_stage` / `smoke_notify_stage` = 2 | Where flame or smoke is routine, the first phone alert is held until the detection has grown. A real fire that stays small is shown on the dashboard but does not alarm. This is the trade-off the user asked for; it is the first thing to test. |
| Settings are global and open | `PATCH /api/v1/config`, Settings tab | Changing thresholds or the webhook changes every camera at once, and anyone who can reach the API can do it. The per-camera profile is not editable after connection. |
| Webhook failures are silent | `_dispatch_alarm_webhook` | A failed phone notification is not retried or logged. The path from a stage rise to the webhook has not been tested end to end. |
| Demo login and roles are not security | `Login.tsx`, `App.tsx` | `admin@gmail.com` / `admin` is admin; any other Gmail address and password is a user. The password is in the browser code, and roles only hide controls in the page. The backend has no login, so anyone who can reach the API can change settings or disconnect cameras directly. |
| Demo clip licence and fit | `frontend/my-app/public/demo/` | The fire clip is from MIVIA (licence unconfirmed) and has a third-party watermark. CAM-04 and CAM-05 are cropped later segments of the same two lab recordings as CAM-01 and CAM-02, not other rooms. |
| Scene learning is unvalidated | `backend/decision/scene_baseline.py` | It was tested with a stand-in detector, on a clean clip and on a fire clip, not on real footage of a wall mistaken for smoke. Smoke that sits still in view for the whole learning time (for example a fire already burning when the camera connects) could be learned as background; fire detections never are. |
| Docker not rebuilt | `Dockerfile`, `docker-compose.yml` | The model is mounted from `models/` but the container has not been built or run. |

## Detail on problem 9 (kept for the design reasoning)

A single RGB frame cannot tell soft specular glare from diffuse grey smoke. Fixes to avoid, because they cost recall on faint, early smoke (which scores about 0.32 to 0.45): blindly raising the smoke threshold, and demanding strong upward optical flow on every frame. Safer options: a two-tier check where borderline smoke must show some change inside the box, suppression of an identical box that repeats with no pixel change, and glare hard negatives in training.

## Data and evaluation findings (14 December)

Found while scoring every place preset on the B200 server. Re-checkable with `scripts/eval_presets.py`.

- **The KJ video set adds no new footage.** All 14 `KJ_fire_*` clips are copies of `mivia_fire_01` to `14`, and all 17 `KJ_lookalike_*` clips are copies of `mivia_fire_15` to `31`. The source is in the `source_group` column of `labels_KJ.csv`. The same footage is labelled `smoke` (15 clips) and `normal` (2 clips) in `labels_mivia.csv`, but `lookalike` in the KJ file. Most of the 17 clips show real smoke (a mountain plume, a smoke wisp, smoke by a dumpster), so the apparent 49 false alarms per hour came from wrong labels, not from the detector. Judged by eye from one frame per clip.
- **Counting the KJ set twice inflated the positives.** On the 80 unique clips (53 positives: 25 fire, 28 smoke; 27 negatives, 18.6 minutes) the balanced preset gives recall 0.77 and 1 false alarm. The detector's real weak point is missed events: recall stays near 0.80 to 0.82 whatever the preset, and the strict presets (`tolerant`, `outdoor`) miss 18 to 23 of 53.
- **Too little negative footage.** 18.6 minutes with no alarms only rules out rates above about 10 per hour. Presets cannot be tuned for false alarms until there is far more normal footage.
- **The detector generalises poorly to new smoke.** `best.pt` scores mAP50 0.77 on the D-Fire test set (smoke 0.83, fire 0.71) but 0.60 on the FASDD test set (smoke 0.46, fire 0.74).
- **FASDD uses the opposite class order** (0 fire, 1 smoke) to D-Fire and this project (0 smoke, 1 fire). Swap the ids before merging. Ultralytics resolves symlinked image folders back to the original folder and reads its labels, so use hard links (`cp -al`) for the images, not symlinks.
