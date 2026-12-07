"""Evaluation entrypoint for cctv-fire-vision (Phase 1 scaffold)."""

import argparse
from pathlib import Path
from typing import Any, Dict

from model.utils.logger import get_logger
from model.utils.seed import set_seed


def load_config(config_path: Path) -> Dict[str, Any]:
    """Load YAML configuration file."""
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML is required to load configuration files. "
            "Install dependencies via `pip install -r requirements.txt`."
        ) from exc

    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping at root of {config_path}.")
    return data


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run cctv-fire-vision evaluation pipeline."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("shared/configs/config.yaml"),
        help="Path to YAML configuration file.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate configuration and exit without running inference.",
    )
    return parser.parse_args()


def main() -> None:
    """Entrypoint for Phase 1 scaffold verification and Phase 2 evaluation."""
    args = parse_args()
    logger = get_logger("cctv_fire_vision.eval")

    config = load_config(args.config)
    seed = int(config.get("project", {}).get("seed", 42))
    set_seed(seed=seed)

    logger.info("Loaded config from %s (seed=%d)", args.config, seed)
    if args.dry_run:
        logger.info("Dry-run complete. Configuration is valid.")
        return

    logger.info(
        "Phase 1 scaffold initialized. Dataset evaluation pipeline will be "
        "wired in Phase 2 (see model/data/, model/detectors/, model/eval/)."
    )


if __name__ == "__main__":
    main()
