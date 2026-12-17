# Project Progress: what is done, what is left

**As of 17 December 2026.** One-page roll-up for *A Spatiotemporal Attention-Based Deep Learning Framework for Early Fire and Smoke Detection with False Alarm Reduction in Video Surveillance*. Presentation: 20 December.

Status words are used, not percentages: completion has not been measured.

---

## 1. At a glance

| Area | Status | Done | Left |
| :--- | :--- | :--- | :--- |
| Detector | **Done** | YOLO11s on D-Fire + FASDD; D-Fire test mAP50 0.826; published as `model-v2` | Our own camera footage |
| Alert logic | **Done; presets unvalidated** | Persistence, motion check, scene learning, 3 stages, per-place settings | Validate presets and the stage rule |
| Console and website | **Done** | Dashboard, live wall, incidents, demo, setup dialog | View an alarm in the new design |
| Temporal model and optical flow | **Partly done** | Both run and record; neither decides | More video; validate thresholds |
| Spatial attention | **Tested, no gain** | First run and a short retune | Another design or a longer run |
| Evaluation | **Partly done** | Video, false alarm, ablation, simulated weather, GPU memory | Real weather and night footage |
| Login and deployment | **Not done** | Plan written | Sign-in, server check, VM, phone alerts |

The working system is in place. The main gaps are deployment, and that the attention and temporal parts in the title do not yet improve the result.

---

## 2. Objectives

| # | Objective | Status |
| :-: | :--- | :--- |
| 1 | Detect fire and smoke in video | Done |
| 2 | Spatial attention and temporal features | Partly done |
| 3 | Temporal verification to reduce false alarms | Done |
| 4 | Fog, rain, low light, complex backgrounds | Partly done (simulated only) |
| 5 | Real-time inference | Partly done (fast on a GPU, slow with four cameras on a laptop) |

The revised "Uncertainty-Aware" problem statement is **not** what we are working to; uncertainty estimation and calibration are future scope.

---

## 3. What is left, in order

| When | Task |
| :--- | :--- |
| 18 Dec | Supabase sign-in and a login check on the server; only approved accounts add cameras |
| 18 Dec | AWS VM, copy the model weights, phone notification (call if time allows) |
| 19 Dec | Full rehearsal, fixes, slides |
| 20 Dec | Present; keep the laptop version as a fallback |
| Later | Real-weather data, preset validation, temporal model, attention, location-specific training, payments and per-buyer VMs |

B200 work is finished. Results are backed up in `b200-backup-2026-12-14/` outside the repository.

---

## 4. Where each detail is written

| Question | Doc |
| :--- | :--- |
| Objective status and all measured numbers | [AIM_FULFILLMENT_STATUS.md](AIM_FULFILLMENT_STATUS.md) |
| What actually runs, component table | [PROJECT_CONDITION.md](PROJECT_CONDITION.md) |
| Task list and history | [TODO.md](TODO.md) |
| Known bugs | [PROBLEMS.md](PROBLEMS.md) |
| File-by-file reference | [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) |
| Vision, rules, target design, research sources | [DESIGN_AND_RESEARCH.md](DESIGN_AND_RESEARCH.md) |

Update this page when a task in section 3 is finished.

---

## 5. Model release

Detector weights are GitHub release **`model-v2`** (`model-v1` is the older D-Fire-only model). Save `best.pt` as `models/best.pt`; weights are not in Git. The ConvLSTM weights are not published.

---

## 6. Glossary

| Term | Meaning |
| :--- | :--- |
| Precision | Of everything flagged, the share that was really fire or smoke. |
| Recall | Of all real fire or smoke, the share found. |
| mAP50 | Detector score; a box counts as right when it overlaps the real one by at least 50%. |
| mAP50-95 | The same score averaged over stricter overlaps. |
| False alarms per hour | Wrong alerts per hour of normal footage. |
| N-of-M rule | An alert needs N detections in the last M frames. |
| Stage (1 to 3) | Alert level that steps up while the detection keeps growing. |
