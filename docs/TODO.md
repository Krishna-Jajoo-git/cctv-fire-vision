# Fire and smoke detection: to-do list

As of 12 Dec 2026

The trained detector and basic alert logic exist, but spatial attention, temporal learning and evaluation are still to be built. This list covers the first version of the problem statement: *A Spatiotemporal Attention-Based Deep Learning Framework for Early Fire and Smoke Detection with False Alarm Reduction in Video Surveillance*.

Dashboard and UI work is left out. Uncertainty estimation and calibration belong to the revised version, so they are left out too.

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

Next:

- [ ] Record 30–60 minutes with no fire or smoke (kitchen, office, reflections, shiny furniture), noting place and day, evening or night, to firm up the false alarm rate
- [ ] Mark onset times for the UniDataPro clips and MIVIA, then measure time to detection
- [ ] Decide on the auto thresholds (24 per hour against 4 for the fixed gate; needs more negatives)
- [ ] Test on FASDD
- [ ] Hold an alert longer: one ongoing smoke event raised 10 alerts
- [x] Fix timing in `eval_videos.py` for AVI files with dropped frames (now uses container timestamps; video 22 reads as 900.8 s)

Files: MIVIA originals are in `~/Downloads/mivia_check` on Meet's Mac. On the B200 use `~/cctv-eval`, not `~/cctv-fire-vision` (unfinished merge).

## Already done, and whether it is correct

All 17 project tests pass, but several parts behave wrongly in ways the tests don't check. Checked against commit `d40293e`.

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

- [ ] At setup, ask the place type (any, with "Other"), whether flame, steam or smoke are normal there, and how serious a fire would be
- [ ] Map each place type to a behaviour (the figures must come from testing, not guesses):
  - Balanced: home rooms, schools, offices, shops, and anything unanswered
  - Tolerant of normal cooking or work: kitchens, canteens, welding workshops, parking; still alert on growth or spread
  - Sensitive to small, distant smoke: warehouses, factory halls, atriums
  - Most sensitive: server, data and electrical rooms, fuel and chemical stores
  - Outdoor: wait longer because of sunlight, fog and dust
- [ ] No setting may switch detection off; warn that higher sensitivity means more false alarms
- [ ] Keep settings per camera (the settings endpoint currently changes every camera at once)
- [ ] State that the system supplements certified detectors and alarms and does not replace them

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

## Order of work

1. Fix class numbers, share the model file and make the API load it.
2. Start collecting and labelling video; this runs alongside everything else.
3. Write the evaluation command and measure the current detector with and without the 3-of-5 rule.
4. Build feature extraction, spatial attention and ConvLSTM training.
5. Add motion and consistency checks.
6. Add camera setup questions and calibration to each view.
7. Run the comparison, condition, place type, cross-dataset and speed tests.
8. Harden the live system against camera and notification failures.
