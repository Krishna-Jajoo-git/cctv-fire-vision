# Project Aim & Challenge Fulfillment Status — `cctv-fire-vision`

**As of 2026-12-17.** Maps the five objectives and three challenges to what is built and measured, and what is left as future scope. Status words are used instead of percentages. Measured numbers come from public data, not our own cameras.

- **Done:** built and measured. It can still be improved.
- **Partly done:** built or tested in a limited way; the gap is listed.
- **Not done:** future scope.

---

## 1. Objectives

| # | Objective | Status | What we have | Room for betterment (future scope) |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Detect fire and smoke in surveillance video | **Done** | YOLO11s (`models/best.pt`) runs on USB, RTSP, phone and video-file cameras. D-Fire test: mAP50 0.826, mAP50-95 0.501, precision 0.812, recall 0.759. On 80 video clips (`balanced/normal`): recall 0.92, precision 1.00. | Footage from our own cameras; small and distant fires. |
| 2 | Spatial attention and temporal feature extraction | **Partly done** | Spatial attention added on three detector scales and compared with and without. ConvLSTM trained and running alongside the detector, recording only. | Neither improves or affects live alarms yet (section 3). |
| 3 | Temporal verification to reduce false alarms | **Done** | N-of-M `PersistenceGate`, smoke motion check, scene learning and staged alerts run live. Optical flow runs alongside, recording only. | More normal footage; decide on optical flow after validating its thresholds. |
| 4 | Fog, rain, low light, complex backgrounds | **Partly done** | A first test with **simulated** conditions on 400 images (section 3). | Real fog, rain and night footage; training with such images. |
| 5 | Real-time inference | **Partly done** | B200 GPU: 3.9 ms per frame, 8.7 ms per 8-frame window. Mac CPU: about 71 ms per frame for one camera. | Four cameras on the Mac took 0.7 to 1 s per frame. No edge device or ONNX/TensorRT export. |

## 2. Challenges

| Challenge | Status | Notes |
| :--- | :--- | :--- |
| Early detection | **Partly done** | On the 23 clips whose event starts after the first frame, median delay fell from 18.5 s (old model) to 8.7 s on the 11 both detect. Onset times are estimates, so treat this as rough. |
| False alarm reduction | **Done, with limits** | 5.12 hours of normal CCTV (UCF-Crime): 3.1 false alarms per hour at the default setting, against 34.2 for the old model. 15 of 16 come from one mall camera. Steam, cooking and glare videos are untested. |
| Temporal consistency | **Done** | A detection must persist in the camera's window before an alert. |

## 3. Experiments of 17 December

### Spatial attention (D-Fire test)

| | mAP50 | mAP50-95 | Precision | Recall |
| :--- | --: | --: | --: | --: |
| Without | 0.820 | 0.495 | 0.816 | 0.757 |
| With | 0.821 | 0.496 | 0.807 | 0.760 |

No real gain in that first run, where the attention strength stayed near 0.02.

**Retune (same day, short run):** the attention layers got 50 times the learning rate. Both arms used 5 epochs on a quarter of the training data, so compare these two rows only with each other. The strength reached -0.15 on one of the three scales (0.01 and 0.05 on the others).

| Short run | mAP50 | mAP50-95 | Precision | Recall |
| :--- | --: | --: | --: | --: |
| Without | 0.812 | 0.485 | 0.794 | 0.747 |
| With, 50x | 0.810 | 0.485 | 0.803 | 0.735 |

Still no gain. This is one seed and a short run, and the D-Fire test set had already been used for the first comparison. **Future:** a full-length run, or a different attention design.

### Temporal model (ConvLSTM) on clips it was not trained on

| | Fire clips caught (25) | Smoke clips caught (28) | Normal clips flagged (26) |
| :--- | --: | --: | --: |
| ConvLSTM | 20 | 21 | 8 |
| Simple 3-of-8 rule | 24 | 27 | 3 |

Worse than the simple rule, so it decides nothing. Its earlier score of 0.985 came from related videos and should not be quoted. **Future:** many more smoke and tricky normal videos.

### False-alarm checks switched on and off (80 clips)

| | Fire/smoke clips detected (53) | False alarms on normal clips (27, 18.6 min) |
| :--- | --: | --: |
| Detector alone | 50 | 1 |
| With smoke motion check | 50 | 1 |
| With persistence | 49 | 0 |
| With both | 49 | 0 |

Persistence removed the one false alarm and lost one detection. The motion check made no difference on these clips. The sample is too small for a general claim. Scene learning was not part of this test.

### Images without fire or smoke (D-Fire test)

5 of 2,005 images raised a detection above the live thresholds (fire 0.55, smoke 0.50): false positive rate **0.25%**.

### Simulated fog, rain and darkness (400 D-Fire test images)

| Condition | mAP50 | Precision | Recall |
| :--- | --: | --: | --: |
| Clear | 0.831 | 0.796 | 0.771 |
| Fog | 0.710 | 0.706 | 0.659 |
| Rain | 0.515 | 0.647 | 0.469 |
| Darkness | 0.523 | 0.627 | 0.448 |

The effects are drawn onto the images in software, so this only indicates sensitivity. Rain and darkness hurt most. **Future:** a larger test on real footage, then training with these conditions.

### GPU memory (B200, detector only)

96 MiB allocated (128 reserved) for one frame; 414 MiB (694 reserved) for a batch of 8. The CUDA context is not included.

## 4. Product goals

| Goal | Status | Notes |
| :--- | :--- | :--- |
| Alert again as a fire grows | **Done; rule unvalidated** | `SeverityTracker`, stages 1 to 3, based on box size. |
| Behaviour depends on the place | **Done; values unvalidated** | Four questions per camera choose window, thresholds and first-alarm stage. |
| Learns its surroundings | **Partly done** | Ignores still smoke-like spots; no effect on intermittent look-alikes. |
| Dashboard | **Done** | Console with overview, live view, incidents, diagnostics and admin-only settings. An alarm has not yet been viewed in this design. |
| Alerts when the app is closed | **Partly done** | The server can post to one webhook address. Per-user phone numbers and calls are not built. |
| Login and cloud deployment | **Not done** | Login is a browser-only placeholder and the backend has none. |

## 5. Next priorities

1. Deploy: sign-in, a login check on the server, the cloud VM and phone alerts.
2. Test the per-place presets and stage rule on matching footage.
3. Future scope: more video for the temporal model, a full-length attention retune or another design, real-weather tests, uncertainty estimation and calibration (revised problem statement), payments and per-buyer VMs.

Result files are in `b200-backup-2026-12-14/final-2026-12-17/`, outside the repository.
