# Project Aim & Challenge Fulfillment Status — `cctv-fire-vision`

**As of 2026-12-16.** Maps the five objectives and three challenges to what is implemented, tested and measured. Status words are used instead of percentages, because completion has not been measured. Measured numbers come from public data (D-Fire, MIVIA), not our own cameras; see [TODO.md](TODO.md).

---

## 1. Objectives

| # | Objective | Status | What works today | What is missing |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Detect fire and smoke in surveillance video | **Working** | YOLO11s (`models/best.pt`) runs live on USB, RTSP, phone and video-file cameras. D-Fire test set (new model): mAP50 0.826, smoke recall 0.80, fire recall 0.71. The old model scored smoke recall 0.79, fire recall 0.66. | Per-condition scores; our own camera footage. |
| 2 | Integrate spatial attention and temporal feature extraction | **Partial** | YOLO11s has built-in attention. A ConvLSTM module exists. | The ConvLSTM is untrained and not called by anything live; no added attention block; P3/P4 feature taps are a stub. |
| 3 | Temporal verification to reduce false alarms | **Partial** | N-of-M `PersistenceGate` and the static-glare filter `SmokeMotionCheck` run live on every camera. On 14.8 minutes of MIVIA negatives the fixed-threshold gate gave 4 false alarms per hour (95% range 0.05 to 23). | Optical flow is a stub. The glare filter's effect has not been measured. Only 14.8 minutes of negatives, so the range is wide. |
| 4 | Evaluate under different conditions (fog, rain, low light, complex backgrounds) | **Harness ready, conditions not run** | `scripts/eval_videos.py` scores clips with and without the glare filter and sweeps alert hold times; metrics code is tested. | No fog, rain or night slices; no FASDD test; no onset times, so time to detection is not measured. |
| 5 | Real-time inference | **Met on GPU (8-frame window 8.7 ms on the B200), not on this CPU** | 17.5 ms per frame at 640 px on the B200; about 71 ms per frame on this Mac's CPU. | The target is under 80 ms per 8-frame window, and the live pipeline works per frame, so the target is not measured as written. No ONNX/TensorRT export. |

## 2. Challenges

| Challenge | Status | Notes |
| :--- | :--- | :--- |
| Early detection | **Partial** | The detector finds smoke and fire in many MIVIA clips (fire 11 of 14 at the current thresholds); time to detection is now measured on estimated onsets (median 2.4 s; see section 4). Auto thresholds can delay a faint fire ([PROBLEMS.md](PROBLEMS.md) #1). Staged alerts now also warn again as a fire grows. |
| False alarm reduction | **Partial** | Gate and glare filter are live; look-alikes (steam, fog, clouds) are not separately tested. |
| Temporal consistency | **Working** | Detections must persist in the same camera's window before any alert, with hysteresis and cooldown. The window length now depends on the place. |

## 3. Added by the new strategy (13 December)

| Goal | Status | Notes |
| :--- | :--- | :--- |
| Alert at each step as a fire grows, instead of six output classes | **Built; rule unvalidated** | `SeverityTracker`: Stage 1 on confirmation, up one stage when the detection stays clearly bigger, maximum 3, one phone alert per step. Based on box size, a heuristic with no labelled data. |
| Behaviour depends on the place | **Built; values unvalidated** | Four questions per camera choose the window, thresholds and first-alarm stage. Detection can never be turned off (tested). |
| Learns its surroundings before ignoring anything | **Built; tested once, no effect on intermittent look-alikes** | A new camera spends 20 s learning; still smoke-like spots (a wall) are then ignored, fire and moving smoke never are. Tested with a stand-in detector and one real fire clip, not on real wall footage. |
| Questions asked before a camera connects | **Built** | `SetupDialog.tsx`, opened after sign-in and by "Add device" (+). |
| Homepage, demo and login | **Built** | Demo has all 5 camera slots filled (four clips cut from two indoor lab recordings, one watermarked fire clip); login is a placeholder with an admin account (`admin@gmail.com` / `admin`) and user access for any other Gmail address; the roles only hide controls in the page. |

## 4. Where things stand on 16 December

- **Early detection:** time to detection is now measured on 53 positive clips with estimated onsets: median 2.4 s, mean 7.8 s (`balanced/normal`). The larger problem is missed events (13 of 53), which come from the detector.
- **Detector retrain:** finished, 42 of 42 epochs on the B200 (validation mAP50 0.811). On the 80 unique video clips the final weights beat the old model on all presets (`balanced/normal`: recall 0.77 to 0.92, precision 0.98 to 1.00, false alarms 3.2 to 0.0 per hour, missed 12 to 4). D-Fire test set (4,302 held-out images): mAP50 0.772 to 0.826 (smoke 0.833 to 0.866, fire 0.711 to 0.787). FASDD is training data now and is not used for testing. the new weights are already in `models/best.pt` (old model kept as `models/best_dfire_only.pt`).
- **False alarms:** on 5.12 hours of real normal CCTV footage (UCF-Crime, 16 Dec) the new detector gives 3.1 false alarms per hour at the default setting (95% range 1.8 to 5.1), against 34.2 for the old model; 15 of 16 come from one mall-camera clip. Steam, cooking and glare look-alikes are still untested.
- **Temporal model:** not started. Plan is a motion-feature classifier first, ConvLSTM only after a few hundred labelled clips.

Resume steps and the order of work are at the top of [TODO.md](TODO.md).

## 5. Next priorities

1. Test the per-place presets and the stage rule on matching footage, including routine-fire negatives (parking exhaust, an outdoor bonfire, cooking, welding).
2. Rerun the evaluation on the B200 with and without the glare filter, and pick the alert hold time from the cooldown sweep.
3. Fix [PROBLEMS.md](PROBLEMS.md) #1 and #5 in the gate.
4. Train and wire the temporal model, and optical flow, if the original plan is still wanted.
5. Replace the demo clip with one we may publish and fill the two empty slots.
