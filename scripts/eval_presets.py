"""Score every place preset on labelled videos, running the detector only once.

The detector is the slow part, so each video is run once and its per-frame
detections are replayed through the persistence gate under every preset in
``location_profiles.presets``. This measures missed fires and false alarms per
hour for each preset on the same footage, so the values in ``config.yaml`` can be
checked instead of guessed.

Example (one or more ``--set VIDEOS=LABELS`` pairs)::

    python scripts/eval_presets.py --model models/best.pt \\
        --set ~/data/raw/video=~/data/raw/video/labels.csv \\
        --set ~/cctv-fix/mivia=~/cctv-fix/mivia/labels_m2.csv
"""

import argparse
import csv
import dataclasses
import json
import pickle
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # allow "from model..."
from backend.decision.location_profile import CameraAnswers, resolve_profile  # noqa: E402
from backend.decision.smoke_motion import SmokeMotionCheck  # noqa: E402
from model.eval.video_eval import load_labels, score_video, summarise  # noqa: E402
from scripts.eval_videos import detect_video  # noqa: E402

# (sensitivity, routine) variants compared on top of each preset.
VARIANTS = (
    ("normal", "none"),
    ("high", "none"),
    ("low", "none"),
)


def parse_args() -> argparse.Namespace:
    """Parse the command-line options.

    Returns:
        The parsed arguments.
    """
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--set", action="append", required=True, metavar="VIDEOS=LABELS",
                   help="a folder of videos and its labels CSV; repeat for several sets")
    p.add_argument("--model", default="models/best.pt")
    p.add_argument("--config", default="shared/configs/config.yaml")
    p.add_argument("--device", default=None)
    p.add_argument("--img-size", type=int, default=None, help="default: from config")
    p.add_argument("--cache", default="outputs/preset_detections.pkl",
                   help="detections are saved here so reruns skip the detector")
    p.add_argument("--out", default="outputs/preset_eval.json")
    p.add_argument("--onsets", default=None, metavar="CSV",
                   help="CSV with file and onset_sec columns (data/labels/mivia_onsets.csv); "
                        "sets the onset of fire and smoke clips so time to detection is measured")
    return p.parse_args()


def apply_onsets(items: List[Tuple[Any, Any, float]], path: str) -> List[Tuple[Any, Any, float]]:
    """Replace the onset of each fire or smoke clip with the value from an onsets CSV.

    Args:
        items: ``(label, frame_detections, duration_sec)`` from the detector run or cache.
        path: CSV with ``file`` and ``onset_sec`` columns; folders in ``file`` are ignored.

    Returns:
        The same items with ``onset_sec`` replaced where the file is listed.
    """
    with open(path, newline="", encoding="utf-8") as fh:
        onsets = {Path(r["file"]).name: float(r["onset_sec"]) for r in csv.DictReader(fh)}
    out = []
    for video, frames, duration in items:
        name = Path(video.file).name
        if video.label != "normal" and name in onsets:
            video = dataclasses.replace(video, onset_sec=onsets[name])
        out.append((video, frames, duration))
    return out


def collect_detections(args: argparse.Namespace, cfg: Dict[str, Any]) -> List[Tuple[Any, Any, float]]:
    """Run the detector on every labelled video, reusing a saved cache when present.

    Args:
        args: Parsed options (video sets, model, device, cache path).
        cfg: The loaded config.

    Returns:
        ``(label, frame_detections, duration_sec)`` for each video, in order.
    """
    cache = Path(args.cache)
    if cache.is_file():
        print(f"using saved detections: {cache}", flush=True)
        return pickle.loads(cache.read_bytes())

    from ultralytics import YOLO  # imported late: only needed when the cache is missing

    data_cfg = cfg.get("data", {})
    sample_fps = float(data_cfg.get("sample_fps", 2.0))
    size = args.img_size or int(data_cfg.get("image_size", [640, 640])[0])
    conf = float(cfg.get("spatial_detector", {}).get("conf_threshold", 0.25))
    motion_cfg = cfg.get("physics", {}).get("smoke_motion", {})
    model = YOLO(args.model)

    items = []
    for pair in args.set:
        folder, _, labels_path = pair.partition("=")
        for video in load_labels(Path(labels_path).expanduser()):
            path = Path(folder).expanduser() / video.file
            if not path.is_file():
                sys.exit(f"video listed but not found: {path}")
            print(f"detect {path.name}", flush=True)
            # A new motion check per video so frame history never carries over.
            frames, duration, _ = detect_video(
                model, path, sample_fps, conf, size, args.device,
                SmokeMotionCheck.from_config(motion_cfg),
            )
            items.append((video, frames, duration))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(pickle.dumps(items))
    return items


def main() -> None:
    """Score each preset (and sensitivity variant) and print one comparison table."""
    args = parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    sample_fps = float(cfg.get("data", {}).get("sample_fps", 2.0))
    gate_cfg = {**cfg.get("decision_gate", {}), "auto_threshold": False}  # fixed rule, as a preset sets it
    profiles_cfg = cfg["location_profiles"]

    items = collect_detections(args, cfg)
    if args.onsets:
        items = apply_onsets(items, args.onsets)
    results: Dict[str, Any] = {}
    header = (f"{'preset':<26}{'req/win':>8}{'fire/smk thr':>14}{'recall':>8}"
              f"{'prec':>7}{'FA/h':>7}{'delay s':>9}{'missed':>8}")
    print("\n" + header + "\n" + "-" * len(header))
    for name in profiles_cfg["presets"]:
        # A throwaway place key maps to this preset, so resolve_profile builds it directly.
        trial = {**profiles_cfg, "place_to_preset": {"__eval__": name}}
        for sensitivity, routine in VARIANTS:
            answers = CameraAnswers("__eval__", "indoor", routine, sensitivity)
            profile = resolve_profile(answers, trial, sample_fps)
            cfg_run = {**gate_cfg, **profile.gate_overrides()}
            outcomes = [score_video(v, f, d, "gate_fixed", cfg_run) for v, f, d in items]
            s = summarise(outcomes)
            label = f"{name}/{sensitivity}"
            results[label] = {"profile": profile.gate_overrides(), "summary": s}
            missed = sum(1 for o in outcomes if o.label in ("fire", "smoke") and not o.detected)

            def fmt(x: Any, places: int = 2) -> str:
                """Format a number, or 'n/a' when the metric is undefined."""
                return "n/a" if x is None else f"{x:.{places}f}"

            print(
                f"{label:<26}{str(profile.n_of_m_required) + '/' + str(profile.n_of_m_window):>8}"
                f"{profile.fire_threshold:>8.2f}/{profile.smoke_threshold:<5.2f}"
                f"{fmt(s['recall']):>8}{fmt(s['precision']):>7}{fmt(s['fah_per_hour'], 1):>7}"
                f"{fmt(s['median_delay_sec'], 1):>9}{missed:>8}"
            )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"\nsaved: {out}")


if __name__ == "__main__":
    main()
