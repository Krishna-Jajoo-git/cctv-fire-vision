# Final Output — what you are building (demo + real life)

This describes the **end result** in plain words. Build the "Must have" first; add "Nice to have"
only after the core works.

---

## 1. The one-line output

> A video goes in. If real fire/smoke appears, the system draws a box around it and raises an alert
> with **where, what, how sure, and when** — while ignoring steam/fog/glare.

---

## 2. What the user sees (live screen)

This is the main demo screen (a simple web page / Streamlit app).

```
┌─────────────────────────────────────────────────────────────────────┐
│  FIRE & SMOKE MONITOR                          [LIVE]  14:30:12     │
├───────────────────────────────┬─────────────────────────────────────┤
│                               │  ACTIVE ALERTS                      │
│   [ camera frame ]            │  ┌───────────────────────────────┐  │
│                               │  │ ! SMOKE  (confirmed)          │  │
│        ┌──────────┐           │  │ Camera: Room-1                │  │
│        │  smoke   │ 0.87      │  │ Time:   14:30:12              │  │
│        └──────────┘           │  │ Confidence: 87%               │  │
│                               │  │ Status: NEW                   │  │
│                               │  │ [Acknowledge] [False alarm]   │  │
│   Camera: Room-1  FPS: 8.2    │  └───────────────────────────────┘  │
│                               │                                     │
├───────────────────────────────┴─────────────────────────────────────┤
│  EVENT HISTORY                                                      │
│  14:30:12  Room-1  SMOKE  87%  NEW         [view clip]              │
│  13:10:03  Room-1  FIRE   92%  ACKNOWLEDGED [view clip]             │
└─────────────────────────────────────────────────────────────────────┘
```

What the boxes mean:
- **Red box** = fire, **gray/blue box** = smoke (pick one color scheme and keep it).
- The number (0.87) = confidence: "the model is 87% sure this is smoke".
- No box / no alert = nothing dangerous detected (or it was a flicker that failed the 3-of-5 check).

---

## 3. What happens when an alert fires

The system does these things at the same moment:

1. **On screen:** alert card appears + sound/banner.
2. **Saves evidence:** one snapshot image + a short 10–20 second clip (a few seconds *before* and
   after the alert, so you see how it started).
3. **Writes a record** (a small JSON/text entry):

```json
{
  "event_id": "room1-20261207-143012",
  "camera": "Room-1",
  "type": "smoke",
  "confidence": 0.87,
  "time": "2026-12-07T14:30:12+05:30",
  "location_box": [412, 180, 508, 290],
  "snapshot": "events/room1-20261207-143012.jpg",
  "clip": "events/room1-20261207-143012.mp4",
  "status": "new"
}
```

4. **Shows a safety message** (fixed text, not AI-generated):

   - Smoke: *"Smoke detected. Check the source. Prepare to evacuate. Do not use lifts."*
   - Fire:  *"Fire detected. Evacuate immediately. Call fire brigade. Use extinguisher only if safe."*

5. **(Real life / optional)** sends a signal to a siren or phone notification.

---

## 4. The two outputs the model actually produces

People mix these up. Your project has both:

| Output | What it looks like | Who uses it |
|---|---|---|
| **Per-frame detection** | boxes + class + confidence on each frame | the system (next steps) |
| **Confirmed alert** (final) | "SMOKE confirmed at 14:30:12, 87%" after 3-of-5 checks | the human / siren / dashboard |

The second one is the real final output. The first one is internal. The 3-of-5 confirmation is what
reduces false alarms.

---

## 5. What gets saved (evidence)

```
events/
  room1-20261207-143012.jpg    <- snapshot with box drawn
  room1-20261207-143012.mp4    <- short clip around the event
  room1-20261207-143012.json   <- the record above
events_log.csv                 <- one row per event (easy to open in Excel)
```

Why this matters: you can show the clip in the demo/viva, and the CSV is proof for your report.

---

## 6. What the final project deliverable contains (what you submit)

1. **Working demo** — run on a video/webcam and see boxes + alerts live.
2. **Trained model file** — `best.pt` (YOLO weights).
3. **Results table** (from the evaluation pipeline):

   | Metric | Value |
   |---|---|
   | mAP@50 | (measured) |
   | mAP@50:95 | (measured) |
   | Precision / Recall / F1 | (measured) |
   | False alarms per hour | (measured) |
   | Detection delay (TTD) | (measured, seconds) |
   | Speed (FPS / ms per window) | (measured) |
   | GPU memory (VRAM) | (measured) |

4. **Short demo video** (screen recording of an alert firing).
5. **Report** — problem, method, results, limitations.

---

## 7. Nice to have (only after the Must have works)

- **Growing / shrinking indicator:** "smoke area increasing" (simple box-size trend). Do NOT call it
  "intensity" or "dangerous vs controllable" — a camera cannot measure real fire intensity.
- **Siren / relay:** send a small MQTT message to a buzzer (ESP32/Raspberry Pi). Mac demo can just
  play a sound.
- **Phone/WhatsApp/SMS notification.**
- **Per-camera ROI** (draw a zone to ignore): big false-alarm reducer.
- **"Mark false alarm" button** that saves the frame for retraining.

---

## 8. Real life vs your 15-day demo

| Real life | Your demo |
|---|---|
| CCTV camera (RTSP link) | A video file, or MacBook webcam |
| Small on-site PC / control-center PC | MacBook M2 runs it; B200 only for training |
| Siren + control room | Browser page + sound |
| 24/7 running | Run on demand for demo |
| Many cameras | 1 camera/video at a time |

Same code — only the video source changes.

**The demo you should aim to record:** play a fire/smoke video (or webcam scene) → box appears →
after a few seconds "ALERT CONFIRMED" shows with time/confidence → snapshot saved → you click
Acknowledge. That single clip proves the whole problem statement.