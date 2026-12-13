"""Record the real alert stages for one video, for the website demo to replay.

Runs the trained detector, the persistence gate and the severity tracker on one
clip, using the settings for a chosen place, and writes a small JSON timeline
(``frontend/my-app/public/demo/timeline.json`` by default).

Usage (from repo root):
    python3 scripts/make_demo_timeline.py --video path/to/fire8.avi \
        --place other --max-seconds 16
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import cv2
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # allow "from backend..."
from backend.decision.location_profile import CameraAnswers, resolve_profile  # noqa: E402
from backend.decision.persistence_gate import PersistenceGate  # noqa: E402
from backend.decision.severity import SeverityTracker, largest_area_fraction  # noqa: E402
from backend.decision.state import FrameEvidence  # noqa: E402


def parse_args() -> argparse.Namespace:
    """Parse the command-line options."""
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True, help="video file to analyse")
    p.add_argument("--model", default="models/best.pt")
    p.add_argument("--config", default="shared/configs/config.yaml")
    p.add_argument("--place", default="other", help="place key from location_profiles.place_to_preset")
    p.add_argument("--environment", default="indoor", choices=("indoor", "outdoor"))
    p.add_argument("--routine", default="none", choices=("none", "flame", "smoke", "both"))
    p.add_argument("--sensitivity", default="normal", choices=("low", "normal", "high"))
    p.add_argument("--max-seconds", type=float, default=16.0, help="stop after this much video")
    p.add_argument("--clip-name", default="cam-fire.mp4", help="name of the converted clip the demo plays")
    p.add_argument("--out", default="frontend/my-app/public/demo/timeline.json")
    return p.parse_args()


def main() -> None:
    """Run the real pipeline over the video and write the timeline JSON."""
    args = parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    fps_target = float(cfg["data"]["sample_fps"])
    conf = float(cfg["spatial_detector"]["conf_threshold"])
    size = int(max(cfg["data"]["image_size"]))

    answers = CameraAnswers(args.place, args.environment, args.routine, args.sensitivity)
    profile = resolve_profile(answers, cfg["location_profiles"], fps_target)
    # Same construction as StreamManager.connect_stream with answers.
    gate = PersistenceGate.from_config({**cfg["decision_gate"], **profile.gate_overrides()})
    tracker = SeverityTracker(
        profile,
        max_stage=int(cfg["severity"]["max_stage"]),
        min_area_fraction=float(cfg["severity"]["min_area_fraction"]),
    )

    from ultralytics import YOLO

    model = YOLO(args.model)
    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.exit(f"cannot read video: {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, int(round(fps / fps_target)))  # decoded frames between samples

    steps: List[Dict[str, Any]] = []
    index = 0
    while index / fps < args.max_seconds and cap.grab():
        if index % step == 0:
            ok, image = cap.retrieve()
            if not ok:
                break
            height, width = image.shape[:2]
            result = model.predict(image, conf=conf, imgsz=size, device="cpu", verbose=False)[0]
            boxes = {"fire": [], "smoke": []}
            for box in result.boxes:
                name = str(result.names[int(box.cls)]).lower()
                if name in boxes:
                    boxes[name].append((*box.xyxy[0].tolist(), float(box.conf)))
            decision = gate.update(
                FrameEvidence(
                    len(steps),
                    index / fps,
                    max((b[4] for b in boxes["fire"]), default=0.0),
                    max((b[4] for b in boxes["smoke"]), default=0.0),
                    fire_boxes=tuple(boxes["fire"]),
                    smoke_boxes=tuple(boxes["smoke"]),
                )
            )
            active = boxes["fire"] if decision.active_class == "fire" else boxes["smoke"]
            step_result = tracker.update(
                decision.active_class if decision.alert_active else None,
                largest_area_fraction(active, width, height),
            )
            steps.append(
                {
                    "t": round(index / fps, 1),
                    "stage": step_result.stage,
                    "notify": step_result.notify,
                    "cls": decision.active_class,
                    "conf": round(decision.confidence, 2),
                    # The dashboard only alarms once the stage reaches the place's notify stage.
                    "alarm_due": bool(
                        step_result.stage
                        and step_result.stage >= profile.notify_stage(decision.active_class)
                    ),
                }
            )
        index += 1
    cap.release()

    doc = {
        "note": (
            "Real output of the detector, PersistenceGate and SeverityTracker on one clip, sampled "
            f"at {fps_target:g} frames per second. Regenerate with scripts/make_demo_timeline.py."
        ),
        "clip": args.clip_name,
        "profile": profile.preset,
        "duration_sec": args.max_seconds,
        "steps": steps,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    alarms = [(s["t"], s["stage"]) for s in steps if s["notify"]]
    print(f"wrote {out}: {len(steps)} steps, alarms at (seconds, stage) {alarms}")


if __name__ == "__main__":
    main()
