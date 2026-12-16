# Project Progress: what is done, what is left

**As of 16 December 2026.** One-page roll-up for the project *A Spatiotemporal Attention-Based Deep Learning Framework for Early Fire and Smoke Detection with False Alarm Reduction in Video Surveillance*. Details live in the linked docs; this page only summarises and keeps the running tally.

Percentages are **our own rough estimates** (the other docs deliberately use status words because completion has not been measured). Treat them as a planning aid, not a measurement.

---

## 1. At a glance

| Area | Done | Left | Rough completion |
| :--- | :--- | :--- | :-: |
| Detector (YOLO11s) training and checks | Retrained on D-Fire + FASDD, 42 of 42 epochs; beats the old model on 80 video clips; installed as `models/best.pt` | D-Fire test-set comparison | ~90% |
| Live alert logic | Persistence gate, static-glare filter, 3-stage alerts, per-place presets, scene learning | Validate every preset and the stage rule on matching footage; fix PROBLEMS #1 and #5 | ~70% built, ~25% validated |
| Backend, dashboard, website | FastAPI service, dashboard, 9-page site, 5-camera demo, setup dialog | Real login, per-camera settings, phone alert end to end, lint error, publishable demo clip | ~75% |
| Spatial attention, ConvLSTM, optical flow | Code shells only (stubs) | Everything: attention block, motion-feature classifier or ConvLSTM, optical flow | ~10% |
| Evaluation | Video test on 80 public clips, D-Fire and FASDD tests (old model), speed (17.5 ms/frame on B200) | Fog, rain, night, per-place, look-alike, real normal footage, exact onset times | ~45% |
| Data | D-Fire, FASDD, MIVIA | Our own and Indian footage, hours of real normal footage | ~35% |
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

New model is better on all 18 preset variants; precision is 1.00 on all. Caveat: only 18.6 minutes of normal footage.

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

1. **D-Fire test set**, new against old model (few minutes on the B200). Worth about 5 of 10: a regression check and a clean number for the report.
2. **More real normal footage** (kitchens, offices, steam, vehicles, sunlight; a few hours) with hand-marked onsets. Needed before any "zero false alarms" claim.
3. **Validate presets and the stage rule** on matching clips (parking exhaust, bonfire, cooking, welding); try scene learning on a real wall.
4. **Motion-feature classifier** (persistence, drift, flicker) on the new detections; ConvLSTM only after a few hundred labelled clips.
5. **Spatial attention block** and wiring the temporal model into the live pipeline; optical flow.
6. **Fix known problems**: PROBLEMS.md #1 (auto threshold delays faint fire) and #5 (hysteresis has no floor); lint error in `App.tsx`.
7. **Product hardening**: real sign-in, per-camera settings, phone alert tested end to end, publishable demo clip, ONNX/TensorRT export.
8. **Condition tests**: fog, rain, low light, look-alikes.
9. **Git**: nothing is committed yet; one single commit and PR are planned (see `AGENTS.md` section 1.1).

Optional: second detector round with Pyro-SDIS hard negatives if false alarms return; FIRESENSE video when the server is idle.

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
