"""Ablation: fine-tune the trained detector with and without spatial attention.

Usage on the B200, from the repo copy: python3 scripts/train_attention.py {baseline|attention} [--smoke]
Both arms use identical settings; only the attention layers differ.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer

from model.detectors.attention import add_spatial_attention


class AttentionTrainer(DetectionTrainer):
    """Attentiontrainer."""
    def get_model(self, cfg=None, weights=None, verbose=True):
        # Load the pretrained weights first, then wrap, so no weight is lost.
        """Build the detector with pretrained weights, then add the attention layers."""
        return add_spatial_attention(super().get_model(cfg, weights, verbose))


def main() -> None:
    """Run the script from the command line."""
    arm, smoke = sys.argv[1], "--smoke" in sys.argv
    if arm not in ("baseline", "attention"):
        raise SystemExit("arm must be 'baseline' or 'attention'")
    home = Path.home()
    model = YOLO(str(home / "runs/b200/full/weights/best_epoch42.pt"))
    model.train(
        trainer=AttentionTrainer if arm == "attention" else DetectionTrainer,
        data=str(home / "data/processed/merged_dfire_fasdd_fastval.yaml"),
        epochs=1 if smoke else 10, fraction=0.005 if smoke else 1.0, close_mosaic=3,
        optimizer="SGD", lr0=0.002, warmup_epochs=1, seed=0,
        imgsz=640, batch=64, workers=3, device=0, plots=False,
        project=str(home / "runs/attention"), name=f"{arm}_smoke" if smoke else arm, exist_ok=True,
    )
    print(f"DONE {arm}")


if __name__ == "__main__":
    main()
