# Fire and smoke detection: to-do list

As of 14 Dec 2026 (evening)

The trained detector and basic alert logic exist, but spatial attention, temporal learning and evaluation are still to be built. This list covers the first version of the problem statement: *A Spatiotemporal Attention-Based Deep Learning Framework for Early Fire and Smoke Detection with False Alarm Reduction in Video Surveillance*.

Uncertainty estimation and calibration belong to the revised version, so they are left out. The dashboard and website were added in the new strategy below (13 December).

## STATUS AT END OF 14 DECEMBER, AND HOW TO RESUME (read this first)

**Nothing is committed or pushed.** The user asked to hold everything and make one single commit later (see AGENTS.md section 1.1; Krishna's squash merges are what cause the ahead/behind mismatch, so ask for a merge commit).

### Detector retraining on the B200 (paused at epoch 21 of 42)

- Run: fine-tune `models/best.pt` (YOLO11s, D-Fire) on **D-Fire train (14,122 images) + FASDD_CV train (76,101 images)**, classes 0 smoke, 1 fire. 42 epochs, batch 64, 640 px, 3 data workers (16 GB RAM server), validation on a fixed 4,000-image subset (2,000 from each source).
- Stopped cleanly after epoch 21 because the B200 was not available for longer. The server-side checkpoint is `~/runs/b200/full/weights/last.pt` (epoch index 20, optimizer state saved, 56.9 MB).
- Validation curve (4,000-image mix, not comparable with the test-set numbers below): epoch 1 mAP50 0.718, epoch 7 0.749, epoch 14 0.779, epoch 21 **0.788** (P 0.785, R 0.705, mAP50-95 0.503). Gains are flattening; the last 10 epochs switch off mosaic augmentation and usually add a little.
- Speed was 3.6 min per epoch, but the server is shared and one epoch took 9.7 min. Plan for 21 more epochs: 80 minutes to 2.5 hours.
- **Backup on this Mac:** `/Users/meetagrawal/Documents/NVIDIA /b200-backup-2026-12-14/` (outside the repo) holds `last_epoch21.pt`, `best_epoch21.pt`, `results.csv`, `args.yaml`, the merged dataset yaml, the validation image list, the training and stop scripts, the 80-clip detections of the OLD model, and the onset labels.

**To resume tomorrow (on the B200, over SSH):**
1. Check nothing of ours is running: `ps -u labuser-AI-12 -o pid,cmd | grep train_full`. Check free memory with `free -m` (needs about 8 GB free; use 3 workers, never 8).
2. If `~/runs/b200/full/weights/last.pt` is missing, copy `last_epoch21.pt` from the backup to that path (name it `last.pt`). Also check that the data still exists: `~/data/processed/merged_dfire_fasdd_fastval.yaml`, `~/data/processed/fasdd_cv_yolo` (hard-linked images, swapped labels) and `~/data/raw/d-fire`.
3. `cd ~/cctv-b200 && nohup python3 train_full.py > ~/data/logs/full2.log 2>&1 < /dev/null &`. The script resumes from `last.pt` with the saved settings, so do not change epochs, batch or data. It continues at epoch 22.
4. Progress: `wc -l ~/runs/b200/full/results.csv` (rows minus 1 = epochs done). To stop again after epoch N: `cd ~/cctv-b200 && USER=labuser-AI-12 setsid nohup python3 stop_after.py N > /dev/null 2>&1 < /dev/null &`, then read `~/data/logs/stop_after.log`.

### Interim test (deliberately NOT run yet; do it tomorrow BEFORE resuming training)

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

1. Evaluate the new weights on the D-Fire test set, the FASDD test set and the 80-clip video set. Keep the old model unless the video result improves.
2. If the new model wins, copy its `best.pt` to `models/best.pt` (keep the old one as `models/best_dfire_only.pt`).
3. Motion-feature classifier on the new detections (persistence, drift, flicker; the probe showed persistence separates events from normal footage at the median, box growth does not). ConvLSTM only after a few hundred labelled clips exist.
4. Optional second detector round with the Pyro-SDIS hard negatives (1,634 false-positive images) if false alarms stay the weak spot.
5. Unpack FIRESENSE (`~/data/raw/firesense`, CC BY 4.0) only when the server is idle; it has more labelled video.

## Detector and evaluation plan (14 December)

- [x] Score every preset on cached detections (`scripts/eval_presets.py`).
- [x] Download FASDD_CV (3.4 GB, CC BY 4.0) to the B200 and fine-tune on D-Fire plus FASDD (42 epochs, results in `~/runs/b200/full`). It is judged on the FASDD test set, the D-Fire test set and the 80-clip video evaluation. Keep the old model unless the video result improves.
- [ ] Tell Krishna that the `KJ` clips duplicate MIVIA set 1 and that `lookalike` is the same footage labelled `smoke`. Fix or drop `labels_kj.csv`.
- [ ] Collect real normal footage (kitchens, offices, steam, vehicles, sunlight), at least a few hours, and mark onset times by hand so time to detection is exact (the 53 positive clips already have estimated onsets in `data/labels/mivia_onsets.csv`).
- [ ] Build the motion-feature check (box growth, drift, flicker over time) on the cached detections before attempting the ConvLSTM, which needs a few hundred labelled clips.
- [ ] Add a "false alarm" button that feeds each camera's scene baseline and thresholds, and ignore zones the user can draw.

## New strategy (13 December): staged alerts, per-place settings, website

The product is now built around these rules (all in the working tree, nothing committed yet):

- **Stages instead of six classes.** The model still says no event, smoke or fire. A `SeverityTracker` after the persistence gate gives a stage: Stage 1 when fire or smoke is confirmed, and one stage up each time the detection stays clearly bigger (smoke turning into fire is one step up). Maximum 3 stages (`severity.max_stage`). Every step up sends a phone alert. Stage size comes from the detection box, which is a heuristic with no ground truth; it is not a measured severity.
- **Questions before a camera is connected.** Place, indoors or outdoors, whether flame or smoke is part of normal work, and how sensitive detection should be. `backend/decision/location_profile.py` turns the answers into the observation window, the thresholds and the stage at which a phone alarm is first sent (stage 1, or stage 2 where flame or smoke is routine, such as an outdoor parking area or a guard post).
- **Places are grouped using Indian fire data.** Homes carry most recorded fires (4,028 of 7,566 in 2022, 53%; 3,585 of 5,971 in 2024, 60%), then cooking (23.6% of fire deaths in 2024), electrical faults, factories and storage, and commercial buildings (3 to 5%). India has no national figure for outdoor fires or schools, and the app says so. Every source, what it says and how far to trust it is in [RESEARCH_SOURCES.md](RESEARCH_SOURCES.md); all were used from search summaries, not read in full, and the NCRB table still needs opening. How the camera behaves per group is our own reasoning and is unvalidated.
- **Learns its surroundings first.** When a camera connects it spends `scene_baseline.learning_sec` (20 s) learning. Still, smoke-like spots seen then are remembered and ignored afterwards (`backend/decision/scene_baseline.py`). Only smoke is learned; fire never is, and smoke that moves or grows is never ignored, so a fire during learning still alarms (checked with the fire demo clip). An admin can restart learning with **Learn again** (`POST /api/v1/streams/{id}/relearn`); do not do it with smoke in view.
- **Detection is never switched off.** Thresholds stay between 0.35 and 0.70, the window is at least 3 frames, and a fire that keeps growing always reaches an alarm.
- **Website.** Nine public pages on a white theme (`SiteLayout.tsx`, `Home.tsx`, `InfoPages.tsx`: Home, How it works, Solutions, Demo, About, Contact, Privacy, Terms, Login; the Contact form sends nothing); a five-camera demo of recorded clips (`Demo.tsx`); a demo login (`admin@gmail.com` / `admin` is admin with full access; any other Gmail address and password is a user who can only watch, view incidents and add devices); after sign-in the camera setup dialog opens, and the sidebar "Add device" (+) button adds more cameras.

Checked so far: 49 tests pass, the frontend builds, and in a browser a fire clip connected as an outdoor parking camera reached Stage 1 without raising the dashboard alarm, which is the intended behaviour for that place. The demo timeline was reproduced exactly by `scripts/make_demo_timeline.py`.

Still to do for this strategy:

- [ ] **Finish the India research.** Open NCRB ADSI Table 1.11 (2022 to 2024), find an Indian source for outdoor fires and schools, and find real private-camera counts by sector. List in `docs/RESEARCH_SOURCES.md` section 5.
- [ ] **Validate scene learning.** `scene_baseline` (20 s of learning, then still smoke-like spots are ignored) is tested only with a stand-in detector, on a clean clip and on one fire clip; no real footage of a wall being mistaken for smoke was available, so the first real test is your own camera. Check that it does not learn lingering smoke as background, and tune `learning_sec`, `min_seen_ratio` and `max_growth`. The offline evaluation (`model/eval/video_eval.py`) does not model it yet.
- [ ] **Validate the presets.** Every value in `location_profiles` (window seconds, thresholds, growth factor, notify stage per place) is an unvalidated starting point. Test each place type on matching video, including negatives (parking exhaust, an outdoor bonfire, cooking, welding) and measure missed fires and false alarms per hour for each, then change the values.
- [ ] **Validate the stage rule.** Check that "box area stays 1.3 to 1.5 times bigger (depending on the preset) for a set time" tracks real growth, and that stage never falls for a fire that is still burning. Needs clips with a labelled growth.
- [ ] Replace the demo fire clip: `cam-fire.mp4` is an outdoor forest fire with a third-party "UltimateChase.com" watermark, and the MIVIA licence is not confirmed. Use a clip we may publish. CAM-04 and CAM-05 now play later, cropped segments of the same two MIVIA lab recordings as CAM-01 and CAM-02 (real detector: nothing found); replace them with footage of other rooms when available.
- [ ] Test the phone alert end to end: each stage rise calls the webhook, but it has only been checked up to the alert event.
- [ ] Per-camera settings: the Settings tab and `PATCH /api/v1/config` still change every camera at once and have no login.
- [ ] Real sign-in. The demo login is a placeholder and must not be used for anything real.
- [ ] Fix the existing lint error `react-hooks/purity` at `App.tsx` (`useRef(Date.now())`); it was in the code before this work.

## Where we stopped (12 December)

Steps 1–3 are merged. Step 4 (measure what we have) is mostly done; the B200 runs are finished.

- D-Fire test of `models/best.pt`: smoke recall 0.79, fire recall 0.66. It beat `dfire_finetune` and `simuletic_finetune_v1`. The checkpoint was trained only on D-Fire (21,527 images, standard split), so MIVIA is a fair test.
- Labels checked by eye: MIVIA 21 and 24 contain smoke, 31 is a normal office scene (red bag, no smoke). Only 30 and 31 are true negatives in the first set.
- Set 1, MIVIA 31 videos (timing fixed, 14 fire, 15 smoke, 0.06 h of negatives): fire 11 of 14 under every rule; smoke 13 of 15 single frame, 11 of 15 fixed gate, 12 of 15 auto gate.
- Why clips were missed: 06 (fire peaks at 0.51, threshold 0.55) and 29 (smoke peaks at 0.44, threshold 0.50) fall just under the thresholds. 13 is weak (0.34 in 2 frames), 02 is 4 s with nothing, 24 is invisible to the model (0.00, bright backlit corridor).
- Set 2, MIVIA pos/neg folders (11 fire, 13 smoke, 25 negatives = 14.8 min = 0.25 h), thresholds 0.55 fire / 0.50 smoke:

  | Rule | Fire | Smoke | False alarms per hour (95% CI) | Precision | Recall |
  | --- | --- | --- | --- | --- | --- |
  | Single frame | 11/11 | 11/13 | 77 (46–120) | 0.76 | 0.92 |
  | Gate, fixed thresholds | 9/11 | 10/13 | 4 (0.05–23) | 0.95 | 0.79 |
  | Gate, auto thresholds | 9/11 | 11/13 | 24 (9–53) | 0.80 | 0.83 |

- Lower thresholds (0.45 fire / 0.40 smoke) were tried and are not worth it: they recover about one clip but raise false alarms (fixed gate 4 to 16 per hour, single frame 77 to 146 per hour). Keep 0.55 / 0.50.
- Detector speed: 17.5 ms per frame at 640 px on the B200.
- Do not quote: "0 false alarms" on set 1 (only 4 minutes of negatives, range 0 to 58 per hour), and the Krishna set `labels_KJ.csv` (the same 31 MIVIA videos renamed, so its 17 "look-alike" clips are mostly real smoke).
- Caveats: only 14.8 minutes of negatives, public clips, not our cameras. Time to detection is not measured because no clip has an onset time.

### Resume here (written the evening of 12 December)

Hold an alert longer: the tool is written but the value is not chosen. `scripts/eval_videos.py --cooldowns 4,8,12,20,30` runs the detector once and re-scores the same detections at each hold time, printing detections, false alarms per hour and alerts per detected video (1.00 means one alert per event). `video_eval.py` gained `alert_count` and `sweep_cooldowns`; 28 tests pass. It is not committed or on GitHub yet. The 44 alerts across the 15 smoke clips (single frame: 316) show one event is being split into many.

Where things are on the B200 (no access for a while):

- `~/cctv-fix` is a clean clone of the fork's `main` (0fd49fe) with the timing fix. Pull before using: `git pull --ff-only`. The sweep needs the commit that adds `--cooldowns`.
- Model: `/home/labuser-AI-12/cctv-fire-vision/models/best.pt` (md5 `c326c12beb4c291d0d374b4697b52546`). Use only its path; that repo has an unfinished merge.
- Set 1 videos: `~/data/raw/staging/converted_mp4/mivia_fire_01.mp4` to `_31.mp4`. Set 2 videos: `~/data/raw/staging/mivia_smoke_fire_raw` and `mivia_smoke_smoke_raw`, each with `pos/` and `neg/` (`.avi`). UniDataPro: `~/data/raw/unidpro` (12 clips; the licence says do not share or commit them).
- Labels exist only on the B200, in `~/cctv-fix/mivia/`: `labels_mivia.csv` (set 1, with 21 and 24 as smoke) and `labels_m2.csv` (set 2: `pos` by folder, `neg` as normal). Rebuild them from the notes above if lost. The pos folders are labelled fire for `mivia_smoke_fire_raw` and smoke for `mivia_smoke_smoke_raw` by folder name only; that is unverified, though detection counts do not depend on it.
- Old results are in `~/cctv-fix/outputs/` (`video_eval_v2.json`, `video_eval_m2.json`, `low_set1.json`, `low_set2.json`). They can be regenerated in minutes.
- Do not use `~/data/raw/video/labels_KJ.csv`: it is the same 31 MIVIA videos renamed.

First thing back on the B200 (after the sweep code is merged):

- [ ] `git pull --ff-only` in `~/cctv-fix`, then run both sets with `--cooldowns 4,8,12,20,30` (model, videos and labels as above) and pick the hold time that gives one alert per event without raising false alarms or losing detections
- [ ] Set that value as `cooldown_frames` in `shared/configs/config.yaml` and rerun both sets to confirm
- [ ] Test on FASDD

Needs no GPU, can be done on the Mac or by hand:

- [ ] Commit the sweep code, open the PR into Krishna's `Meet`, and ask him to merge PR #32 first (use a merge commit, not squash)
- [x] Add Krishna's `SmokeMotionCheck` to the eval: `eval_videos.py` now applies it by default (`--no-smoke-motion` turns it off) and records `smoke_motion_filter` in the output JSON. Not yet run on real videos, so the earlier false alarm figures still describe the detector plus the gate only. **On the B200:** rerun both sets with and without the flag and compare.
- [~] (MIVIA and pos/neg clips now have estimated onsets in `data/labels/mivia_onsets.csv`; only hand-checking remains) Mark onset times for the 12 UniDataPro clips (preview sheets are in `~/Downloads/archive` on the Mac) and for the MIVIA clips, so time to detection can be measured
- [ ] Record 30–60 minutes with no fire or smoke (kitchen, office, reflections, shiny furniture) on a phone, noting place and day, evening or night
- [ ] Decide on the auto thresholds (24 false alarms per hour against 4 for the fixed gate; needs more negatives first)
- [ ] Find where to download FASDD and plan the label conversion
- [ ] Review the unused frontend stashes (`stash@{0}`, `stash@{2}`) and the `feat/console-wayfind-ui` branch, then delete what is not needed
- [ ] Delete the merged `eval-command` branch on the fork

Done:

- [x] Fix timing in `eval_videos.py` for AVI files with dropped frames (now uses container timestamps; video 22 reads as 900.8 s)
- [x] Check the labels of MIVIA 21, 24 and 31 by eye
- [x] Measure false alarms on 14.8 minutes of true negatives (set 2)

Files: MIVIA originals (set 1) are in `~/Downloads/mivia_check` on Meet's Mac.

## Already done, and whether it is correct

The table below is the audit of commit `d40293e`, kept for the record; several rows have since been fixed (see the ticked items in the next section, and the "New strategy" section above). 49 tests pass now, but several parts still behave wrongly in ways the tests don't check.

| Part | Verdict | What was found |
| --- | --- | --- |
| YOLO11s detector trained on D-Fire (50 epochs, 640 px) | Done | Validation: precision 0.78, recall 0.71, mAP@50 0.78, mAP@50:95 0.46. D-Fire test (4,302 images): smoke precision 0.82, recall 0.79, mAP@50 0.83, mAP@50:95 0.52; fire precision 0.71, recall 0.66, mAP@50 0.71, mAP@50:95 0.38. Per-condition scores still needed. |
| Class numbering | Wrong | The model uses 0 = smoke, 1 = fire. The config and guides say the reverse. |
| 3-of-5 alert rule | Partly right | Fire, smoke, fire in three frames raises a fire alert, wherever each box is. An alert stays on for 8 empty frames. |
| Auto-adjusting thresholds (on by default) | Partly right | Low scores raise the threshold. In a simulated slow smoke build-up, the first alert came at 51 s, against 31 s with fixed thresholds. |
| Precision, recall, F1, false positive rate, false alarms per hour | Right | Formulas and tests are sound. Nothing has been measured with them yet. |
| Time-to-detection formula | Partly right | An alert raised before smoke starts gives a negative time. It should count as a false alarm. |
| 8-frame window builder | Right, unused | No pipeline calls it. |
| ConvLSTM model | Shell only | Output shape is correct. It is untrained, unused and has no training code. |
| Feature size setting | Wrong | Config expects 256 channels. The small-object layer (P3) gives 128; the next (P4) gives 256. |
| Model loading in the API | Wrong | Only looks in `outputs/weights/`. With the model in `models/best.pt`, the API starts in mock mode and detects nothing. |
| Live camera processing | Partly right | Cameras now share the model safely. Failed cameras are still dropped silently, and no evidence is saved. |
| Inference API | Wrong | Ignores the frames sent, returns made-up boxes and motion values, and trusts scores from any caller. |
| Settings endpoint (`/api/v1/config`) | Wrong | Anyone who can reach the API can change thresholds or redirect notifications. |
| Webhook notification | Partly right | Sends once. Failures are ignored, with no retry or log. |
| Docker setup | Wrong (from reading the files) | The model in `models/` is neither copied nor mounted, so the container would run without it. Not built or run. |
| Command-line video detection | Not tested | Saves snapshots, but uses its own fixed thresholds and 3 frames per second, not 2. |
| Evaluation command (`run_eval.py`) | Shell only | Checks the config and stops. |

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
- [ ] Train on D-Fire, test on FASDD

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

Done since the last update: 5-camera demo filled, white nine-page site, place groups rebuilt from Indian fire data, scene learning with a Learn again button, 72 tests passing, research sources written up in [RESEARCH_SOURCES.md](RESEARCH_SOURCES.md).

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
