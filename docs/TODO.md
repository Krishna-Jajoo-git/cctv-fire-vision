# Fire and smoke detection: to-do list

As of 16 Dec 2026. One-page summary of done and left: [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md).

The trained detector and basic alert logic exist, but spatial attention, temporal learning and evaluation are still to be built. This list covers the first version of the problem statement: *A Spatiotemporal Attention-Based Deep Learning Framework for Early Fire and Smoke Detection with False Alarm Reduction in Video Surveillance*.

Uncertainty estimation and calibration belong to the revised version, so they are left out. The dashboard and website were added in the new strategy below (13 December).

## STATUS ON 17 DECEMBER (read this first)

- **Spatial attention (B200):** three-scale layer, 10-epoch fine-tune, with and without. D-Fire test mAP50 0.821 with, 0.820 without (mAP50-95 0.496 and 0.495). The learned strength stayed near 0.02, so a short retune followed (attention at 50x learning rate, 5 epochs, a quarter of the data): mAP50 0.810 with, 0.812 without. Still no gain. Live model unchanged.
- **ConvLSTM (B200):** trained on KMU, FURG and UCF-Crime train clips. On 29 held-out videos (435 windows) macro F1 0.985 against 0.882 for a 3-of-8 rule. **Do not quote that score:** scored the same day on the independent evaluation clips (79 of 80; one too short), it did worse than the rule. Clips flagged when any window says fire or smoke: fire 20/25 (rule 24/25), smoke 21/28 (rule 27/28), normal clips falsely flagged 8/26 (rule 3/26). It names smoke as fire in many smoke clips. Keep it count-only. Do not tune on these clips. Results: `b200-backup-2026-12-14/final-2026-12-17/temporal/eval80.json` (outside the repo). Weights: `models/convlstm_64ch.pt` (not in git).
- **Optical flow:** implemented; thresholds unvalidated.
- **Live app:** optical flow and ConvLSTM run count-only (`temporal_model.shadow`, `physics.optical_flow.enabled`). Alerts are kept in `outputs/alert_events.jsonl`.
- **Tests of 17 December (done, small, can be improved):** simulated fog, rain and darkness, false positive rate, GPU memory and false-alarm checks on and off. Tables and future scope are in [AIM_FULFILLMENT_STATUS.md](AIM_FULFILLMENT_STATUS.md).
- **Next:** deployment (Supabase, AWS), login on the backend, phone alerts. Later: a full-length attention retune or another design, and more video for the temporal model.

## STATUS ON 16 DECEMBER, AND HOW TO RESUME

**Checkpoint (16 December): nothing of ours is running on the B200 or the Mac.** Plan: light work on the Mac today, heavy jobs (full-hour scene replay, hard-negative round, attention block, re-verification, export) on the B200 tomorrow. The split, order and time estimates are in [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) under "Checkpoint".

**Nothing is committed or pushed.** The user asked to hold everything and make one single commit later (see AGENTS.md section 1.1; Krishna's squash merges are what cause the ahead/behind mismatch, so ask for a merge commit).

### Detector retraining on the B200 (FINISHED: 42 of 42 epochs on 16 December)

**Progress log (validation on the fixed 4,000-image mix; not comparable with test-set numbers)**

| Date | Event | mAP50 | P | R | mAP50-95 |
|---|---|---|---|---|---|
| 14 Dec | Epoch 21, stopped cleanly (B200 not available) | 0.788 | 0.785 | 0.705 | 0.503 |
| 16 Dec | Resumed from `last.pt`, ran epoch 22, stopped cleanly for the interim video test | 0.789 | 0.788 | 0.705 | 0.505 |
| 16 Dec | Resumed again (log `~/data/logs/full3.log`); epoch 28 reached | 0.795 | 0.787 | 0.713 | 0.511 |
| 16 Dec | **Epoch 42, training complete** (the last 20 epochs took 1.13 hours; mosaic off from epoch 33) | **0.811** | 0.801 | 0.736 | 0.531 |

Final per class on the validation mix: smoke P 0.859, R 0.783, mAP50 0.861, mAP50-95 0.619; fire P 0.745, R 0.686, mAP50 0.762, mAP50-95 0.443. Inference 3.4 ms per image (YOLO11s, 9.4 M parameters). Final weights: `~/runs/b200/full/weights/best_epoch42.pt` and `last_epoch42.pt` (19.2 MB each, optimizer stripped), copied to the Mac backup in `b200-backup-2026-12-14/final-2026-12-16/`.

Training is finished; no more epochs are needed. The resume steps below only apply if a further run is started.

Epoch-22 weights are kept on the server as `~/runs/b200/full/weights/best_epoch22.pt` and `last_epoch22.pt`.

- Run: fine-tune `models/best.pt` (YOLO11s, D-Fire) on **D-Fire train (14,122 images) + FASDD_CV train (76,101 images)**, classes 0 smoke, 1 fire. 42 epochs, batch 64, 640 px, 3 data workers (16 GB RAM server), validation on a fixed 4,000-image subset (2,000 from each source).
- Stopped cleanly after epoch 21 because the B200 was not available for longer. The server-side checkpoint is `~/runs/b200/full/weights/last.pt` (epoch index 20, optimizer state saved, 56.9 MB).
- Validation curve (4,000-image mix, not comparable with the test-set numbers below): epoch 1 mAP50 0.718, epoch 7 0.749, epoch 14 0.779, epoch 21 **0.788** (P 0.785, R 0.705, mAP50-95 0.503). Gains are flattening; the last 10 epochs switch off mosaic augmentation and usually add a little.
- Speed was 3.6 min per epoch, but the server is shared and one epoch took 9.7 min. Plan for 21 more epochs: 80 minutes to 2.5 hours.
- **Backup on this Mac:** `/Users/meetagrawal/Documents/NVIDIA /b200-backup-2026-12-14/` (outside the repo) holds `last_epoch21.pt`, `best_epoch21.pt`, `results.csv`, `args.yaml`, the merged dataset yaml, the validation image list, the training and stop scripts, the 80-clip detections of the OLD model, and the onset labels.

**To resume again if the run is stopped (on the B200, over SSH):**
1. Check nothing of ours is running: `ps -u labuser-AI-12 -o pid,cmd | grep train_full`. Check free memory with `free -m` (needs about 8 GB free; use 3 workers, never 8).
2. If `~/runs/b200/full/weights/last.pt` is missing, copy `last_epoch21.pt` from the backup to that path (name it `last.pt`). Also check that the data still exists: `~/data/processed/merged_dfire_fasdd_fastval.yaml`, `~/data/processed/fasdd_cv_yolo` (hard-linked images, swapped labels) and `~/data/raw/d-fire`.
3. `cd ~/cctv-b200 && nohup python3 train_full.py > ~/data/logs/full2.log 2>&1 < /dev/null &`. The script resumes from `last.pt` with the saved settings, so do not change epochs, batch or data. It continues at epoch 22.
4. Progress: `wc -l ~/runs/b200/full/results.csv` (rows minus 1 = epochs done). To stop again after epoch N: `cd ~/cctv-b200 && USER=labuser-AI-12 setsid nohup python3 stop_after.py N > /dev/null 2>&1 < /dev/null &`, then read `~/data/logs/stop_after.log`.

### Final video test: DONE on 16 December (epoch-42 model against the old model)

Same 80 unique clips and presets as the interim test. **The final model wins and has no false alarms on any preset.**

| Preset | Recall old / e22 / **e42** | Precision old / e22 / **e42** | False alarms per hour old / e22 / **e42** | Missed old / e22 / **e42** |
|---|---|---|---|---|
| balanced/normal | 0.77 / 0.89 / **0.92** | 0.98 / 1.00 / **1.00** | 3.2 / 0.0 / **0.0** | 12 / 6 / **4** |
| balanced/high | 0.81 / 0.94 / **0.94** | 0.90 / 0.96 / **1.00** | 19.3 / 9.7 / **0.0** | 10 / 3 / **3** |
| most_sensitive/high | 0.81 / 0.94 / **0.94** | 0.86 / 0.96 / **1.00** | 35.5 / 9.7 / **0.0** | 10 / 3 / **3** |
| tolerant/normal | 0.66 / 0.79 / **0.83** | 1.00 / 1.00 / **1.00** | 0.0 / 0.0 / **0.0** | 18 / 11 / **9** |
| outdoor/normal | 0.64 / 0.75 / **0.81** | 1.00 / 1.00 / **1.00** | 0.0 / 0.0 / **0.0** | 19 / 13 / **10** |

Caution: 27 normal clips (about 18.6 minutes) is too little normal footage to claim "zero false alarms" in general; more real normal footage is still needed. Server file: `~/cctv-b200/outputs/new_epoch42_eval.json`.

### D-Fire test set: DONE on 16 December (4,302 images, held out from both models)

| | Precision | Recall | mAP50 | mAP50-95 | Smoke AP50 | Fire AP50 |
|---|---|---|---|---|---|---|
| Old (D-Fire only) | 0.770 | 0.726 | 0.772 | 0.448 | 0.833 | 0.711 |
| **New (epoch 42)** | **0.812** | **0.759** | **0.826** | **0.501** | **0.866** | **0.787** |

The new model is better on every number, including fire (the weaker class): fire recall 0.659 to 0.713, fire AP50 0.711 to 0.787. So adding FASDD did not hurt D-Fire; it helped. The old row reproduces the documented figures exactly, so the comparison is sound. Script: `val_dfire_both.py` on the server (`~/cctv-b200`), log `~/data/logs/val_dfire_both.log`.

### Normal-footage test, 16 December: 5.12 hours of real surveillance video (UCF-Crime normal clips)

Source: the 120 normal videos of UCF-Crime from a public Hugging Face mirror (`shahadalll/UCF-crime-binary`; 119 readable, 5.12 hours). It is research data with no licence label on the mirror: use for evaluation only, never commit or redistribute it. Scripts: `scripts/download_ucf_normal.sh` and `scripts/run_ucf_normal_eval.sh` (run on the B200); data in `~/data/raw/ucf_normal`, results in `~/cctv-b200/outputs/ucf_{old,new}_eval.json`. None of this footage was used in training. This is 16 times more normal footage than the 18.6 minutes used before.

| Preset | Old model false alarms/h (95% range) | New model false alarms/h (95% range) |
|---|---|---|
| balanced/normal | 34.2 (29.3 to 39.6) | **3.1** (1.8 to 5.1) |
| balanced/high | 48.8 (43.0 to 55.3) | **8.6** (6.2 to 11.5) |
| tolerant/normal | 11.1 (8.4 to 14.4) | **0.6** (0.1 to 1.7) |
| outdoor/normal | 5.5 (3.6 to 7.9) | **0.2** (0.0 to 1.1) |

- The new model cuts false alarms about 11 times on balanced/normal. This is the stronger false-alarm result for the report, and it corrects the earlier "0 false alarms" from only 18.6 minutes (the true rate is about 3 per hour at the default setting).
- **Concentrated:** 15 of the 16 new-model false alarms on balanced/normal come from one 60-minute clip (`Normal_Videos_935`, a shopping-mall camera, repeated smoke detections at about 0.69 on what is probably the glossy floor or lit screens). The other 118 clips give 1 alarm in about 4 hours. Raw detections on all this footage: 752 smoke boxes, 28 fire boxes, so false alarms are mostly smoke look-alikes.
- The offline evaluation does not use scene learning (ignores still smoke-like spots after 20 s), so the live system should do better on a static case like this. Not yet measured.
- Gaps: this is ordinary normal footage, not steam, cooking or glare hard negatives; no fire look-alike datasets were found with a clear licence. Pexels and Pixabay (free licence, API key needed) would be the source for those.
- FIRESENSE was checked and is byte-identical to the MIVIA set 2 clips already used (49 of 49 by checksum), so it adds no new data.

### Scene learning on the mall clip, 16 December: no effect (`scripts/replay_scene_learning.py`)

Replayed the first 25 minutes of `Normal_Videos_935` (the clip with 15 of the 16 new-model false alarms) through the live camera logic (static-glare filter, then scene learning, then the gate), on the Mac CPU. `balanced/normal`: 5 false alarms in 25 minutes (12 per hour) **with and without scene learning**; scene learning learned **0 background spots**. `tolerant/normal`: 0 either way. Why: scene learning only remembers a spot that shows up in at least 50% of the 20 s of learning frames and stays motionless in 80% of them (`scene_baseline` in `config.yaml`). The mall detections are intermittent (about 10% of frames, with people moving through), so they never qualify. So the feature as configured does not cover intermittent false detections; the tolerant preset does. Not tuned: changing `min_seen_ratio` or `learning_sec` against this one clip would overfit the test set. Possible fixes to try only with other footage: learn continuously instead of only in the first 20 s, or add user-marked ignore zones (already on the missing-features list). Only 25 of 60 minutes were replayed; a full-hour replay on the B200 would need the current code copied there (about 8 to 10 minutes).

### Speed benchmark and hard-negative round, 16 December (B200)

- **Speed (`scripts/bench_speed.py`):** final model on the B200, end to end including pre- and post-processing. One 8-frame window: **8.7 ms** median at fp32, **6.1 ms** at fp16 (worst 16 ms), against the project target of under 80 ms. One frame: 3.9 ms. Limits: this is a datacentre GPU, not edge hardware; on this Mac's CPU a frame takes about 71 ms, so an 8-frame window would take about 570 ms and miss the target. Not tested on a Jetson or other edge device.
- **Hard-negative round: NOT run, deliberately.** `scripts/mine_hardneg.py` mined false-positive frames from the 89 UCF-Crime *train* clips and found only 31 (the false alarms are concentrated in test clip `Normal_Videos_935`, which must stay out of training to keep the test clean). Training on 31 frames plus ordinary quiet frames would not fix the mall-camera case. Revisit when the Pexels or Pixabay hard negatives (steam, cooking, glare) are collected. The mined set and the prepared `train_hardneg.py` are on the server (`~/data/processed/ucf_hardneg`, `~/cctv-b200/train_hardneg.py`).

### Time to detection, recomputed 16 December (current `data/labels/mivia_onsets.csv`)

`scripts/eval_presets.py --onsets data/labels/mivia_onsets.csv` now applies the onset estimates to cached detections. Only 23 of the 53 positive clips have an event that starts after the first frame (the rest have onset 0, so delay is meaningless). `balanced/normal`: old model detects 11 of those 23, new model 18; on the 11 both detect, median delay **18.5 s to 8.7 s** (mean 22.2 s to 17.7 s). Normal clips with any alert: old 1, new 0. Two cautions: (1) the earlier "median 2.4 s" for the old model could not be reproduced with the current onsets file, so do not quote it; (2) the onsets are estimated from sampled frames (for example `mivia_fire_14` is set to 215 s), so the new model shows 6 "false alarms" that are alerts shortly before an estimated onset in positive clips, not alerts on normal footage. Treat delay and false-alarm figures that use these onsets as rough until onsets are hand-checked.

### Interim video test: DONE on 16 December (epoch-22 model against the old model)

Same 80 unique clips (MIVIA set 1 plus set 2; the 31 `KJ_*` copies left out), same labels, same presets. The new model is better on every one of the 18 preset/sensitivity variants (recall higher, false alarms equal or lower).

| Preset | Recall old / new | Precision old / new | False alarms per hour old / new | Missed old / new |
|---|---|---|---|---|
| balanced/normal | 0.77 / **0.89** | 0.98 / **1.00** | 3.2 / **0.0** | 12 / **6** |
| balanced/high | 0.81 / **0.94** | 0.90 / **0.96** | 19.3 / **9.7** | 10 / **3** |
| most_sensitive/high | 0.81 / **0.94** | 0.86 / **0.96** | 35.5 / **9.7** | 10 / **3** |
| tolerant/normal | 0.66 / **0.79** | 1.00 / 1.00 | 0.0 / 0.0 | 18 / **11** |
| outdoor/normal | 0.64 / **0.75** | 1.00 / 1.00 | 0.0 / 0.0 | 19 / **13** |

Notes: time to detection is not in this table because the label files used on the server have no onset times (use `data/labels/mivia_onsets.csv` for that). The old baseline differs slightly from the figures below (recall 0.77 against 0.75) for the same reason. Server files: `~/cctv-b200/outputs/new_epoch22_eval.json`, `old_80_eval.json`, `new_epoch22.pkl`, `old_80.pkl`. Rerun this test on the final epoch-42 `best.pt` (about 5 minutes) with the same two `--set` arguments: `$S/converted_mp4=~/cctv-fix/mivia/labels_mivia.csv` and `$S=~/cctv-fix/mivia/labels_m2.csv`, where `S=~/data/raw/staging`.

(Original plan, kept for reference.)

Question it answers: is the epoch-21 model already better than the old `models/best.pt` on the thing that matters, the video clips? About 5 minutes on the B200.
1. Run `eval_presets.py --model ~/runs/b200/full/weights/best.pt --cache outputs/new_epoch21.pkl` with the same `--set VIDEOS=LABELS` arguments as the old run (80 unique clips: MIVIA set 1, set 2 and the pos/neg AVI sets; leave out the duplicated `KJ_*` copies).
2. Compare with the old model's numbers below. Keep the old model unless the new one is better on the video clips.
3. The old model's cached detections are in the backup (`old_model_detections_80clips.pkl`) and in `outputs/preset_detections.pkl` on the server.

### Measured so far (old model, `models/best.pt`)

- D-Fire test set: P 0.770, R 0.726, mAP50 0.772 (smoke AP50 0.833, fire 0.711).
- FASDD test set: P 0.696, R 0.568, mAP50 0.600 (smoke 0.464, fire 0.736).
- 80 unique clips (53 positive: 25 fire, 28 smoke; 27 negative, 18.6 min), `balanced/normal` preset: recall 0.75, precision 0.98, median delay **2.4 s**, mean 7.8 s, 13 events missed, 1 false alarm on normal footage (3.2 per hour; the 8.8 per hour in the onset table also counts alerts just before my estimated onset). `balanced/high`: recall 0.79, median delay 1.0 s. Strict presets (`tolerant`, `outdoor`) miss 18 to 19 of 53.
- Misses look detector-limited, not gate-limited: 15 positives have weak or no detections, 2 have none (`mivia_fire_02`, `mivia_fire_24`). This is why more detector training is the first step.
- Earlier "49 false alarms per hour on look-alikes" was a labelling error: the KJ clips are copies of MIVIA set 1 (see PROBLEMS.md).

### Onset labels (new)

`data/labels/mivia_onsets.csv`: 53 positive clips with `onset_sec` (when the fire or smoke first appears), `uncertainty_sec` and `source`. 25 were estimated by the assistant from 12-frame strips (so they are approximate; some are upper bounds because the event was already visible in the first frame), 28 were set to 0 because the detector fired in the first 2 seconds. Time to detection is now measurable. Treat these as estimates and fix any you disagree with.

### Order of work after the retrain finishes

**Decision on 16 December: FASDD is not used for testing.** The new model trains on FASDD, so a FASDD test would be in-distribution for it and cannot be compared with the old model's 0.600 (which was a cross-dataset result). Final testing uses only data the model has never seen:

1. Evaluate the final epoch-42 weights on the **80-clip video set** (DONE, new model wins, see above) and the **D-Fire test set** (4,302 images; fair for both models; DONE 16 December, new model wins, see below). Keep the old model unless the video result improves. (If a FASDD number is quoted anywhere, label it in-distribution and do not compare it with the old model.)
2. If the new model wins, copy its `best.pt` to `models/best.pt` (keep the old one as `models/best_dfire_only.pt`). **DONE 16 December:** `models/best.pt` is now the epoch-42 model (identical weights to the tested `best_epoch42.pt`); the old D-Fire-only model is `models/best_dfire_only.pt`. The D-Fire test-set comparison is still to do and should be run with `best_dfire_only.pt` as the baseline.
3. Motion-feature classifier: **TRIED on 16 December, no measurable gain.** `model/temporal/motion_features.py` (11 window features) plus `scripts/eval_motion_classifier.py` (5-fold cross-validation by whole video, logistic regression and gradient boosting). Old detector: the persistence rule alone finds 39/53 events with 2/27 normal clips alerting; adding the classifier gives the same, or at threshold 0.9 one fewer false alarm for one fewer event. New detector: 48/53 events and 0/27 false alarms with the rule alone, identical with the classifier. Why: the persistence rule already separates real events (present in every frame, box overlap 0.87) from false detections (1 frame in 8, overlap about 0), and the new model leaves only 62 false-detection windows from 5 clips. Caveats: the baseline is a rule standing in for the real gate, and negatives are very few, so a classifier may still help once hard negatives (steam, cooking, glare) are collected. `fire_share` was dropped because every false detection was class fire (a shortcut). Do not wire it into the live pipeline. ConvLSTM only after a few hundred labelled clips exist.
4. Optional second detector round with the Pyro-SDIS hard negatives (1,634 false-positive images) if false alarms stay the weak spot.
5. ~~Unpack FIRESENSE~~ Checked 16 December: its 49 videos are byte-identical to MIVIA set 2 already in use, so it adds no data.
6. **QUEUED FOR LATER (decided 16 Dec): Pexels (or Pixabay) hard negatives.** Needs a free API key from the user (https://www.pexels.com/api/). Search steam, cooking, chimney smoke, fog and glare clips, download them to the B200, test false alarms, and use them for the hard-negative round. Free licence for any use; the API terms ask for a link to Pexels, so credit it in any public release.

## Detector and evaluation plan (14 December)

- [x] Score every preset on cached detections (`scripts/eval_presets.py`).
- [x] Download FASDD_CV (3.4 GB, CC BY 4.0) to the B200 and fine-tune on D-Fire plus FASDD (42 epochs, results in `~/runs/b200/full`). It is judged on the 80-clip video evaluation and the D-Fire test set (not on FASDD, which is now training data). Keep the old model unless the video result improves. Epoch 22: video result better (see the interim test above); epochs 29 to 42 still running.
- [ ] Tell Krishna that the `KJ` clips duplicate MIVIA set 1 and that `lookalike` is the same footage labelled `smoke`. Fix or drop `labels_kj.csv`.
- [ ] Collect real normal footage (kitchens, offices, steam, vehicles, sunlight), at least a few hours, and mark onset times by hand so time to detection is exact (the 53 positive clips already have estimated onsets in `data/labels/mivia_onsets.csv`).
- [x] Build the motion-feature check (box growth, drift, flicker over time) on the cached detections before attempting the ConvLSTM. Done 16 December; it adds nothing over the persistence gate on current data (see the order of work above). Revisit when hard negatives exist.
- [ ] Add a "false alarm" button that feeds each camera's scene baseline and thresholds, and ignore zones the user can draw.

## New strategy (13 December): staged alerts, per-place settings, website

The product is now built around these rules (all in the working tree, nothing committed yet):

- **Stages instead of six classes.** The model still says no event, smoke or fire. A `SeverityTracker` after the persistence gate gives a stage: Stage 1 when fire or smoke is confirmed, and one stage up each time the detection stays clearly bigger (smoke turning into fire is one step up). Maximum 3 stages (`severity.max_stage`). Every step up sends a phone alert. Stage size comes from the detection box, which is a heuristic with no ground truth; it is not a measured severity.
- **Questions before a camera is connected.** Place, indoors or outdoors, whether flame or smoke is part of normal work, and how sensitive detection should be. `backend/decision/location_profile.py` turns the answers into the observation window, the thresholds and the stage at which a phone alarm is first sent (stage 1, or stage 2 where flame or smoke is routine, such as an outdoor parking area or a guard post).
- **Places are grouped using Indian fire data.** Homes carry most recorded fires (4,028 of 7,566 in 2022, 53%; 3,585 of 5,971 in 2024, 60%), then cooking (23.6% of fire deaths in 2024), electrical faults, factories and storage, and commercial buildings (3 to 5%). India has no national figure for outdoor fires or schools, and the app says so. Every source, what it says and how far to trust it is in [DESIGN_AND_RESEARCH.md](DESIGN_AND_RESEARCH.md) section 5; all were used from search summaries, not read in full, and the NCRB table still needs opening. How the camera behaves per group is our own reasoning and is unvalidated.
- **Learns its surroundings first.** When a camera connects it spends `scene_baseline.learning_sec` (20 s) learning. Still, smoke-like spots seen then are remembered and ignored afterwards (`backend/decision/scene_baseline.py`). Only smoke is learned; fire never is, and smoke that moves or grows is never ignored, so a fire during learning still alarms (checked with the fire demo clip). An admin can restart learning with **Learn again** (`POST /api/v1/streams/{id}/relearn`); do not do it with smoke in view.
- **Detection is never switched off.** Thresholds stay between 0.35 and 0.70, the window is at least 3 frames, and a fire that keeps growing always reaches an alarm.
- **Website.** Nine public pages on a white theme (`SiteLayout.tsx`, `Home.tsx`, `InfoPages.tsx`: Home, How it works, Solutions, Demo, About, Contact, Privacy, Terms, Login; the Contact form sends nothing); a five-camera demo of recorded clips (`Demo.tsx`); a demo login (`admin@gmail.com` / `admin` is admin with full access; any other Gmail address and password is a user who can only watch, view incidents and add devices); after sign-in the camera setup dialog opens, and the sidebar "Add device" (+) button adds more cameras.

Checked so far: 49 tests pass, the frontend builds, and in a browser a fire clip connected as an outdoor parking camera reached Stage 1 without raising the dashboard alarm, which is the intended behaviour for that place. The demo timeline was reproduced exactly by `scripts/make_demo_timeline.py`.

Still to do for this strategy:

- [ ] **Finish the India research.** Open NCRB ADSI Table 1.11 (2022 to 2024), find an Indian source for outdoor fires and schools, and find real private-camera counts by sector. List in `docs/DESIGN_AND_RESEARCH.md` section 5.
- [ ] **Validate scene learning.** `scene_baseline` (20 s of learning, then still smoke-like spots are ignored) is tested only with a stand-in detector, on a clean clip and on one fire clip; no real footage of a wall being mistaken for smoke was available, so the first real test is your own camera. Check that it does not learn lingering smoke as background, and tune `learning_sec`, `min_seen_ratio` and `max_growth`. The offline evaluation (`model/eval/video_eval.py`) does not model it yet.
- [ ] **Validate the presets.** Every value in `location_profiles` (window seconds, thresholds, growth factor, notify stage per place) is an unvalidated starting point. Test each place type on matching video, including negatives (parking exhaust, an outdoor bonfire, cooking, welding) and measure missed fires and false alarms per hour for each, then change the values.
- [ ] **Validate the stage rule.** Check that "box area stays 1.3 to 1.5 times bigger (depending on the preset) for a set time" tracks real growth, and that stage never falls for a fire that is still burning. Needs clips with a labelled growth.
- [ ] Replace the demo fire clip: `cam-fire.mp4` is an outdoor forest fire with a third-party "UltimateChase.com" watermark, and the MIVIA licence is not confirmed. Use a clip we may publish. CAM-04 and CAM-05 now play later, cropped segments of the same two MIVIA lab recordings as CAM-01 and CAM-02 (real detector: nothing found); replace them with footage of other rooms when available.
- [x] Phone alert tested end to end on 16 December with a local listener: the fire clip produced a POST `ALERT [CAM-01] FIRE (conf=0.70, duration=5s)`. The body is plain text with ntfy-style `Title` and `Priority` headers; the message now also carries the stage number. Not yet tried against a real phone service.
- [ ] Per-camera settings: the Settings tab and `PATCH /api/v1/config` still change every camera at once and have no login.
- [ ] Real sign-in. The demo login is a placeholder and must not be used for anything real.
- [x] Lint error `react-hooks/purity` at `App.tsx`: already clean on 16 December (`npm run lint` passes).

## Reference from the 12 December notes (still useful)

Where things are on the B200 (full old notes in [archive/TODO_HISTORY_12-14Dec.md](archive/TODO_HISTORY_12-14Dec.md)):

- Set 1 videos: `~/data/raw/staging/converted_mp4/mivia_fire_01.mp4` to `_31.mp4`. Set 2 videos: `~/data/raw/staging/mivia_smoke_fire_raw` and `mivia_smoke_smoke_raw`, each with `pos/` and `neg/` (`.avi`). Labels: `~/cctv-fix/mivia/labels_mivia.csv` (set 1) and `labels_m2.csv` (set 2). Video-eval code is in `~/cctv-b200` (`scripts/eval_presets.py`, `eval_videos.py`).
- Do not use `~/data/raw/video/labels_KJ.csv`: it is the same 31 MIVIA videos renamed.
- Do not quote "0 false alarms" from set 1 (only 4 minutes of negatives, range 0 to 58 per hour). The 80-clip test has 18.6 minutes of negatives, still too little for a general claim.
- Hold-time sweep not done yet: `scripts/eval_videos.py --cooldowns 4,8,12,20,30` re-scores one detector run at each hold time; pick one that gives one alert per event, then set `cooldown_frames` in `shared/configs/config.yaml`.
- Open housekeeping: commit the sweep code and open the PR into Krishna's `Meet` branch (merge commit, not squash); review the unused frontend stashes and the `feat/console-wayfind-ui` branch; delete the merged `eval-command` branch on the fork; record 30 to 60 minutes of normal footage on a phone.
- Old detector numbers (D-Fire-only model): MIVIA set 1, fire 11 of 14, smoke 11 to 13 of 15; set 2 fixed gate 4 false alarms per hour (95% range 0.05 to 23), auto gate 24 per hour. Lower thresholds (0.45/0.40) were not worth it.

## Fixes to existing code

Do these first, because later results depend on them.

- [x] Load the model from `models/best.pt` or the configured path, so the API stops starting in mock mode
- [ ] Stop auto-adjusting thresholds delaying slowly growing smoke, or turn them off
- [x] Make class numbers match the trained model (0 = smoke, 1 = fire) in config, schemas and guides
- [x] Require repeated detections of the same class in overlapping places before alerting
- [ ] Shorten how long an alert stays on after detections stop, and set it in seconds (shortened from 6 to 4 hold frames; still set in frames)
- [x] Treat alerts before smoke onset as false alarms in the time-to-detection calculation
- [x] Use one set of thresholds and frame rate, read from `config.yaml`, in both the API and the command-line script
- [x] Stop the metrics endpoint reporting 0 false alarms over 10 hours when nothing has been measured
- [x] Remove the made-up boxes and motion values from the inference endpoint, or limit it to testing
- [ ] Add a login or key to the API, including the settings endpoint, and hide camera passwords in stream listings
- [x] Record one alert per event in the inference endpoint, not one per window
- [x] Copy or mount the model in Docker (mounted in `docker-compose.yml`; container not yet built or run)
- [ ] Share `best.pt` with the team (git ignores it) and record how it was trained

## Missing features

These are what the problem statement asks for and the project doesn't have yet.

### Input and preprocessing

- [ ] Frame extraction at 2–3 frames per second (currently an empty stub)
- [ ] Resizing, normalisation and augmentation for video clips

### Spatial attention and temporal learning

- [ ] Feature extraction from the trained detector's P3 and P4 layers
- [ ] Channel matching between those layers and the temporal model
- [ ] A spatial attention block, switchable so its effect can be measured
- [ ] A clip loader with one label per clip: fire, smoke or neither
- [ ] ConvLSTM training script, with train, validation and test split by whole video
- [ ] ConvLSTM inference joined to the live pipeline

YOLO11s already contains some attention, so the report must show what the added block improves.

### False alarm check

- [ ] Motion analysis inside detected boxes, such as optical flow (currently an empty stub)
- [ ] Consistency checks on box position and growth across frames
- [ ] One decision that combines detector confidence, temporal score and motion

### Alert output

- [ ] Box location, confidence and real clock time in every alert
- [ ] Snapshot and short clip saved per alert, including the seconds before it
- [ ] Alerts stored on disk so they survive a restart

### Real-time speed

- [ ] Measure frames per second, delay per 8-frame window and peak GPU memory
- [ ] Export to ONNX or TensorRT if the speed target (under 80 ms per window) is missed

## Robustness

Robust here means two things: the model isn't easily fooled, and the system says so when it can't see.

### Against false alarms and missed fires

- [ ] Collect look-alikes as training negatives: cloud, fog, steam, dust, sunlight, lamps, waterfalls
- [ ] Feed false alarms found in testing back into training
- [ ] Score fog, rain, low light and busy backgrounds separately
- [ ] Tune fire and smoke thresholds separately on validation videos
- [ ] Check small, early smoke; try a larger input or tiling if it is missed
- [ ] Allow ignore zones per camera, such as sky or a steam vent
- [ ] Test a moving camera (drone), since camera movement confuses motion analysis

### Against system failure

- [ ] Reconnect a dropped camera and raise a "camera offline" warning
- [ ] Detect a frozen, blocked or blacked-out picture
- [ ] Refuse to report a camera as live when no model is loaded
- [x] Give each camera its own model instance or a safe queue
- [ ] Always process the newest frame, so delay doesn't build up
- [ ] Retry failed notifications and log them; keep a local alarm that works without internet
- [ ] Run for several hours without crashes or memory growth

## Data and evaluation

The lack of labelled video is the largest risk: still images can't train the temporal model or time a detection.

### Data

| Dataset | Use | Note |
| --- | --- | --- |
| [D-Fire](https://github.com/gaiasd/DFireDataset) | Detector training | Over 21,000 images, including 9,838 with neither fire nor smoke. Links some surveillance videos. |
| [FASDD](https://essd.copernicus.org/preprints/essd-2023-73/essd-2023-73.pdf) | Cross-dataset test, harder conditions | About 100,000 images, day and night, indoor and outdoor. Check class numbers before use. |
| [MIVIA fire](https://mivia.unisa.it/datasets/video-analysis-datasets/fire-detection-dataset/) and [MIVIA smoke](https://mivia.unisa.it/datasets/video-analysis-datasets/smoke-detection-dataset/) | Video training and testing | The pages could not be read; confirm size, labels and licence. |
| FireAndSmoke, UCF-Crime | Hard and normal negatives | Named in the problem statement and team plan; not checked. |
| Own recordings | False alarm testing | Normal scenes plus steam, glare and low light. |

- [ ] Download the video sets and check their licences
- [ ] Label each clip, and mark when smoke or fire first appears
- [ ] Record at least 10 hours of no-fire video for the false alarm test
- [ ] Keep a list of files and splits, with no video shared between splits

### Evaluation

- [ ] One command that produces every number in the report
- [ ] Precision, recall, F1, false positive rate, mAP@50 and mAP@50:95
- [ ] State whether each recall figure is per box, per clip or per fire event
- [ ] False alarms per hour, with its confidence range
- [ ] Detection delay from the marked start time
- [ ] Compare three setups: detector alone, plus attention and ConvLSTM, plus the false alarm check
- [ ] Train on D-Fire, test on FASDD (only for the OLD D-Fire-only model; the new model trains on FASDD, so this cross-dataset claim cannot be made for it)

## Planned after spatial attention and ConvLSTM

### Setup questions for each camera

- [x] At setup, ask the place type (any, with "Other"), whether flame or smoke is normal there, and how sensitive detection should be (built in `SetupDialog.tsx`; "how serious a fire would be" was replaced by the sensitivity question; steam is not asked separately)
- [x] Map each place type to a behaviour (built as `location_profiles` in `config.yaml`; **the figures are guesses, not test results, and still need testing**):
  - Balanced: home rooms, schools, offices, shops, and anything unanswered
  - Tolerant of normal cooking or work: kitchens, canteens, welding workshops, parking; still alert on growth or spread
  - Sensitive to small, distant smoke: warehouses, factory halls, atriums
  - Most sensitive: server, data and electrical rooms, fuel and chemical stores
  - Outdoor: wait longer because of sunlight, fog and dust
- [x] No setting may switch detection off (clamped and tested); the dialog warns that high sensitivity means more false alarms
- [ ] Keep settings per camera (the profile is per camera, but the Settings tab and `PATCH /api/v1/config` still change every camera at once)
- [x] State that the system supplements certified detectors and alarms and does not replace them (homepage footer)

### Calibration to each camera's view

- [ ] Learn what keeps triggering falsely (reflections, shine) on the user's own machine, with no retraining and alerts still on
- [ ] Show the user snapshots of what will be treated as normal, to approve or remove
- [ ] Ignore a detection only if place, size and look match and it is not growing or moving like flame or smoke
- [ ] Test that a real fire at a learned spot still alerts

## Research notes

An ordinary camera can't see heat, so the project shouldn't claim detection before smoke or flame is visible. A thermal camera or smoke sensor is a possible later extension.

Further reading:

- [FIgLib and SmokeyNet](https://arxiv.org/abs/2112.08598): image sequences for early wildfire smoke, with a public set of nearly 25,000 images from fixed cameras.
- [Attention-based spatio-temporal fire and smoke detection](https://arxiv.org/abs/2610.20141): staged design where each part reduces the previous part's errors. Only the summary was read, and it gives no figures.
- [FASDD paper](https://essd.copernicus.org/preprints/essd-2023-73/essd-2023-73.pdf): notes that flame is confused with lights and sun, and smoke with clouds and waterfalls.

## Progress against the order of work (13 December 2026)

| # | Step | Status | What is left |
| --- | --- | --- | --- |
| 1 | Class numbers, shared model, API loads it | **Done** (merged) | |
| 2 | Collect and label video | **Partial** | Only public clips (MIVIA, D-Fire). No Indian or own-site footage. |
| 3 | Evaluation command, gate vs single frame | **Done** (merged) | |
| 4 | Spatial attention and ConvLSTM training | **Not started** (stubs) | Needs the B200 and labelled data from step 2. Biggest missing piece. |
| 5 | Motion and consistency checks | **Partial** | Still-smoke filter built and live. Optical flow is a stub. |
| 6 | Setup questions and per-camera calibration | **Partial** | Questions built; places grouped with Indian data. Scene learning built (20 s, then still look-alikes ignored) but not tried on a real wall. No screen to approve what was learned; settings still global. |
| 7 | Comparison, condition, place, cross-dataset, speed tests | **Partial** | D-Fire and MIVIA tests and speed (17.5 ms) done. Fog, rain, night, per-place and cross-dataset tests not done. |
| 8 | Harden against camera and notification failures | **Partial** | Phone alert not tested end to end; no per-camera auth. |

Done since the last update: 5-camera demo filled, white nine-page site, place groups rebuilt from Indian fire data, scene learning with a Learn again button, 72 tests passing, research sources written up in [DESIGN_AND_RESEARCH.md](DESIGN_AND_RESEARCH.md) section 5.

Next, in order: (1) try scene learning on a real wall; (2) open NCRB Table 1.11 and replace summary figures with exact ones; (3) collect Indian footage; (4) only then plan step 4.

## Order of work

1. Fix class numbers, share the model file and make the API load it.
2. Start collecting and labelling video; this runs alongside everything else.
3. Write the evaluation command and measure the current detector with and without the 3-of-5 rule.
4. Build feature extraction, spatial attention and ConvLSTM training.
5. Add motion and consistency checks.
6. Add camera setup questions and calibration to each view.
7. Run the comparison, condition, place type, cross-dataset and speed tests.
8. Harden the live system against camera and notification failures.
