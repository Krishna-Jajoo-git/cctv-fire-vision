"""Measure the detector and alert rules on a folder of labelled videos.

Usage (from repo root):
    python3 scripts/eval_videos.py --videos path/to/videos --labels labels.csv
    python3 scripts/eval_videos.py --videos v --labels l.csv --img-size 1280 --device 0

The labels CSV needs the columns ``file`` and ``label`` (fire, smoke, normal or
lookalike); ``onset_sec``, ``condition`` (day, evening, night) and ``place``
(kitchen, warehouse, ...) are optional.
"""

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, List, Optional, Tuple

import cv2
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # allow "from model..."
from model.eval.video_eval import (  # noqa: E402
    METHODS,
    FrameDetections,
    load_labels,
    score_video,
    summarise,
)


def parse_args() -> argparse.Namespace:
    """Parse the command-line options."""
    p = argparse.ArgumentParser()
    p.add_argument("--videos", required=True, help="folder holding the videos")
    p.add_argument("--labels", required=True, help="CSV of ground truth")
    p.add_argument("--model", default="models/best.pt")
    p.add_argument("--config", default="shared/configs/config.yaml")
    p.add_argument("--img-size", type=int, default=None, help="default: from config")
    p.add_argument("--device", default=None)
    p.add_argument("--out", default="outputs/video_eval.json")
    p.add_argument(
        "--publish",
        action="store_true",
        help="also write outputs/eval_summary.json for the dashboard",
    )
    return p.parse_args()


def detect_video(
    model: Any, path: Path, sample_fps: float, conf: float, image_size: int,
    device: Optional[str],
) -> Tuple[List[FrameDetections], float, float]:
    """Run the detector on frames sampled from one video.

    Args:
        model: Loaded Ultralytics model.
        path: Video file.
        sample_fps: Frames per second to sample.
        conf: Minimum detection confidence.
        image_size: Detector input size.
        device: Torch device, or None for the default.

    Time comes from the container timestamp of each frame, not from counting
    decoded frames: some AVI files lose frames on decode (MIVIA video 22 decodes
    7,706 of 22,520), which made clips look about three times too short.

    Returns:
        ``(frames, duration_sec, total_inference_sec)``.

    Raises:
        ValueError: If the video cannot be read.
    """
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or fps <= 0:
        raise ValueError(f"cannot read video: {path}")
    interval = 1.0 / sample_fps  # seconds between sampled frames

    frames: List[FrameDetections] = []
    index, spent = 0, 0.0
    next_sample, now = 0.0, 0.0
    while cap.grab():
        stamp = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        # Fall back to counting frames only if the container gives no timestamps.
        now = stamp if (stamp > 0 or index == 0) else index / fps
        if now >= next_sample:
            next_sample = now + interval
            ok, image = cap.retrieve()
            if not ok:
                break
            start = time.perf_counter()
            result = model.predict(
                image, conf=conf, imgsz=image_size, device=device, verbose=False
            )[0]
            spent += time.perf_counter() - start
            boxes = {"fire": [], "smoke": []}
            for box in result.boxes:
                name = str(result.names[int(box.cls)]).lower()
                if name in boxes:
                    boxes[name].append((*box.xyxy[0].tolist(), float(box.conf)))
            frames.append(
                FrameDetections(now, tuple(boxes["fire"]), tuple(boxes["smoke"]))
            )
        index += 1
    cap.release()
    if not frames:
        raise ValueError(f"no frames read from: {path}")
    return frames, now + 1.0 / fps, spent  # duration = last timestamp plus one frame


def format_report(summaries: dict) -> str:
    """Turn the per-rule summaries into a plain text table."""

    def number(value: Optional[float], digits: int = 2) -> str:
        """Format a figure, or say it was not measured."""
        return "not measured" if value is None else f"{value:.{digits}f}"

    lines = []
    for method, s in summaries.items():
        lines.append(f"\n[{method}]")
        for name, c in s["per_class"].items():
            lines.append(
                f"  {name:<5} detected {c['detected']}/{c['videos']}"
                f"  (reported as {name}: {c['correct_class']}/{c['videos']})"
            )
        delay = s["median_delay_sec"]
        lines.append(
            "  median delay after onset: "
            + ("not measured" if delay is None else f"{delay:.1f} s")
            + f" ({s['delay_videos']} videos with an onset)"
        )
        ci = s["fah_ci_95"]
        lines.append(
            f"  false alarms: {s['false_alarms']} in {s['negative_hours']:.2f} h"
            f" = {number(s['fah_per_hour'])} per hour"
            + (f" (95% CI {ci[0]:.2f} to {ci[1]:.2f})" if ci else "")
        )
        lines.append(
            f"  video-level precision {number(s['precision'])}"
            f"  recall {number(s['recall'])}  F1 {number(s['f1'])}"
        )
        for title, key in (("condition", "by_condition"), ("place", "by_place")):
            for name, g in sorted(s[key].items()):
                lines.append(
                    f"  {title} {name}: detected {g['detected']}/{g['videos']},"
                    f" {g['false_alarms']} false alarms in {g['negative_hours']:.2f} h"
                )
    return "\n".join(lines)


def main() -> None:
    """Evaluate every labelled video and save the results."""
    args = parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    data_cfg = cfg.get("data", {})
    sample_fps = float(data_cfg.get("sample_fps", 2.0))
    image_size = args.img_size or int(data_cfg.get("image_size", [640, 640])[0])
    conf = float(cfg.get("spatial_detector", {}).get("conf_threshold", 0.25))
    gate_cfg = cfg.get("decision_gate", {})

    labels = load_labels(Path(args.labels))
    # Check every file first, so a typo does not surface halfway through a long run.
    missing = [v.file for v in labels if not (Path(args.videos) / v.file).is_file()]
    if missing:
        sys.exit(f"videos listed in the CSV but not found: {', '.join(missing)}")

    from ultralytics import YOLO

    model = YOLO(args.model)
    outcomes = {method: [] for method in METHODS}
    frame_count, spent = 0, 0.0
    for number, video in enumerate(labels, start=1):
        print(f"[{number}/{len(labels)}] {video.file}", flush=True)
        frames, duration, seconds = detect_video(
            model, Path(args.videos) / video.file, sample_fps, conf, image_size, args.device
        )
        frame_count, spent = frame_count + len(frames), spent + seconds
        for method in METHODS:
            outcomes[method].append(score_video(video, frames, duration, method, gate_cfg))

    summaries = {method: summarise(results) for method, results in outcomes.items()}
    latency_ms = 1000.0 * spent / frame_count
    print(format_report(summaries))
    print(f"\ndetector time per frame: {latency_ms:.1f} ms (image size {image_size})")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "model": args.model,
                "image_size": image_size,
                "sample_fps": sample_fps,
                "latency_ms": latency_ms,
                "summaries": summaries,
                "videos": {m: [asdict(o) for o in r] for m, r in outcomes.items()},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"saved: {out}")

    if args.publish:
        # The dashboard shows the rule the app is configured to use.
        s = summaries["gate_auto" if gate_cfg.get("auto_threshold", True) else "gate_fixed"]
        if s["precision"] is None or s["fah_per_hour"] is None:
            sys.exit("not published: needs fire/smoke videos AND normal/look-alike videos")
        summary_path = Path(cfg.get("paths", {}).get("output_dir", "outputs"), "eval_summary.json")
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(
            json.dumps(
                {
                    "precision": s["precision"],
                    "recall": s["recall"],
                    "f1": s["f1"],
                    "ttd_sec": s["median_delay_sec"],
                    "fah_per_hour": s["fah_per_hour"],
                    "fah_ci_95": list(s["fah_ci_95"]),
                    "inference_latency_ms": latency_ms,
                }
            ),
            encoding="utf-8",
        )
        print(f"published: {summary_path}")


if __name__ == "__main__":
    main()
