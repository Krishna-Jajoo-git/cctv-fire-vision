# TODO history (moved out of TODO.md on 16 December 2026)

Old status notes from 12 to 14 December and the audit of commit `d40293e`. Kept for the record; the live list is [../TODO.md](../TODO.md).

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

