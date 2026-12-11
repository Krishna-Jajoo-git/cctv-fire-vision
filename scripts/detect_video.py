"""Minimal Pipeline B: run best.pt on a video/webcam with temporal confirmation.

Usage (from repo root):
    python3 scripts/detect_video.py --source sample.mp4 --save-video outputs/demo.mp4
    python3 scripts/detect_video.py --source 0 --show
"""

import argparse
import os
import sys
import threading
import urllib.request
from pathlib import Path

import cv2
import yaml
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # allow "from backend..."
from backend.decision.persistence_gate import PersistenceGate  # noqa: E402
from backend.decision.state import FrameEvidence  # noqa: E402


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for video source, YOLO weights, sampling rate, and output."""
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, help="video path or 0 for webcam")
    p.add_argument("--model", default="models/best.pt")
    # None means "use the value in the config file".
    p.add_argument("--conf", type=float, default=None, help="detector confidence")
    p.add_argument("--sample-fps", type=float, default=None)
    p.add_argument("--img-size", type=int, default=None)
    p.add_argument("--device", default=None)
    p.add_argument("--show", action="store_true")
    p.add_argument("--save-video", default=None)
    p.add_argument("--out-dir", default="outputs/alerts")
    p.add_argument("--config", default="shared/configs/config.yaml")
    p.add_argument("--alarm-duration", type=int, default=None, help="Override alarm duration in seconds")
    p.add_argument("--webhook-url", default=None, help="Optional ntfy/webhook URL for mobile alerts")
    p.add_argument("--max-frames", type=int, default=0)
    return p.parse_args()


def _load_config(path: str) -> dict:
    """Read the shared config file and return it as a dict.

    Exits with a message if the file is missing, so the script never runs on
    settings that differ from the API's.
    """
    cfg_path = Path(path)
    if not cfg_path.exists():
        sys.exit(f"config not found: {path} (run from the repo root or pass --config)")
    with cfg_path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    return loaded if isinstance(loaded, dict) else {}


def _resolve_alarm_settings(args: argparse.Namespace) -> tuple[int, str | None]:
    """Load alarm duration (default 120s, prototype 5s) and webhook URL from config/CLI."""
    cfg = _load_config(args.config).get("alarm", {})

    if args.alarm_duration is not None:
        duration_sec = args.alarm_duration
    elif cfg.get("use_prototype_duration", False):
        duration_sec = int(cfg.get("prototype_duration_sec", 5))
    else:
        duration_sec = int(cfg.get("default_duration_sec", 120))

    webhook = args.webhook_url or os.getenv("ALERT_WEBHOOK_URL", "").strip() or cfg.get("webhook_url")
    return duration_sec, webhook


def _send_webhook_alert(webhook_url: str | None, message: str) -> None:
    """Dispatch a non-blocking HTTP POST alert to a mobile webhook (e.g. ntfy.sh)."""
    if not webhook_url:
        return

    def _post() -> None:
        try:
            req = urllib.request.Request(
                webhook_url,
                data=message.encode("utf-8"),
                headers={"Title": "CCTV Fire/Smoke Alert", "Priority": "urgent"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=3)
        except Exception:
            pass

    threading.Thread(target=_post, daemon=True).start()


def main() -> None:
    """Run YOLO inference + PersistenceGate confirmation over a video or webcam stream."""
    args = parse_args()
    cfg = _load_config(args.config)
    data_cfg = cfg.get("data", {})
    conf_threshold = args.conf if args.conf is not None else float(
        cfg.get("spatial_detector", {}).get("conf_threshold", 0.25)
    )
    sample_fps = args.sample_fps or float(data_cfg.get("sample_fps", 2.0))
    image_size = args.img_size or int(data_cfg.get("image_size", [640, 640])[0])
    alarm_duration_sec, webhook_url = _resolve_alarm_settings(args)
    # Convert numeric string (e.g. "0") to webcam device index for OpenCV.
    source = int(args.source) if args.source.isdigit() else args.source

    model = YOLO(args.model)
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        sys.exit(f"cannot open source: {args.source}")

    # Subsample frames to match target sample_fps (e.g. 2 FPS from a 30 FPS stream).
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, round(src_fps / sample_fps))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    writer = None
    gate = PersistenceGate.from_config(cfg.get("decision_gate", {}))
    was_active = False
    frame_idx = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_idx % step:
            frame_idx += 1
            continue
        if args.max_frames and frame_idx >= args.max_frames:
            break

        ts = frame_idx / src_fps
        result = model.predict(
            frame,
            conf=conf_threshold,
            imgsz=image_size,
            device=args.device,
            verbose=False,
        )[0]

        # Aggregate highest per-class confidence across all YOLO detections in this frame.
        fire = smoke = 0.0
        fire_boxes, smoke_boxes = [], []  # (x1, y1, x2, y2, conf) for the gate
        for box in result.boxes:
            name = result.names[int(box.cls)]
            conf = float(box.conf)
            if name == "fire":
                fire = max(fire, conf)
                fire_boxes.append((*box.xyxy[0].tolist(), conf))
            elif name == "smoke":
                smoke = max(smoke, conf)
                smoke_boxes.append((*box.xyxy[0].tolist(), conf))

        # Update N-of-M (3-of-5) temporal gate and overlay alert state on the frame.
        decision = gate.update(
            FrameEvidence(
                frame_idx, ts, fire, smoke,
                fire_boxes=tuple(fire_boxes), smoke_boxes=tuple(smoke_boxes),
            )
        )
        annotated = result.plot()

        label = f"{decision.state.value} hits={decision.window_hits}/{gate.n_of_m_window}"
        if decision.alert_active:
            label += f" {decision.active_class} {decision.confidence:.2f}"
        cv2.putText(annotated, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

        # Save a snapshot image only on the rising edge when an alert first activates.
        if decision.alert_active and not was_active:
            name = f"{int(ts * 1000):08d}_{decision.active_class}.jpg"
            cv2.imwrite(str(out_dir / name), annotated)
            msg = (
                f"ALERT t={ts:7.2f}s class={decision.active_class} "
                f"conf={decision.confidence:.2f} alarm_duration={alarm_duration_sec}s "
                f"snapshot={out_dir / name}"
            )
            print(msg, flush=True)
            _send_webhook_alert(webhook_url, msg)
        was_active = decision.alert_active

        if args.save_video:
            if writer is None:
                h, w = annotated.shape[:2]
                writer = cv2.VideoWriter(
                    args.save_video, cv2.VideoWriter_fourcc(*"mp4v"), sample_fps, (w, h)
                )
            writer.write(annotated)

        if args.show:
            cv2.imshow("detect", annotated)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        frame_idx += 1

    cap.release()
    if writer is not None:
        writer.release()
    if args.show:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
