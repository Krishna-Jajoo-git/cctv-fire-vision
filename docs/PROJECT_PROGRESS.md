# Project Progress: what is done, what is left

**As of 16 December 2026.** One-page roll-up for the project *A Spatiotemporal Attention-Based Deep Learning Framework for Early Fire and Smoke Detection with False Alarm Reduction in Video Surveillance*. Details live in the linked docs; this page only summarises and keeps the running tally.

Percentages are **our own rough estimates** (the other docs deliberately use status words because completion has not been measured). Treat them as a planning aid, not a measurement.

---

## Checkpoint: 16 December 2026 (B200 work closed)

**Decision: no B200 jobs today.** Nothing of ours is running on the server. All model results below are final for now, and the weights are published as release `model-v2`.

**Final results**

| Test | Old model | New model |
|---|---|---|
| D-Fire test set (4,302 held-out images), mAP50 | 0.772 | **0.826** |
| 80 video clips, `balanced/normal` recall | 0.77 | **0.92** |
| 80 video clips, median delay on the 11 clips both detect | 18.5 s | **8.7 s** |
| 5.12 h of normal CCTV (UCF-Crime), `balanced/normal` false alarms per hour | 34.2 | **3.1** |
| Speed, one 8-frame window on the B200 (target under 80 ms) | n/a | **8.7 ms** |

**Findings to report honestly:** the learned motion-feature classifier and scene learning each gave no measurable gain on current data; false alarms on normal footage are about 3 per hour at the default setting, concentrated in one mall-camera clip (15 of 16); delay and onset figures rest on estimated onsets; FASDD is training data, so it is not a test set.

**Plan (decided 16 December): Mac now, B200 tomorrow.** Today only light work that needs no heavy computation on the Mac; all heavy jobs wait for the B200 session tomorrow. Nothing of ours is running on the B200 or the Mac, and the local backend and frontend are stopped.

### A. Mac, light work (today)

| # | Task | Notes |
|---|---|---|
| 1 | Commit and push the uncommitted work as one commit | 20 changed files; waiting for the user's go-ahead |
| 2 | Hand-check onset times | Only the 23 clips with an event that starts after the first frame matter for delay figures |
| 3 | User-drawn ignore zones (backend and frontend) | Direct fix for intermittent look-alikes like the mall clip; unit tests, no GPU |
| 4 | Continuous scene learning (code only) | Do not tune on the mall clip; validate tomorrow on other footage |
| 5 | Write and dry-run tomorrow's B200 scripts on tiny data | Spatial attention block, full-hour replay, export and speed script |
| 6 | Report writing, slides, final doc polish | Use PROJECT_PROGRESS.md as the base; `TECHNICAL_GUIDE.md` update for new files |
| 7 | Product polish that is not compute-heavy | Per-camera settings, real sign-in, publishable demo clip |
| 8 | Pexels or Pixabay key (user) and small downloads | Detection on small sets is fine on the Mac CPU (about 0.1 s per frame) |

### B. B200, heavy work (tomorrow), in order

| # | Task | Rough time |
|---|---|---|
| 0 | Check the shared GPU is free (it showed another user's job at 58 GB, 90% on 16 Dec), copy the current `backend/`, `model/`, `scripts/` and `shared/` to a scratch folder on the server | 10 minutes |
| 1 | Full 60-minute scene-learning replay on the mall clip (and any continuous-learning version from A4) | 8 to 10 minutes |
| 2 | Run the new hard negatives (Pexels, UCF-train, Pyro-SDIS) through the model and test false alarms on them | 15 to 30 minutes |
| 3 | Hard-negative training round (`train_hardneg.py`), only if step 2 finds enough hard negatives | 1 to 1.5 hours |
| 4 | Re-verify any new model on the 80 video clips, the D-Fire test set and the 5.1 h normal footage (`run_ucf_normal_eval.sh`) | about 15 minutes |
| 5 | Spatial attention block, training and ablation (decide first; optional) | a few hours (estimate) |
| 6 | ONNX/TensorRT export and speed benchmark (`bench_speed.py` exists) | under 1 hour |

Rules for tomorrow: leave nothing running at the end of the session, copy the results back to the Mac and update the docs before closing, and never train or tune on the 30 UCF test clips or the 80 evaluation clips.

---

## 1. At a glance

| Area | Done | Left | Rough completion |
| :--- | :--- | :--- | :-: |
| Detector (YOLO11s) training and checks | Retrained on D-Fire + FASDD, 42 of 42 epochs; beats the old model on 80 video clips; installed as `models/best.pt` | Nothing for the detector itself; the D-Fire test is done (mAP50 0.772 to 0.826) | ~90% |
| Live alert logic | Persistence gate, static-glare filter, 3-stage alerts, per-place presets, scene learning | Validate every preset and the stage rule on matching footage; fix PROBLEMS #1 and #5 | ~70% built, ~25% validated |
| Backend, dashboard, website | FastAPI service, dashboard, 9-page site, 5-camera demo, setup dialog | Real login, per-camera settings, phone alert tried against a real phone service (local webhook test passed 16 Dec), lint error, publishable demo clip | ~75% |
| Spatial attention, ConvLSTM, optical flow | Code shells only (stubs) | Attention block, ConvLSTM (motion-feature classifier tried, no gain), optical flow | ~10% |
| Evaluation | Video test on 80 public clips, D-Fire and FASDD tests (old model), speed (17.5 ms/frame on B200) | Fog, rain, night, per-place, look-alike, real normal footage, exact onset times | ~45% |
| Data | D-Fire, FASDD, MIVIA, plus 5.1 h of UCF-Crime normal CCTV (evaluation only) | Hard negatives (steam, cooking, glare), Indian footage | ~45% |
| Deployment | Docker files exist | ONNX/TensorRT export (stub), hardening against camera and webhook failures | ~15% |

**Overall: roughly half done (about 55%).** The working prototype is mostly complete. The research part the title promises (spatial attention plus temporal learning) is the largest piece still missing.

---

## 2. What we have done

### Detector
- YOLO11s trained on D-Fire (21,527 images), then **fine-tuned on D-Fire + FASDD_CV (90,223 training images)** for 42 epochs on the B200.
- Validation mAP50 on a fixed 4,000-image mix: 0.718 (epoch 1), 0.788 (21), 0.795 (28), **0.811 (42)**; smoke 0.861, fire 0.762. Inference 3.4 ms per image.
- New weights are `models/best.pt`; the old D-Fire-only model is kept as `models/best_dfire_only.pt`. Final weights and results are backed up in `b200-backup-2026-12-14/final-2026-12-16/` (outside the repo).

### Video evaluation (80 unique clips: 53 positive, 27 negative, 18.6 min)

| Preset | Recall old / new | False alarms per hour old / new | Missed old / new |
| :--- | :-: | :-: | :-: |
| balanced/normal | 0.77 / **0.92** | 3.2 / **0.0** | 12 / **4** |
| balanced/high | 0.81 / **0.94** | 19.3 / **0.0** | 10 / **3** |
| outdoor/normal | 0.64 / **0.81** | 0.0 / 0.0 | 19 / **10** |

New model is better on all 18 preset variants; precision is 1.00 on all. Only 18.6 minutes of normal footage there, so see the larger test below.

**False alarms on 5.12 hours of normal CCTV (UCF-Crime, 16 Dec):** `balanced/normal` old 34.2 per hour, new **3.1** (95% range 1.8 to 5.1); `tolerant/normal` 11.1 to **0.6**; `outdoor/normal` 5.5 to **0.2**. 15 of the 16 new-model false alarms come from one mall-camera clip. This replaces the earlier "0 false alarms" claim, which came from too little footage.

### Live system (in the repo, uncommitted)
- `PersistenceGate` (N-of-M with hysteresis and cooldown), `SmokeMotionCheck` (static glare), `SeverityTracker` (up to 3 stages, one phone alert per step), `location_profile` (four questions set window, thresholds, stage), `scene_baseline` (20 s learning).
- FastAPI backend, React dashboard, 9 public pages, 5-camera demo, setup dialog. 72 tests passed on 13 December.
- Tools: `scripts/eval_presets.py`, `eval_videos.py`, `train_detector.py`, onset labels for 53 clips (`data/labels/mivia_onsets.csv`, estimated).

### Decisions made
- **FASDD is not used for testing** (16 Dec): the new model trains on it, so a FASDD test is no longer cross-dataset. Final tests: the 80 video clips and the D-Fire test set.
- Splits use each dataset's own predefined split; video splits are by whole video.
- Stages (max 3) replace six output classes; detection can never be switched off by a setting.

---

## 3. What is left, in order

1. ~~**D-Fire test set**~~ **Done 16 Dec:** mAP50 0.772 to 0.826, smoke 0.833 to 0.866, fire 0.711 to 0.787 (4,302 held-out images). No regression from adding FASDD.
2. ~~**More real normal footage**~~ **Partly done 16 Dec:** 5.1 h of normal CCTV downloaded and tested (about 3 false alarms per hour at the default setting). Still missing: hard negatives (steam, cooking, glare; needs a free Pexels or Pixabay API key) and hand-marked onsets.
3. **Validate presets and the stage rule** on matching clips (parking exhaust, bonfire, cooking, welding). Scene learning tried on the mall clip 16 Dec: learned 0 spots and changed nothing, because the false detections are intermittent (see TODO.md); continuous learning or user-drawn ignore zones are the next ideas.
4. **Motion-feature classifier: tried, no gain (16 Dec).** Built and cross-validated; the persistence gate already does the separating, so it is not wired in. Report it as an ablation result and revisit with hard negatives. ConvLSTM only after a few hundred labelled clips.
5. **Spatial attention block** and wiring the temporal model into the live pipeline; optical flow.
6. ~~**Fix known problems**~~ **Done 16 Dec:** PROBLEMS.md #1 (fixed thresholds are now the default) and #5 (sustain floor added); lint was already clean.
7. **Product hardening**: real sign-in, per-camera settings, phone alert tested end to end, publishable demo clip, ONNX/TensorRT export.
8. **Condition tests**: fog, rain, low light, look-alikes.
9. **Git**: nothing is committed yet; one single commit and PR are planned (see `AGENTS.md` section 1.1).

Queued for later: Pexels or Pixabay hard-negative footage (steam, cooking, glare) once the user creates a free API key. Speed measured 16 Dec: 8.7 ms per 8-frame window on the B200 (target under 80 ms). Hard-negative detector round deferred: the UCF-Crime training clips hold only 31 false-positive frames, so it waits for the Pexels footage. Optional later: FIRESENSE was checked and adds nothing new.

---

## 4. Where each detail is already written

| Question | Doc |
| :--- | :--- |
| Objective-by-objective status | [AIM_FULFILLMENT_STATUS.md](AIM_FULFILLMENT_STATUS.md) |
| What actually runs, tests, component table | [PROJECT_CONDITION.md](PROJECT_CONDITION.md) |
| Task list, retraining log, resume steps, all measured numbers | [TODO.md](TODO.md) |
| Known bugs | [PROBLEMS.md](PROBLEMS.md) |
| File-by-file reference | [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) |
| Vision, project rules, roadmap, target design, research sources | [DESIGN_AND_RESEARCH.md](DESIGN_AND_RESEARCH.md) |
| Older docs and history | [archive/](archive/) |

Update this page when a step in section 3 is finished.

---

## 5. Model release

The retrained weights are published as GitHub release **`model-v2`** (D-Fire + FASDD; the earlier D-Fire-only model is `model-v1`). Team members download `best.pt` from the release page and save it as `models/best.pt`; weights are not in git.

---

## 6. Glossary of the measures used

| Term | Meaning |
| :--- | :--- |
| Precision | Of everything flagged, the share that was really fire or smoke. Low means many false alarms. |
| Recall | Of all real fire or smoke, the share found. Low means missed fires. |
| mAP50 | Main detector score: precision and recall combined over all confidence levels, counting a box as right when it overlaps the real one by at least 50% (IoU 0.5). |
| mAP50-95 | The same score averaged over stricter overlaps (0.5 to 0.95); rewards exact box placement, so it is lower. |
| False alarms per hour | Wrong alerts per hour of normal footage, with a 95% range. |
| Time to detection | Seconds from when the event first appears to the first alert (needs onset times). |
| Missed events | Real events that never raised an alert. |
| N-of-M rule (3 of 5) | An alert needs 3 detections in the last 5 frames, so one odd frame never raises an alarm. |
| Confidence threshold | Minimum score for a detection to count. Higher means fewer false alarms but more misses. |
| Stage (1 to 3) | Alert level that steps up while the detection keeps growing. |
